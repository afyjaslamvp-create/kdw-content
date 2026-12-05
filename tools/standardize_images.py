"""Create uniform WebP derivatives, keeping original source files untouched.

Run after authoring or fetching pictures. Full frames: 1280x960; thumbnails:
320x240. Contain/pad preserves whole subjects, portrait faces, flags and labels.
SVG diagrams stay vector-based and are fitted without cropping by the app.
"""
from __future__ import annotations

import json
from pathlib import Path
from PIL import Image, ImageOps

CONTENT = Path(__file__).resolve().parent.parent / "content"
NOTE = "Resized proportionally and padded to a uniform 4:3 frame; original retained."


def main():
    built = set()
    for path in sorted((CONTENT / "packs").glob("*/*.src.json")):
        pack = json.loads(path.read_text(encoding="utf-8"))
        if not pack.get('entries') and not pack.get('questions'):
            continue
        changed = False
        for asset in pack.get("assets", []):
            modified = False
            for kind, size in [("full", (1280, 960)), ("thumb", (320, 240))]:
                source = Path(asset[kind])
                if source.suffix.lower() == ".svg":
                    continue
                if source.parts[:2] == ("images", "standardized"):
                    continue
                dest = Path("images/standardized") / source.relative_to("images").with_suffix(".webp")
                if dest not in built:
                    image = ImageOps.exif_transpose(Image.open(CONTENT / source)).convert("RGB")
                    # Limit upscaling: keep small originals sharp in a quiet frame.
                    image.thumbnail(size, Image.Resampling.LANCZOS)
                    canvas = Image.new("RGB", size, "#f0f4ed")
                    canvas.paste(image, ((size[0] - image.width) // 2, (size[1] - image.height) // 2))
                    (CONTENT / dest).parent.mkdir(parents=True, exist_ok=True)
                    canvas.save(CONTENT / dest, format="WEBP", quality=82, method=6)
                    built.add(dest)
                asset[kind] = dest.as_posix()
                modified = True
            if modified:
                asset["width"], asset["height"] = 1280, 960
                credit = pack["attributions"].get(asset["id"])
                if credit and NOTE not in credit.get("modifications", ""):
                    credit["modifications"] = (credit.get("modifications", "") + " " + NOTE).strip()[:500]
                changed = True
        if changed:
            major, minor, patch = map(int, pack["packVersion"].split("."))
            pack["packVersion"] = f"{major}.{minor}.{patch + 1}"
            path.write_text(json.dumps(pack, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    library_path = CONTENT / "library.json"
    library = json.loads(library_path.read_text(encoding="utf-8"))
    if built:
        library["libraryVersion"] = "2026.11.15-2"
        library["libraryVersionNumber"] = max(4, library["libraryVersionNumber"] + 1)
        library_path.write_text(json.dumps(library, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Created {len(built)} uniform image derivatives. Originals preserved.")


if __name__ == "__main__":
    main()
