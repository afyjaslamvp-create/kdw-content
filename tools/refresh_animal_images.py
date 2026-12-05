"""Replace six incorrect animal-photo associations with verified Commons files.

Captures licences and creators, retains source downloads, and produces the
same 4:3 frames as the rest of the library. Safe to rerun without duplicates.
"""
from __future__ import annotations

import json
from pathlib import Path

from fetch_images import build_attribution, clean_html, download, image_info, licence_is_allowed, to_webp

CONTENT = Path(__file__).resolve().parent.parent / "content"
PHOTOS = {
    "wolf-animal": ("wolf", "File:Canis lupus.jpg", "A grey wolf with pointed ears and a thick grey coat."),
    "zebra-animal": ("zebra", "File:Plains Zebra.jpg", "A plains zebra with black-and-white stripes."),
    "horse-animal": ("horse", "File:Horse (Equus ferus caballus) (1).jpg", "A domestic horse with a mane and hooves."),
    "kangaroo-animal": ("kangaroo", "File:Red Kangaroo.JPG", "A red kangaroo with long back legs and a long tail."),
    "panda-animal": ("panda", "File:Giant panda.jpg", "A giant panda with black-and-white fur."),
    "crocodile-animal": ("crocodile", "File:The Nile Crocodile.jpg", "A Nile crocodile with a long snout, scaly body, and tail."),
}


def write(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def replace_images(value, old_id, new_id):
    if isinstance(value, dict):
        return {key: new_id if key == "imageId" and item == old_id else replace_images(item, old_id, new_id)
                for key, item in value.items()}
    if isinstance(value, list):
        return [replace_images(item, old_id, new_id) for item in value]
    return value


def main():
    path = CONTENT / "packs/animal-kingdom/animal-kingdom.src.json"
    pack = json.loads(path.read_text(encoding="utf-8"))
    before = json.dumps(pack, sort_keys=True)
    credits_path = CONTENT / "attributions.json"
    credits = json.loads(credits_path.read_text(encoding="utf-8"))
    sources_path = CONTENT / "image-sources.json"
    sources = json.loads(sources_path.read_text(encoding="utf-8"))
    for entry_id, (image_id, title, alt) in PHOTOS.items():
        full = CONTENT / f"images/standardized/{image_id}.webp"
        thumb = CONTENT / f"images/standardized/{image_id}.thumb.webp"
        expected_source = build_attribution({}, title)["sourceUrl"]
        if not full.exists() or not thumb.exists() or credits.get(image_id, {}).get("sourceUrl") != expected_source:
            info = image_info(title)
            if not info:
                raise RuntimeError(f"Missing Commons file: {title}")
            meta = info["extmetadata"]
            if not licence_is_allowed(clean_html(meta.get("LicenseShortName", {}).get("value", ""))):
                raise RuntimeError(f"Unsupported licence: {title}")
            raw = download(info["url"].split("?")[0])
            original = CONTENT / f"images/references/{image_id}.jpg"
            original.parent.mkdir(exist_ok=True)
            original.write_bytes(raw)
            full.write_bytes(to_webp(raw, 1280, 82))
            thumb.write_bytes(to_webp(raw, 320, 78))
            credit = build_attribution(meta, title)
            credit["licenseUrl"] = clean_html(meta.get("LicenseUrl", {}).get("value", "")).replace("http://", "https://")
            credit["modifications"] = "Resized proportionally and padded to 4:3. Original download retained; derivative uses the same licence."
            credits[image_id] = credit
            write(credits_path, credits)
        if image_id == "kangaroo":
            # The description's Author field says "Myself"; its explicit
            # attribution instruction names the photographer as Oeropium.
            credits[image_id]["creator"] = "Oeropium"
            credits[image_id]["creatorUrl"] = "https://commons.wikimedia.org/wiki/User:Oeropium"
        asset = {"id": image_id, "full": f"images/standardized/{image_id}.webp", "thumb": f"images/standardized/{image_id}.thumb.webp", "width": 1280, "height": 960, "alt": alt}
        existing = next((index for index, item in enumerate(pack["assets"]) if item["id"] == image_id), None)
        if existing is None:
            pack["assets"].append(asset)
        else:
            pack["assets"][existing] = asset
        pack["attributions"][image_id] = credits[image_id]
        entry = next(item for item in pack["entries"] if item["id"] == entry_id)
        old = entry["imageIds"][0] if entry.get("imageIds") else None
        updated = replace_images(entry, old, image_id)
        updated["imageIds"] = [image_id]
        pack["entries"][pack["entries"].index(entry)] = updated
        for index, question in enumerate(pack["questions"]):
            if entry_id in question.get("tags", []):
                pack["questions"][index] = replace_images(question, old, image_id)
        # Keep the compact authoring source consistent with the published pack.
        for generator in (CONTENT.parent / "tools/gen").glob("topics_animal-kingdom_*.py"):
            text = generator.read_text(encoding="utf-8")
            marker = f'T("{entry_id}"'
            if marker in text:
                start = text.index(marker)
                end = text.find('\n    T(', start + len(marker))
                if end < 0:
                    end = len(text)
                section = text[start:end]
                import re
                section = re.sub(r'image="[^"]+"', f'image="{image_id}"', section)
                generator.write_text(text[:start] + section + text[end:], encoding="utf-8")
        if not any(source["id"] == image_id for source in sources):
            sources.append({"id": image_id, "commons": title})
        else:
            for source in sources:
                if source["id"] == image_id:
                    source["commons"] = title
        print(f"Verified photo: {entry['title']} — {credits[image_id]['creator']} ({credits[image_id]['license']})")
    if json.dumps(pack, sort_keys=True) != before:
        a, b, c = map(int, pack["packVersion"].split("."))
        pack["packVersion"] = f"{a}.{b}.{c + 1}"
        write(path, pack)
    write(sources_path, sources)
    write(credits_path, credits)


if __name__ == "__main__":
    main()
