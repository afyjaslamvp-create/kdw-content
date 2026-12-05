"""Add eight reviewed mini-lessons without regenerating existing authored work.

Run once, or rerun safely: entries/questions are upserted by stable IDs.
Sources were reviewed on 2026-11-15. Images are fetched only at authoring time.
"""
from __future__ import annotations

import io
import json
from pathlib import Path
from urllib.request import Request, urlopen

from PIL import Image, ImageOps

from gen_common import T, build_entry

CONTENT = Path(__file__).resolve().parent.parent / "content"
NASA_POLICY = "https://www.nasa.gov/nasa-brand-center/images-and-media/"
PHOTOS = [
    ("nasa-earth", "https://www.nasa.gov/wp-content/uploads/2023/03/as17-148-22727_lrg.jpg",
     "https://www.nasa.gov/image-article/apollo-17-blue-marble/", "Earth: the Blue Marble", "NASA / Apollo 17 crew",
     "The round Earth with blue oceans, white clouds, and Africa visible, photographed by Apollo 17."),
    ("nasa-sun", "https://d2pn8kiwq2w21t.cloudfront.net/original_images/contentdamsciencepsdphotojournalpiapia26pia26681PIA26681.jpg",
     "https://www.jpl.nasa.gov/images/pia26681-image-of-sun-from-nasas-solar-dynamics-observatory/",
     "The Sun through a space telescope", "NASA/GSFC/Solar Dynamics Observatory",
     "A space telescope view of the Sun in ultraviolet light, shown in gold; these are not its visible-light colours."),
]


def topic(pack, slug, title, summary, g1, g2, facts, vocab, activity, question, options, answer, source, image=None, related=None):
    return {"pack": pack, "topic": T(
        slug, title, summary, intro=f"Let’s investigate: {summary}", g1=g1, g2=g2,
        facts=facts, vocab=vocab, activity=activity, image=image,
        related=related or [], sources=[source], keywords=[term for term, _ in vocab],
        curiosity=f"How would you explain {title.lower()} to a friend?", mins=3,
        objectives=[summary],
    ), "question": question, "options": options, "answer": answer}


TOPICS = [
    topic("space-and-astronomy", "sunlight-journey", "Sunlight’s amazing journey", "Light takes about eight minutes to travel from the Sun to Earth.",
          "The Sun is our nearest star. It gives Earth light and warmth. Its light travels across space before it reaches us. Never look straight at the Sun.",
          "Sunlight is very fast, but space is enormous. Light leaving the Sun takes about eight minutes to reach Earth. The Sun also sends out ultraviolet light, which can harm our skin and eyes. Enjoy daylight safely with a grown-up. Never stare at the Sun, even through sunglasses.",
          [("A travelling light", "Sunlight takes about eight minutes to reach Earth."), ("Our nearest star", "The Sun is much closer to us than the other stars."), ("Stay safe", "Sunglasses do not make it safe to look straight at the Sun.")],
          [("star", "A huge glowing ball that makes its own light."), ("sunlight", "Light that comes from the Sun.")],
          ("Make a light journey", "Use a model indoors. Do not use the Sun for this activity.", ["A torch", "A ball", "A grown-up"], ["Ask a grown-up to shine a torch toward the ball, away from eyes.", "Pretend the torch is the Sun and the ball is Earth.", "Trace the journey of the light with your finger. The model shows the path, not the real travel time."]),
          "About how long does sunlight take to reach Earth?", ["Eight seconds", "Eight minutes", "Eight days"], 1,
          "https://kids.esa.int/our_nearest_star/", "nasa-sun", ["the-sun", "earth"]),
    topic("space-and-astronomy", "day-and-night-discovery", "Why does night follow day?", "Earth’s spin brings us daytime and night-time.",
          "Earth turns like a slow spinning ball. Our side has daytime when it faces the Sun. When our side turns away, it is night. One day and night together last about 24 hours.",
          "Earth rotates, or spins, on an imaginary line called its axis. Sunlight lights one half of Earth at a time. As our part turns into the light, we get daylight. As it turns away, we get night. Earth’s spin makes the Sun seem to move across our sky.",
          [("A spinning home", "Earth keeps turning even while we sleep."), ("One full turn", "A day and night together last about 24 hours."), ("Different places", "It can be daytime in one part of the world and night-time in another.")],
          [("rotate", "To spin around."), ("axis", "An imaginary line through a spinning object.")],
          ("Make a day-and-night model", "Explore Earth’s spin with a grown-up indoors.", ["A ball", "A torch", "A small sticker"], ["Put a sticker on the ball to mark your home.", "Ask a grown-up to shine the torch on the ball, away from eyes.", "Slowly turn the ball. Say day when the sticker is lit and night when it is dark."]),
          "What brings day and night to our part of Earth?", ["Earth spinning", "The Sun switching off", "Clouds covering the Sun"], 0,
          "https://spaceplace.nasa.gov/seasons/en/", "nasa-earth", ["earth", "the-sun"]),
    topic("space-and-astronomy", "moon-ice-detectives", "Ice hiding on the Moon", "Some very dark places on the Moon hold water ice.",
          "The Moon looks dry and dusty. But scientists have found water ice there. Some ice hides in very cold places near the Moon’s poles. It is not a lake where we can swim.",
          "Some deep craters near the Moon’s poles stay in shadow. Sunlight does not reach their floors, so they can stay extremely cold. Water can remain there as ice. Spacecraft help scientists look for it. The Moon has no rivers or open lakes like Earth’s.",
          [("Frozen water", "Ice is water in its solid form."), ("Cold hiding places", "Some polar craters have areas that stay in shadow."), ("Space detectives", "Scientists use spacecraft to study water on the Moon.")],
          [("crater", "A bowl-shaped hollow on a surface."), ("pole", "A region around the top or bottom of a world’s spinning axis.")],
          ("Design an ice explorer", "Plan a robot on paper. This is an imagination activity.", ["Paper", "Crayons"], ["Draw a robot that could visit a dark crater.", "Add a lamp and a tool to collect a sample.", "Tell a grown-up why your robot needs to work in the cold."]),
          "Where can water ice hide on the Moon?", ["In warm rivers", "In its forests", "In cold places near the poles"], 2,
          "https://science.nasa.gov/moon/facts/", "moon-surface", ["moon", "moon-rocks"]),
    topic("science-and-nature", "floating-ice-discovery", "Why do ice cubes float?", "Frozen water takes up more space than the same water did as a liquid.",
          "Put an ice cube in a bowl of water. It floats! Ice takes up more space than the same water before it froze. Some of the cube stays above the water.",
          "Density describes how much matter fits into a space. When water freezes, its tiny building blocks form a pattern with more space between them. Ice is less dense than liquid water, so it floats. This is why an iceberg can float even though it is huge.",
          [("Room to spread", "Water expands when it freezes."), ("A floating solid", "Ice is less dense than liquid water."), ("Hidden below", "Most of a floating ice cube sits under the water.")],
          [("freeze", "To change from liquid into solid."), ("density", "How much matter fits in a certain amount of space.")],
          ("Watch an ice cube", "Explore with a grown-up. Do not put ice in your mouth.", ["A bowl of water", "An ice cube", "A towel"], ["Place the bowl on a towel.", "Predict what the ice cube will do, then gently add it.", "Draw the part above the water and the part below. Watch it melt."]),
          "Why does ice float in liquid water?", ["It has no weight", "It is less dense than liquid water", "It is always full of air"], 1,
          "https://www.usgs.gov/water-science-school/science/water-density", related=["states-of-matter", "water-cycle-science"]),
    topic("science-and-nature", "thirsty-paper-discovery", "Can water climb paper?", "Water can move through tiny spaces in paper.",
          "Dip the end of a paper towel in water. Watch the wet patch climb! Water can travel through tiny spaces in the paper. Scientists call this capillary action.",
          "Capillary action moves water through tiny gaps. Water is attracted to the material around it, and water particles also attract one another. These pulls help water spread through a paper towel. Capillary action also helps water move in soil and plants, along with other processes.",
          [("Tiny pathways", "Paper towels contain small spaces where water can travel."), ("A helpful pull", "Water can stick to materials and to other water particles."), ("Water on the move", "Capillary action helps water move through soil.")],
          [("absorb", "To take liquid into tiny spaces."), ("capillary action", "Water moving through very small spaces.")],
          ("Watch a wet patch grow", "Try this simple water investigation with a grown-up.", ["A paper towel strip", "A shallow cup of water", "A tray"], ["Stand the cup on the tray.", "Dip only the bottom of the paper strip into the water.", "Watch where the wet edge goes. Draw what you notice after a few minutes."]),
          "What helps water travel up tiny spaces in a paper towel?", ["Capillary action", "The paper turning into ice", "A hidden pump"], 0,
          "https://www.usgs.gov/water-science-school/science/capillary-action-and-water", related=["plants-food", "mixtures-and-solutions"]),
    topic("marine-life", "tiny-ocean-oxygen-makers", "Tiny ocean oxygen makers", "Tiny living things in the ocean make oxygen using sunlight.",
          "The ocean has tiny living things that drift in the water. Some use sunlight to make food. As they do this, they release oxygen. Oxygen is a gas that animals need to live.",
          "Many tiny ocean drifters are called phytoplankton. They use sunlight to make food in a process called photosynthesis. This releases oxygen. Scientists estimate that the ocean makes about half of the oxygen produced on Earth. Ocean life also uses oxygen, so the sea is both a producer and a user.",
          [("Small but busy", "Many phytoplankton are too small to see without a microscope."), ("Sunlight helpers", "Photosynthesis uses light to make food and releases oxygen."), ("A shared gas", "Marine animals need oxygen too.")],
          [("oxygen", "A gas that people and many other animals need."), ("phytoplankton", "Tiny drifting organisms that can use light to make food.")],
          ("Draw a tiny ocean world", "Make a picture showing connections in the sea.", ["Paper", "Crayons"], ["Draw sunlight reaching the sea surface.", "Add tiny dots for phytoplankton and arrows for oxygen.", "Add animals that need oxygen. Explain your drawing to a grown-up."]),
          "What do phytoplankton use to help make food?", ["Sand", "Plastic", "Sunlight"], 2,
          "https://oceanservice.noaa.gov/facts/ocean-oxygen.html", related=["plankton", "ocean"]),
    topic("marine-life", "sea-sponge-discovery", "A sea sponge is an animal!", "A sea sponge gets food from water passing through its body.",
          "A sea sponge may look like a plant or a rock. It is an animal! Its body has tiny openings. Water flows through, bringing tiny bits of food and oxygen.",
          "Sea sponges usually stay attached to a surface. Water enters their many small openings, called pores. Inside, tiny moving structures help create a current. The sponge takes food and oxygen from the water and lets waste leave. Sponges come in many colours and shapes.",
          [("An animal that stays put", "A sponge can live attached to rocks or other surfaces."), ("Water pathways", "Water flows through a sponge’s porous body."), ("Many shapes", "Sponges can look like tubes, branching shapes, or rounded mounds.")],
          [("pore", "A very small opening."), ("filter", "To separate some things from a liquid as it passes through.")],
          ("Design a sponge city", "Use a drawing, rather than collecting a living sponge.", ["Paper", "Blue and yellow crayons"], ["Draw a sea sponge with many tiny openings.", "Add blue arrows showing water flowing through it.", "Add dots for food in the water. Tell a grown-up how your sponge eats."]),
          "How does a sea sponge get tiny bits of food?", ["From water flowing through its body", "By growing leaves", "By chasing fish"], 0,
          "https://oceanservice.noaa.gov/facts/sponge.html", related=["coral", "coral-reefs"]),
    topic("marine-life", "coral-teamwork-discovery", "Coral’s tiny teammates", "Many corals share their home with tiny algae.",
          "A coral is made of little animals called polyps. Many corals have tiny algae living inside them. The algae use sunlight to make food. These partners help one another.",
          "Many reef-building corals have algae living in their tissues. The coral gives the algae a sheltered home and materials they need. The algae make food using sunlight and share some with the coral. This helpful partnership is called symbiosis. Not every kind of coral has these algae.",
          [("Animal neighbours", "A coral polyp is a small animal."), ("A helpful team", "Many reef-building corals get food from their algae partners."), ("Colour clue", "Losing algae can make a coral turn white. This is called bleaching.")],
          [("polyp", "A tiny coral animal with a mouth and tentacles."), ("symbiosis", "A close living relationship between different kinds of organisms.")],
          ("Make a partner card", "Explain a helpful team using pictures.", ["Paper", "Crayons"], ["Draw a coral polyp and tiny algae inside it.", "Draw an arrow for the food shared by the algae.", "Draw a sheltered home around the algae. Explain how both partners benefit."]),
          "What do algae share with many reef-building corals?", ["Toy boats", "Food made using sunlight", "Sandwiches from land"], 1,
          "https://oceanservice.noaa.gov/facts/coral.html", related=["coral", "coral-bleaching"]),
]


def write(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def upsert(records, updates):
    positions = {record["id"]: index for index, record in enumerate(records)}
    for record in updates:
        if record["id"] in positions:
            records[positions[record["id"]]] = record
        else:
            positions[record["id"]] = len(records)
            records.append(record)


def main():
    photos = {}
    for image_id, url, source, title, creator, alt in PHOTOS:
        full = CONTENT / "images" / f"{image_id}.webp"
        thumb = CONTENT / "images" / f"{image_id}.thumb.webp"
        if not full.exists() or not thumb.exists():
            request = Request(url, headers={"User-Agent": "KidsDiscoveryWorld/1.0 (educational content authoring)"})
            with urlopen(request, timeout=45) as response:
                image = ImageOps.exif_transpose(Image.open(io.BytesIO(response.read()))).convert("RGB")
            for dest, size in [(full, (1280, 960)), (thumb, (320, 240))]:
                ImageOps.pad(image, size, method=Image.Resampling.LANCZOS, color="#101b24").save(dest, quality=82, method=6)
        photos[image_id] = (
            {"id": image_id, "full": f"images/{image_id}.webp", "thumb": f"images/{image_id}.thumb.webp", "width": 1280, "height": 960, "alt": alt},
            {"title": title, "creator": creator, "license": "Public domain (NASA)", "licenseUrl": NASA_POLICY,
             "sourceUrl": source, "attributionRequired": True, "modifications": "Resized and padded to a 4:3 frame; no scientific features removed."},
        )
    touched = set()
    for item in TOPICS:
        pack_id = item["pack"]
        path = CONTENT / "packs" / pack_id / f"{pack_id}.src.json"
        pack = json.loads(path.read_text(encoding="utf-8"))
        before = json.dumps(pack, sort_keys=True)
        record = item["topic"]
        slug = record["id"]
        prefix = f"discovery-{slug}"
        questions = [
            {"id": f"{prefix}-choice", "type": "multiple-choice", "prompt": item["question"], "options": item["options"],
             "answerIndex": item["answer"], "explanation": record["summary"], "tags": [slug], "difficulty": 1},
            {"id": f"{prefix}-true", "type": "true-false", "prompt": f"True or false about {record['title'].lower()}: {record['facts'][0][1]}",
             "answer": True, "explanation": record["facts"][0][1], "tags": [slug], "difficulty": 1},
            {"id": f"{prefix}-word", "type": "short-answer", "prompt": f"In {record['title'].lower()}, which word means: {record['vocab'][0][1]}",
             "acceptedAnswers": [record["vocab"][0][0]], "explanation": f"{record['vocab'][0][0]}: {record['vocab'][0][1]}", "tags": [slug], "difficulty": 2},
        ]
        entry = build_entry(pack_id, record, questions)
        # Grade-specific bodies are rendered separately by the app. Avoid
        # repeating the Grade 2 paragraph in a shared explanation section.
        entry["sections"] = [s for s in entry["sections"] if s["id"] != f"{slug}-explanation"]
        for section in entry["sections"]:
            # The hero already shows this photo. A hands-on activity needs
            # clear instructions rather than another copy of the same picture.
            if "activity" in section and section["activity"].get("imageId") == record["image"]:
                section["activity"].pop("imageId", None)
            for fact in section.get("facts", []):
                if fact.get("imageId") == record["image"]:
                    fact.pop("imageId", None)
        upsert(pack["entries"], [entry])
        upsert(pack["questions"], questions)
        if pack_id == "space-and-astronomy":
            for asset, attribution in photos.values():
                old_asset = next((a for a in pack["assets"] if a["id"] == asset["id"]), None)
                if old_asset:
                    asset = {**asset, "full": old_asset["full"], "thumb": old_asset["thumb"]}
                pack["assets"] = [a for a in pack["assets"] if a["id"] != asset["id"]] + [asset]
                pack["attributions"][asset["id"]] = attribution
            for existing in pack["entries"]:
                if existing["id"] == "earth":
                    existing["imageIds"] = ["nasa-earth"]
                elif existing["id"] == "the-sun":
                    existing["imageIds"] = ["nasa-sun"]
        if json.dumps(pack, sort_keys=True) != before:
            major, minor, patch = map(int, pack["packVersion"].split("."))
            pack["packVersion"] = f"{major}.{minor}.{patch + 1}"
            write(path, pack)
        touched.add(pack_id)
    credits_path = CONTENT / "attributions.json"
    credits = json.loads(credits_path.read_text(encoding="utf-8"))
    credits.update({key: credit for key, (_, credit) in photos.items()})
    write(credits_path, credits)
    print(f"Added or refreshed {len(TOPICS)} topics and {len(TOPICS) * 3} questions across {len(touched)} subjects.")


if __name__ == "__main__":
    main()
