"""Shared builder that turns compact topic records into rich pack content.

Each authored topic is a plain dict (see T() below). The builder expands it
into the full Grade 1 / Grade 2 entry model plus 3-4 unique questions, every
one with an explanation. Hand-written packs keep their existing entries and
questions untouched; generated ones are appended with fresh ids.
"""

from __future__ import annotations

import re

SECTION_EMOJI = {
    "intro": "👋",
    "explanation": "📖",
    "steps": "🪜",
    "facts": "✨",
    "examples": "🌍",
    "vocabulary": "🔤",
    "activity": "🔬",
    "quiz": "❓",
    "curiosity": "🌟",
    "related": "➡️",
}


def T(
    id: str,
    title: str,
    summary: str,
    *,
    intro: str = "",
    g1: str = "",
    g2: str = "",
    g1kw: list[str] | None = None,
    g2kw: list[str] | None = None,
    facts: list[tuple[str, str]] | None = None,
    vocab: list[tuple[str, str]] | None = None,
    examples: list[str] | None = None,
    steps: list[str] | None = None,
    activity: tuple[str, str, list[str], list[str]] | None = None,
    related: list[str] | None = None,
    keywords: list[str] | None = None,
    mins: int = 2,
    image: str | None = None,
    diagram: str | None = None,
    diagram_caption: str = "",
    curiosity: str = "",
    qa: list[tuple[str, str, str]] | None = None,
    objectives: list[str] | None = None,
    difficulty: int = 1,
    sources: list[str] | None = None,
) -> dict:
    """One compact topic record. qa entries are (prompt, answer, explanation)."""
    return {
        "id": id,
        "title": title,
        "summary": summary,
        "intro": intro,
        "g1": g1,
        "g2": g2,
        "g1kw": g1kw or [],
        "g2kw": g2kw or [],
        "facts": facts or [],
        "vocab": vocab or [],
        "examples": examples or [],
        "steps": steps or [],
        "activity": activity,
        "related": related or [],
        "keywords": keywords or [],
        "mins": mins,
        "image": image,
        "diagram": diagram,
        "diagram_caption": diagram_caption,
        "curiosity": curiosity,
        "qa": qa or [],
        "objectives": objectives or [],
        "difficulty": difficulty,
        "sources": sources or [],
    }


def _slug(title: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")


def build_questions(pack_id: str, topic: dict, image: str | None) -> list[dict]:
    """Create 3-4 diverse, unique questions for one topic."""
    slug = topic["id"]
    title = topic["title"]
    qs: list[dict] = []
    n = [0]

    def next_id() -> str:
        n[0] += 1
        return f"{pack_id.split('-')[0]}-g{slug}-{n[0]}"

    def add(q: dict) -> None:
        q["id"] = next_id()
        q.setdefault("difficulty", topic["difficulty"])
        q.setdefault("tags", [slug])
        if image and not q.get("imageId"):
            q["imageId"] = image
        qs.append(q)

    # 1. A short-answer or multiple-choice question from the authored qa seeds.
    for prompt, answer, explanation in topic["qa"][:2]:
        if len(qs) >= 2:
            break
        add(
            {
                "type": "short-answer",
                "prompt": prompt if prompt.endswith("?") else prompt + "?",
                "acceptedAnswers": [answer],
                "explanation": explanation,
            }
        )

    # 2. A true/false question from the first fact (stated as true).
    if topic["facts"] and len(qs) < 4:
        f_title, f_text = topic["facts"][0]
        add(
            {
                "type": "true-false",
                "prompt": f"True or false: {f_title[0].lower() + f_title[1:]} - {f_text}",
                "answer": True,
                "explanation": f_text,
            }
        )

    # 3. A fill-in-the-blank built from the first vocabulary term, blanked out
    #    of the grade 2 text when possible.
    if topic["vocab"] and len(qs) < 5:
        term, definition = topic["vocab"][0]
        body = topic["g2"] or topic["g1"] or topic["summary"]
        sentence = ""
        for part in re.split(r"(?<=[.!?]) ", body):
            if term.lower() in part.lower():
                sentence = part
                break
        if not sentence:
            sentence = f"{title} is known for: {definition}"
        prompt = re.sub(re.escape(term), "_____", sentence, count=1, flags=re.IGNORECASE)
        if "_____" not in prompt:
            prompt = f"{sentence} The missing word is _____."
        accepted = {term.lower(), term.lower().replace("-", " "), term.lower().replace(" ", "-")}
        add(
            {
                "type": "fill-blank",
                "prompt": prompt if prompt.endswith((".", "!", "?")) else prompt + ".",
                "acceptedAnswers": sorted(accepted),
                "explanation": f"{term}: {definition}",
            }
        )

    # 4. An ordering question when the topic has a natural sequence.
    if topic["steps"] and len(topic["steps"]) >= 3 and len(qs) < 5:
        items = [re.sub(r"^[^:]*:\s*", "", s)[:80] for s in topic["steps"][:5]]
        add(
            {
                "type": "ordering",
                "prompt": f"Put these {title.lower()} steps in the right order:",
                "items": items,
                "explanation": " → ".join(items),
            }
        )

    # 5. A matching question from vocabulary when there are enough terms.
    if len(topic["vocab"]) >= 4 and len(qs) < 5:
        pairs = [
            {"left": term, "right": definition[:60]}
            for term, definition in topic["vocab"][:6]
        ]
        rights = [p["right"] for p in pairs]
        if len(set(rights)) == len(rights):
            add(
                {
                    "type": "matching",
                    "prompt": f"Match each {title.lower()} word to its meaning:",
                    "pairs": pairs,
                    "explanation": "; ".join(f"{p['left']} = {p['right']}" for p in pairs),
                }
            )

    # 6. Multiple-choice questions from facts (distinct prompts per topic).
    mc_prompts = [
        f"Which fact about {title.lower()} is true?",
        f"Which statement about {title.lower()} is correct?",
        f"Pick the true statement about {title.lower()}:",
    ]
    for i, (f_title, f_text) in enumerate(topic["facts"]):
        if len(qs) >= 5:
            break
        others = [t for t, _ in topic["facts"] if t != f_title][:2]
        options = [f_title] + others + ["None of these"]
        add(
            {
                "type": "multiple-choice",
                "prompt": mc_prompts[min(i, len(mc_prompts) - 1)],
                "options": options[:4],
                "answerIndex": 0,
                "explanation": f_text,
            }
        )

    # Guarantee at least 3 questions per topic.
    while len(qs) < 3:
        prompt, answer, explanation = (
            topic["qa"][0]
            if topic["qa"]
            else (f"What do you know about {title.lower()}?", title, topic["summary"])
        )
        add(
            {
                "type": "short-answer",
                "prompt": f"{prompt} (Think about {title.lower()}.)",
                "acceptedAnswers": [answer, title.lower()],
                "explanation": explanation,
            }
        )

    return qs


def build_entry(pack_id: str, topic: dict, questions: list[dict]) -> dict:
    """Expand one topic record into the full structured entry model.

    `questions` are the generated question records for this topic. The inline
    quick quiz points at one of them: a fill-in-the-blank question for topics
    aimed at Grade 2 and above, and the first question otherwise.
    """
    slug = topic["id"]
    question_ids = [q["id"] for q in questions]
    sections: list[dict] = []
    def sec(sid: str, stype: str, title: str, **fields) -> None:
        section = {"id": f"{slug}-{sid}", "title": title, "type": stype, "grade": "both"}
        section.update(fields)
        sections.append(section)

    if topic["intro"]:
        sec("intro", "intro", "Something to wonder about", curiosity=topic["intro"])

    detail_paragraphs = [p for p in re.split(r"\n+", topic["g2"].strip()) if p.strip()]
    if detail_paragraphs:
        sec("explanation", "explanation", f"How {topic['title'].lower()} works", paragraphs=detail_paragraphs)

    if topic["steps"]:
        sec("steps", "steps", f"{topic['title']} step by step", steps=topic["steps"])

    if topic["facts"]:
        sec(
            "facts",
            "facts",
            "Amazing facts",
            facts=[
                {"title": t, "text": x, **({"imageId": topic["image"]} if topic["image"] and i == 0 else {})}
                for i, (t, x) in enumerate(topic["facts"])
            ],
        )

    if topic["examples"]:
        sec("examples", "examples", f"{topic['title']} in real life", examples=topic["examples"])

    if topic["vocab"]:
        sec(
            "vocab",
            "vocabulary",
            "Words to know",
            vocabulary=[{"term": t, "definition": d} for t, d in topic["vocab"]],
        )

    if topic["activity"]:
        title, desc, materials, steps = topic["activity"]
        sec(
            "activity",
            "activity",
            "Try it yourself",
            activity={
                "title": title,
                "description": desc,
                "materials": materials,
                "steps": steps,
                **({"imageId": topic["image"]} if topic["image"] else {}),
            },
        )

    if topic["diagram"]:
        sec(
            "diagram",
            "explanation",
            topic["diagram_caption"] or f"{topic['title']} diagram",
            diagrams=[
                {
                    "id": f"{slug}-diagram",
                    "imageId": topic["diagram"],
                    "caption": topic["diagram_caption"] or f"Diagram of {topic['title']}",
                    "labels": [],
                }
            ],
        )

    if question_ids:
        # Older children get a fill-in-the-blank in the inline quiz, because it
        # asks them to recall the exact word they just read.
        quiz_question = question_ids[0]
        if topic.get("difficulty", 1) >= 2:
            for question in questions:
                if question.get("type") == "fill-blank":
                    quiz_question = question["id"]
                    break
        sec("quiz", "quiz", "Quick quiz", questionId=quiz_question)

    if topic["curiosity"]:
        sec("curiosity", "curiosity", "Something to wonder about", grade="2", curiosity=topic["curiosity"])

    if topic["related"]:
        sec("related", "related", "Keep exploring", relatedIds=topic["related"][:6])

    if not topic["g1kw"] and topic["vocab"]:
        topic = {**topic, "g1kw": [t for t, _ in topic["vocab"][:4]]}
    if not topic["g2kw"] and topic["vocab"]:
        topic = {**topic, "g2kw": [t for t, _ in topic["vocab"][2:6]] or [t for t, _ in topic["vocab"][:4]]}

    entry = {
        "id": slug,
        "title": topic["title"],
        "summary": topic["summary"],
        "grade1": {"body": topic["g1"], "keyWords": topic["g1kw"]},
        "grade2": {"body": topic["g2"], "keyWords": topic["g2kw"]},
        "sections": sections,
        "imageIds": [topic["image"]] if topic["image"] else [],
        "keywords": topic["keywords"] or [_slug(topic["title"])],
        "readMinutes": topic["mins"],
        "difficulty": topic["difficulty"],
        "learningObjectives": topic["objectives"],
        "relatedIds": topic["related"][:6],
    }
    if topic["intro"]:
        entry["introduction"] = topic["intro"]
    if topic["curiosity"]:
        entry["curiosityQuestion"] = topic["curiosity"]
    if topic["sources"]:
        entry["sources"] = topic["sources"]
    return entry
