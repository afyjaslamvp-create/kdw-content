"""Upload the built media assets (dist/images/*) to Cloudflare R2.

Stdlib only - no pip install needed. Credentials come from environment
variables (never from this file, never committed):

    R2_ACCOUNT_ID        Cloudflare account id
    R2_ACCESS_KEY_ID     R2 API token access key id
    R2_SECRET_ACCESS_KEY R2 API token secret access key
    R2_BUCKET            bucket name, e.g. kdw-assets
    R2_PUBLIC_BASE_URL   optional, e.g. https://assets.example.com/

Usage:

    python tools/publish_assets.py --dist dist
    python tools/publish_assets.py --dist dist --apply-cors --allowed-origin https://afyjaslamvp-create.github.io

What it does:
  * uploads every file in dist/images/ as <sha-prefix>.<ext> with
    Cache-Control: public, max-age=31536000, immutable (names are content
    hashes, so they can be cached forever),
  * with --apply-cors, writes the bucket CORS rule so the app origin may
    fetch the assets cross-origin (required - the browser downloads them
    with fetch()).

After uploading, set "assetsBaseUrl" in content/library.json to the bucket's
public URL (R2 public domain https://pub-<hash>.r2.dev/ or a custom domain)
and republish the library. The app then downloads media from R2 while pack
JSON and the manifest keep coming from GitHub Pages.
"""

from __future__ import annotations

import argparse
import datetime
import hashlib
import hmac
import os
import sys
import urllib.request
import xml.etree.ElementTree as ET

SERVICE = "s3"
REGION = "auto"

CONTENT_TYPES = {
    ".webp": "image/webp",
    ".svg": "image/svg+xml",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".json": "application/json",
}


def _env(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if not value:
        raise SystemExit(f"Environment variable {name} is required (see docs/r2-setup.md)")
    return value


def _sign_v4(method: str, url: str, payload: bytes, headers: dict[str, str], access: str, secret: str, when: datetime.datetime) -> dict[str, str]:
    from urllib.parse import urlparse

    parsed = urlparse(url)
    host = parsed.netloc
    path = parsed.path or "/"
    payload_hash = hashlib.sha256(payload).hexdigest()
    amz_date = when.strftime("%Y%m%dT%H%M%SZ")
    date_stamp = when.strftime("%Y%m%d")

    headers = {**headers, "host": host, "x-amz-date": amz_date, "x-amz-content-sha256": payload_hash}
    signed_headers = ";".join(sorted(headers))
    canonical_headers = "".join(f"{key}:{headers[key].strip()}\n" for key in sorted(headers))
    canonical_request = "\n".join([method, path, parsed.query, canonical_headers, signed_headers, payload_hash])
    scope = f"{date_stamp}/{REGION}/{SERVICE}/aws4_request"
    string_to_sign = "\n".join(["AWS4-HMAC-SHA256", amz_date, scope, hashlib.sha256(canonical_request.encode()).hexdigest()])

    def _hmac(key: bytes, msg: str) -> bytes:
        return hmac.new(key, msg.encode(), hashlib.sha256).digest()

    k_date = _hmac(f"AWS4{secret}".encode(), date_stamp)
    k_region = _hmac(k_date, REGION)
    k_service = _hmac(k_region, SERVICE)
    k_signing = _hmac(k_service, "aws4_request")
    signature = hmac.new(k_signing, string_to_sign.encode(), hashlib.sha256).hexdigest()
    headers["Authorization"] = (
        f"AWS4-HMAC-SHA256 Credential={access}/{scope}, SignedHeaders={signed_headers}, Signature={signature}"
    )
    return headers


def _request(method: str, url: str, payload: bytes, headers: dict[str, str], access: str, secret: str) -> tuple[int, bytes]:
    when = datetime.datetime.now(datetime.timezone.utc)
    signed = _sign_v4(method, url, payload, headers, access, secret, when)
    req = urllib.request.Request(url, data=payload if method != "GET" else None, method=method, headers=signed)
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            return resp.status, resp.read()
    except urllib.error.HTTPError as error:
        return error.code, error.read()


def upload(dist_dir: str, account: str, bucket: str, access: str, secret: str) -> int:
    endpoint = f"https://{account}.r2.cloudflarestorage.com"
    images_dir = os.path.join(dist_dir, "images")
    if not os.path.isdir(images_dir):
        raise SystemExit(f"No images folder at {images_dir} - run build_content.py first")
    failures = 0
    names = sorted(os.listdir(images_dir))
    for name in names:
        path = os.path.join(images_dir, name)
        with open(path, "rb") as handle:
            payload = handle.read()
        ext = os.path.splitext(name)[1].lower()
        headers = {
            "content-type": CONTENT_TYPES.get(ext, "application/octet-stream"),
            "cache-control": "public, max-age=31536000, immutable",
        }
        url = f"{endpoint}/{bucket}/assets/{name}"
        status, body = _request("PUT", url, payload, headers, access, secret)
        if status in (200, 201):
            print(f"ok   {name} ({len(payload)} bytes)")
        else:
            failures += 1
            print(f"FAIL {name}: HTTP {status} {body[:200]!r}")
    print(f"\n{len(names) - failures}/{len(names)} asset(s) uploaded to r2://{bucket}/assets/")
    return 1 if failures else 0


def apply_cors(account: str, bucket: str, access: str, secret: str, origins: list[str]) -> int:
    endpoint = f"https://{account}.r2.cloudflarestorage.com"
    ns = "http://s3.amazonaws.com/doc/2006-03-01/"
    cors = ET.Element("CORSConfiguration", xmlns=ns)
    rule = ET.SubElement(cors, "CORSRule")
    for origin in origins:
        ET.SubElement(rule, "AllowedOrigin").text = origin
    for method in ("GET", "HEAD"):
        ET.SubElement(rule, "AllowedMethod").text = method
    ET.SubElement(rule, "AllowedHeader").text = "*"
    ET.SubElement(rule, "MaxAgeSeconds").text = "86400"
    ET.SubElement(rule, "ExposeHeader").text = "ETag"
    payload = ET.tostring(cors, encoding="utf-8", xml_declaration=True)
    headers = {"content-type": "application/xml"}
    url = f"{endpoint}/{bucket}?cors"
    status, body = _request("PUT", url, payload, headers, access, secret)
    if status in (200, 204):
        print(f"ok   CORS rule applied to bucket '{bucket}' for origins: {', '.join(origins)}")
        return 0
    print(f"FAIL CORS: HTTP {status} {body[:300]!r}")
    return 1


def main() -> int:
    parser = argparse.ArgumentParser(description="Upload built media assets to Cloudflare R2.")
    parser.add_argument("--dist", default=os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "dist"))
    parser.add_argument("--apply-cors", action="store_true", help="Also write the bucket CORS rule.")
    parser.add_argument(
        "--allowed-origin",
        action="append",
        default=[],
        help="Origin allowed by CORS (repeatable). Default: the app Pages origin.",
    )
    args = parser.parse_args()

    account = _env("R2_ACCOUNT_ID")
    access = _env("R2_ACCESS_KEY_ID")
    secret = _env("R2_SECRET_ACCESS_KEY")
    bucket = _env("R2_BUCKET")
    origins = args.allowed_origin or ["https://afyjaslamvp-create.github.io"]

    code = upload(args.dist, account, bucket, access, secret)
    if args.apply_cors:
        code = code or apply_cors(account, bucket, access, secret, origins)
    if code == 0:
        print(
            "\nNext: set \"assetsBaseUrl\" in content/library.json to the bucket public URL "
            "(with trailing slash), run validate_content.py + build_content.py, then publish."
        )
    return code


if __name__ == "__main__":
    raise SystemExit(main())
