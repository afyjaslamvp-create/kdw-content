# Hosting media on Cloudflare R2 (optional but recommended)

Kids Discovery World serves **everything** from GitHub Pages today: the app
(`kdw-app` repo), the content manifest and pack JSON, and all images
(`kdw-content` repo). That already works offline, because the app downloads
and stores every file in IndexedDB.

R2 adds a cheaper, faster media origin for the images and diagrams. The split:

| What | Where | Why |
|---|---|---|
| App shell (HTML/JS/CSS) | GitHub Pages `kdw-app` | Service worker, TWA target |
| `manifest.json` + pack JSON | GitHub Pages `kdw-content` | Small, must be fresh; SHA-256 verified |
| Images / diagrams / audio | **Cloudflare R2** public domain | Big, content-hashed, cache forever |

The app reads the optional `assetsBaseUrl` field in `manifest.json`. When it
is present, files under `images/` are fetched from that origin; everything
else still comes from the Pages content origin. Downloads are still verified
against the SHA-256 in the manifest and stored in IndexedDB, so **offline
behaviour is unchanged**.

## Genuinely manual steps (one time)

These need a Cloudflare account, which cannot be created from code:

1. Create a Cloudflare account and an **R2 bucket** (e.g. `kdw-assets`).
2. Enable **public access** on the bucket: either the `pub-<hash>.r2.dev`
   URL or a custom domain (requires a DNS CNAME to the bucket - set it in
   Cloudflare DNS, which is a one-line manual step).
3. Create an **API token** with `R2 Storage: Edit` and store it as GitHub
   repository secrets (never in code):
   - `CLOUDFLARE_API_TOKEN`
   - `CLOUDFLARE_ACCOUNT_ID`
   - `R2_BUCKET`
4. Apply the **CORS rule** so the app origin may fetch assets cross-origin
   (`wrangler r2 bucket cors put` - also automated in
   `.github/workflows/publish-assets.yml`):

   ```json
   [{
     "AllowedOrigins": ["https://afyjaslamvp-create.github.io"],
     "AllowedMethods": ["GET", "HEAD"],
     "AllowedHeaders": ["*"],
     "ExposeHeaders": ["ETag"],
     "MaxAgeSeconds": 86400
   }]
   ```

   Add your TWA wrapper origin too if it differs.

## Publishing assets

Automated (CI): run the **Publish assets to R2** workflow after publishing
the library. It builds `dist/`, applies the CORS rule and uploads every
`dist/images/*` file with `Cache-Control: public, max-age=31536000, immutable`
(file names are SHA-256 prefixes, so they are safe to cache forever).

Locally (stdlib only, no wrangler needed):

```powershell
$env:R2_ACCOUNT_ID = "..."
$env:R2_ACCESS_KEY_ID = "..."
$env:R2_SECRET_ACCESS_KEY = "..."
$env:R2_BUCKET = "kdw-assets"
python content-repo/tools/publish_assets.py --dist content-repo/dist --apply-cors
```

## Pointing the library at R2

1. In `content-repo/content/library.json` add:

   ```json
   "assetsBaseUrl": "https://<your-r2-public-domain>/"
   ```

   (trailing slash required; must be https.)

2. `python tools/validate_content.py && python tools/build_content.py`
   The manifest then carries `assetsBaseUrl`.

3. Publish the content repo as usual (`publish.bat`). Apps on version 1.2.0+
   read the field; older apps ignore it and keep using the Pages copies, so
   both origins must hold the same files while old apps exist.

## Security rules

- No credentials in browser code, in the APK, or in this repository. Tokens
  live only in GitHub secrets / local environment variables.
- `assetsBaseUrl` must be https (enforced by validation and by the app).
- The asset host must send the CORS rule above; without it the browser
  blocks the cross-origin download.
- Assets are immutable and content-addressed; never overwrite an object in
  place - new content gets a new hash.
