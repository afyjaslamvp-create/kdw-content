"""Upgrade legacy entries so every entry has Grade 1 and Grade 2 content.

Legacy entries (hand written before the section model existed) have only a
`body`, a list of plain `facts` strings and no `sections`. That means the
"Reading level" switch did nothing for them and they had no inline quick
quiz.

This tool rewrites those entries in place:

* `grade1`  - the first, simplest sentence of the body.
* `grade2`  - the whole body plus the fact sentences, so Grade 2 clearly has
  more detail than Grade 1.
* `sections` - a Grade 1 explanation section, a Grade 2 explanation section
  and a facts section (the legacy fact strings become fact cards).
* a quick quiz section when the pack already contains a legacy question whose
  image matches the entry.

Nothing else is touched: ids, titles, summaries, images, keywords and reading
time stay exactly as they were, so progress saved against an entry id keeps
working. Running it twice changes nothing the second time.

    python tools/upgrade_legacy.py            # all packs
    python tools/upgrade_legacy.py --check    # report only, write nothing
"""

from __future__ import annotations

import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
CONTENT_DIR = os.path.join(ROOT, "content")
PACKS_DIR = os.path.join(CONTENT_DIR, "packs")


def sentences(text: str) -> list[str]:
    """Split a paragraph into sentences."""
    parts = re.split(r"(?<=[.!?])\s+", (text or "").strip())
    return [p.strip() for p in parts if p.strip()]


def build_grade_texts(entry: dict) -> tuple[str, str]:
    """Grade 1 = simple first sentence, Grade 2 = full body plus facts."""
    body = (entry.get("body") or "").strip()
    facts = [f.strip() for f in (entry.get("facts") or []) if f and f.strip()]
    parts = sentences(body)

    if parts:
        simple = parts[0]
        if len(simple) < 40 and len(parts) > 1:
            simple = " ".join(parts[:2])
    else:
        simple = (entry.get("summary") or "").strip()

    detail_parts = list(parts)
    for fact in facts:
        text = fact if fact.endswith((".", "!", "?")) else fact + "."
        if text not in detail_parts:
            detail_parts.append(text)
    detailed = " ".join(detail_parts).strip()

    if not detailed:
        detailed = simple
    if detailed == simple and facts:
        detailed = simple + " " + " ".join(
            f if f.endswith((".", "!", "?")) else f + "." for f in facts
        )
    if detailed == simple:
        detailed = simple + " Here is more detail about it."
    return simple, detailed


STOP_WORDS = {
    "about", "after", "again", "also", "always", "and", "are", "because", "been",
    "being", "before", "both", "but", "can", "could", "did", "does", "each",
    "for", "from", "had", "has", "have", "help", "her", "him", "his", "how",
    "into", "its", "like", "make", "many", "more", "most", "not", "our", "out",
    "she", "should", "some", "such", "than", "that", "the", "their", "them",
    "then", "there", "these", "they", "this", "those", "through", "too", "under",
    "until", "use", "very", "was", "were", "what", "when", "where", "which",
    "while", "who", "why", "will", "with", "would", "you", "your",
}


def make_legacy_question(entry: dict, short: str) -> dict | None:
    """Build one fill-in-the-blank question for a legacy entry.

    The word to blank is taken from the entry's own keywords, so the question
    can only ever be answered from the text the child just read.
    """
    body = (entry.get("body") or "").strip()
    if not body:
        return None
    parts = sentences(body)
    keywords = [k for k in (entry.get("keywords") or []) if isinstance(k, str) and k]
    for keyword in keywords:
        word = keyword.strip()
        if len(word) < 4 or word.lower() in STOP_WORDS:
            continue
        for part in parts:
            match = re.search(rf"\b{re.escape(word)}\b", part, flags=re.IGNORECASE)
            if not match:
                continue
            prompt = part[: match.start()] + "_____" + part[match.end():]
            if not prompt.endswith((".", "!", "?")):
                prompt += "."
            return {
                "id": f"{short}-legacy-{entry['id']}",
                "type": "fill-blank",
                "prompt": prompt,
                "acceptedAnswers": [word.lower()],
                "explanation": part,
                "difficulty": 1,
                "tags": [entry["id"]],
            }
    # Fall back to a true/false question built from the first fact.
    facts = [f.strip() for f in (entry.get("facts") or []) if f and f.strip()]
    if facts:
        text = facts[0] if facts[0].endswith((".", "!", "?")) else facts[0] + "."
        return {
            "id": f"{short}-legacy-{entry['id']}",
            "type": "true-false",
            "prompt": f"True or false: {text[0].lower() + text[1:]}",
            "answer": True,
            "explanation": text,
            "difficulty": 1,
            "tags": [entry["id"]],
        }
    return None


def build_sections(entry: dict, simple: str, detailed: str, quiz_id: str | None) -> list[dict]:
    eid = entry["id"]
    sections: list[dict] = []
    g1_paragraphs = [p for p in re.split(r"\n+", simple) if p.strip()]
    g2_paragraphs = [p for p in re.split(r"\n+", detailed) if p.strip()]

    sections.append(
        {
            "id": f"{eid}-grade1",
            "title": "The simple version",
            "type": "explanation",
            "grade": "1",
            "paragraphs": g1_paragraphs,
        }
    )
    sections.append(
        {
            "id": f"{eid}-grade2",
            "title": "Learn more",
            "type": "explanation",
            "grade": "2",
            "paragraphs": g2_paragraphs,
        }
    )

    facts = [f.strip() for f in (entry.get("facts") or []) if f and f.strip()]
    if facts:
        sections.append(
            {
                "id": f"{eid}-facts",
                "title": "Amazing facts",
                "type": "facts",
                "grade": "both",
                "facts": [
                    {"title": f"Fact {index + 1}", "text": text}
                    for index, text in enumerate(facts)
                ],
            }
        )

    if quiz_id:
        sections.append(
            {
                "id": f"{eid}-quiz",
                "title": "Quick quiz",
                "type": "quiz",
                "grade": "both",
                "questionId": quiz_id,
            }
        )
    return sections


def upgrade_pack(pack_id: str, check_only: bool) -> tuple[str, int]:
    path = os.path.join(PACKS_DIR, pack_id, f"{pack_id}.src.json")
    pack = json.load(open(path, encoding="utf-8"))

    questions = pack.get("questions", [])
    short = pack_id.split("-")[0]
    # Legacy questions are the ones the generator did not make.
    legacy_questions = [
        q for q in questions if not re.match(rf"^{re.escape(short)}-g.+-\d+$", str(q.get("id", "")))
    ]
    quiz_by_image: dict[str, str] = {}
    for q in legacy_questions:
        image_id = q.get("imageId")
        if isinstance(image_id, str) and image_id and image_id not in quiz_by_image:
            quiz_by_image[image_id] = q["id"]

    upgraded = 0
    with_quiz = 0
    added_questions = 0
    existing_q_ids = {str(q.get("id")) for q in questions}
    for entry in pack.get("entries", []):
        if entry.get("sections"):
            continue  # already structured
        simple, detailed = build_grade_texts(entry)
        entry["grade1"] = {
            "body": simple,
            "keyWords": list(entry.get("keywords") or [])[:4],
        }
        entry["grade2"] = {
            "body": detailed,
            "keyWords": list(entry.get("keywords") or [])[:4],
        }
        quiz_id = quiz_by_image.get(entry["id"])
        if not quiz_id:
            new_question = make_legacy_question(entry, short)
            if new_question and new_question["id"] not in existing_q_ids:
                pack.setdefault("questions", []).append(new_question)
                existing_q_ids.add(new_question["id"])
                added_questions += 1
                quiz_id = new_question["id"]
        entry["sections"] = build_sections(entry, simple, detailed, quiz_id)
        upgraded += 1
        if quiz_id:
            with_quiz += 1

    if upgraded and not check_only:
        pack["packVersion"] = _next_version(pack.get("packVersion", "1.0.0"))
        with open(path, "w", encoding="utf-8") as handle:
            json.dump(pack, handle, ensure_ascii=False, indent=2)
            handle.write("\n")
    verb = "would upgrade" if check_only else "upgraded"
    return (
        f"{pack_id}: {verb} {upgraded} legacy entries "
        f"({with_quiz} with a quick quiz, {added_questions} new questions) "
        f"v{pack.get('packVersion')}",
        upgraded,
    )


def _next_version(version: str) -> str:
    major, minor, patch = (int(part) for part in version.split("."))
    return f"{major}.{minor + 1}.{patch}"


def main() -> int:
    args = [a for a in sys.argv[1:] if not a.startswith("-")]
    check_only = "--check" in sys.argv[1:]
    pack_ids = args or sorted(
        d for d in os.listdir(PACKS_DIR) if os.path.isdir(os.path.join(PACKS_DIR, d))
    )
    total = 0
    for pack_id in pack_ids:
        line, count = upgrade_pack(pack_id, check_only)
        print(line)
        total += count
    print(f"TOTAL legacy entries {verb_word(check_only)}: {total}")
    return 0


def verb_word(check_only: bool) -> str:
    return "to upgrade" if check_only else "upgraded"


if __name__ == "__main__":
    raise SystemExit(main())
