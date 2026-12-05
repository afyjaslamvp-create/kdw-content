"""Merge generated topic data into the authored pack files.

    python tools/generate_library.py            # all packs
    python tools/generate_library.py uae-discovery

For each pack it loads content/packs/<id>/<id>.src.json, imports
tools/gen/topics_<id>.py (TOPICS list, optional DIAGRAMS dict) and appends
entries/questions that are not already present. Existing entries, questions
and assets are never modified, so learning progress keyed by id stays valid.
Pack version is bumped to the next minor.
"""

from __future__ import annotations

import importlib.util
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

from content_lib import VERSION_RE, write_json  # noqa: E402
from gen_common import build_entry, build_questions  # noqa: E402

CONTENT_DIR = os.path.join(ROOT, "content")
GEN_DIR = os.path.join(HERE, "gen")


def _next_version(version: str) -> str:
    major, minor, patch = (int(p) for p in version.split("."))
    return f"{major}.{minor + 1}.{patch}"


def svg_asset(asset_id: str, title: str, kind: str, items: list[str], pack_id: str) -> tuple[str, dict, dict]:
    """Render a simple labelled SVG diagram. Returns (svg_text, asset, attribution)."""
    palette = ["#2f6fed", "#14804a", "#b45309", "#b42318", "#7c3aed", "#0e7490"]
    w, h = 800, 460
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" font-family="Verdana, Arial, sans-serif">',
        f'<rect width="{w}" height="{h}" rx="24" fill="#ffffff"/>',
        f'<text x="{w/2:.0f}" y="44" text-anchor="middle" font-size="30" font-weight="bold" fill="#1f2933">{_esc(title)}</text>',
    ]
    n = len(items)
    if kind == "cycle" and n >= 3:
        cx, cy, r = w / 2, h / 2 + 20, 150
        for i, label in enumerate(items):
            angle = -90 + i * 360 / n
            import math

            x = cx + r * math.cos(math.radians(angle))
            y = cy + r * math.sin(math.radians(angle))
            parts.append(
                f'<circle cx="{x:.0f}" cy="{y:.0f}" r="58" fill="{palette[i % len(palette)]}"/>'
            )
            parts.append(
                f'<text x="{x:.0f}" y="{y + 6:.0f}" text-anchor="middle" font-size="17" font-weight="bold" fill="#ffffff">{_esc(_short(label))}</text>'
            )
            na = -90 + (i + 1) * 360 / n
            ax = cx + (r - 70) * math.cos(math.radians((angle + na) / 2))
            ay = cy + (r - 70) * math.sin(math.radians((angle + na) / 2))
            parts.append(f'<text x="{ax:.0f}" y="{ay:.0f}" text-anchor="middle" font-size="24" fill="#5b6b7c">➜</text>')
    elif kind == "steps":
        bw, gap = 140, (w - 80 - 140 * n) / max(1, n - 1)
        for i, label in enumerate(items):
            x = 40 + i * (bw + gap)
            y = h / 2 - 10
            parts.append(f'<rect x="{x:.0f}" y="{y}" width="{bw}" height="90" rx="16" fill="{palette[i % len(palette)]}"/>')
            parts.append(
                f'<text x="{x + bw/2:.0f}" y="{y + 40:.0f}" text-anchor="middle" font-size="16" font-weight="bold" fill="#ffffff">{_esc(_short(label, 3))}</text>'
            )
            parts.append(
                f'<text x="{x + bw/2:.0f}" y="{y + 66:.0f}" text-anchor="middle" font-size="14" fill="#eaf0ff">{i + 1}</text>'
            )
            if i < n - 1:
                parts.append(f'<text x="{x + bw + gap/2:.0f}" y="{y + 55:.0f}" text-anchor="middle" font-size="26" fill="#5b6b7c">→</text>')
    else:  # "parts": one centre, spokes
        cx, cy = w / 2, h / 2 + 20
        parts.append(f'<circle cx="{cx:.0f}" cy="{cy:.0f}" r="70" fill="{palette[0]}"/>')
        parts.append(f'<text x="{cx:.0f}" y="{cy + 8:.0f}" text-anchor="middle" font-size="18" font-weight="bold" fill="#ffffff">{_esc(_short(title, 3))}</text>')
        import math

        for i, label in enumerate(items[:8]):
            angle = -90 + i * 360 / min(n, 8)
            x = cx + 250 * math.cos(math.radians(angle))
            y = cy + 160 * math.sin(math.radians(angle))
            parts.append(f'<line x1="{cx:.0f}" y1="{cy:.0f}" x2="{x:.0f}" y2="{y:.0f}" stroke="#d7e0ec" stroke-width="3"/>')
            parts.append(f'<circle cx="{x:.0f}" cy="{y:.0f}" r="10" fill="{palette[(i + 1) % len(palette)]}"/>')
            parts.append(
                f'<text x="{x:.0f}" y="{y - 18:.0f}" text-anchor="middle" font-size="16" font-weight="bold" fill="#1f2933">{_esc(_short(label, 4))}</text>'
            )
    parts.append("</svg>")
    svg = "\n".join(parts)
    rel = f"images/{pack_id}/{asset_id}.svg"
    asset = {"id": asset_id, "full": rel, "thumb": rel, "alt": title}
    attribution = {
        "title": f"{title} (diagram)",
        "creator": "Kids Discovery World",
        "license": "CC0 1.0 (created for this project)",
        "licenseUrl": "https://creativecommons.org/publicdomain/zero/1.0/",
        "sourceUrl": "https://github.com/afyjaslamvp-create/kdw-content",
        "attributionRequired": False,
        "modifications": "Diagram drawn programmatically from the topic content.",
    }
    return svg, asset, attribution


def _esc(text: str) -> str:
    return (
        str(text)
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )


def _short(text: str, words: int = 6) -> str:
    parts = str(text).split()
    return " ".join(parts[:words]) + ("…" if len(parts) > words else "")


def load_topics(pack_id: str):
    import glob

    paths = sorted(glob.glob(os.path.join(GEN_DIR, f"topics_{pack_id}*.py")))
    if not paths:
        return None, None
    topics: list[dict] = []
    diagrams: dict = {}
    for path in paths:
        spec = importlib.util.spec_from_file_location(
            f"topics_{pack_id}_{os.path.basename(path)}", path
        )
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        topics.extend(getattr(module, "TOPICS", []))
        diagrams.update(getattr(module, "DIAGRAMS", {}))
    return topics, diagrams


def merge_pack(pack_id: str) -> str:
    topics, diagrams = load_topics(pack_id)
    if topics is None:
        return f"skip {pack_id}: no tools/gen/topics_{pack_id}.py"
    path = os.path.join(CONTENT_DIR, "packs", pack_id, f"{pack_id}.src.json")
    pack = json.load(open(path, encoding="utf-8"))

    existing_entry_ids = {e["id"] for e in pack.get("entries", [])}
    existing_q_ids = {q["id"] for q in pack.get("questions", [])}
    existing_asset_ids = {a["id"] for a in pack.get("assets", [])}

    # Diagrams first: entries may reference the new svg assets.
    if diagrams:
        for asset_id, spec in diagrams.items():
            if asset_id in existing_asset_ids:
                continue
            svg, asset, attribution = svg_asset(
                asset_id, spec["title"], spec.get("kind", "parts"), spec["items"], pack_id
            )
            full_path = os.path.join(CONTENT_DIR, asset["full"])
            os.makedirs(os.path.dirname(full_path), exist_ok=True)
            with open(full_path, "w", encoding="utf-8") as handle:
                handle.write(svg)
            pack.setdefault("assets", []).append(asset)
            pack.setdefault("attributions", {})[asset_id] = attribution

    short = pack_id.split("-")[0]

    def gen_pat(slug: str) -> "re.Pattern[str]":
        # Exact match: questions generated for entry "<slug>" are "<short>-g<slug>-N".
        return re.compile(rf"^{re.escape(short)}-g{re.escape(slug)}-\d+$")

    # Entries we generated earlier are recognised by their generated question
    # ids and are upserted (replaced). Legacy entries are NEVER touched: if a
    # topic id collides with a legacy id, the topic is renamed (or mapped onto
    # an earlier renamed variant of itself).
    entries = pack.setdefault("entries", [])
    q_ids = [str(q.get("id", "")) for q in pack.get("questions", [])]
    our_ids = {
        str(e.get("id", ""))
        for e in entries
        if any(gen_pat(str(e.get("id", ""))).match(q) for q in q_ids)
    }
    taken = {e["id"] for e in entries}
    renamed: dict[str, str] = {}
    for topic in topics:
        slug = topic["id"]
        if slug in our_ids:
            continue  # upserted below
        # An earlier run may have renamed this very topic (legacy collision):
        # reuse that generated id instead of creating a new duplicate.
        variants = [i for i in our_ids if re.fullmatch(re.escape(slug) + r"-\d+", i)]
        if variants:
            topic["id"] = variants[0]
            continue
        if slug in taken:
            n = 2
            while f"{slug}-{n}" in taken or f"{slug}-{n}" in our_ids:
                n += 1
            renamed[slug] = f"{slug}-{n}"
            slug = renamed[slug]
        taken.add(slug)
        topic["id"] = slug
    known_ids = taken | {t["id"] for t in topics}

    added_entries = 0
    added_questions = 0
    for topic in topics:
        slug = topic["id"]
        # Related topics must live in the same pack - drop cross-pack links.
        rel = [renamed.get(r, r) for r in topic["related"]]
        topic = {**topic, "related": [r for r in rel if r in known_ids]}
        # Drop previously generated questions for this topic so re-runs are clean.
        pack["questions"] = [q for q in pack.get("questions", []) if not gen_pat(slug).match(str(q.get("id", "")))]
        existing_q_ids = {q["id"] for q in pack["questions"]}
        qs = build_questions(pack_id, topic, topic.get("image"))
        qs = [q for q in qs if q["id"] not in existing_q_ids]
        entry = build_entry(pack_id, topic, qs)
        if slug in our_ids:
            for i, e in enumerate(entries):
                if e.get("id") == slug:
                    entries[i] = entry
                    break
        else:
            entries.append(entry)
        pack["questions"].extend(qs)
        added_entries += 1
        added_questions += len(qs)

    if added_entries:
        pack["packVersion"] = _next_version(pack.get("packVersion", "1.0.0"))
    write_json(path, pack)
    return f"{pack_id}: +{added_entries} entries, +{added_questions} questions (v{pack['packVersion']})"


def main() -> int:
    wanted = sys.argv[1:]
    packs_dir = os.path.join(CONTENT_DIR, "packs")
    ids = wanted or sorted(
        d for d in os.listdir(packs_dir) if os.path.isdir(os.path.join(packs_dir, d))
    )
    for pack_id in ids:
        print(merge_pack(pack_id))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
