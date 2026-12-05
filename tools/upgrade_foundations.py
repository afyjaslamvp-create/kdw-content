"""Apply the 50-lesson foundation collection without changing stable entry IDs.

Existing questions are retained for history/revision; new reviewed questions
are used by default practice in these subjects. Reports state remaining gaps
instead of labelling the entire library as reviewed.
"""
import copy
import html
import json
import re
import textwrap
from pathlib import Path
from foundations_data import LESSONS

ROOT = Path(__file__).resolve().parent.parent
CONTENT = ROOT / 'content'
DATE = '2026-11-15'
SOURCE_FIXES = {
    'states-of-matter': 'https://www.nesdis.noaa.gov/about/k-12-education/understanding-our-planet/water-cycle-board-game',
    'habitats': 'https://www.nps.gov/teachers/classrooms/basics-of-habitat.htm',
    'how-seeds-travel': 'https://www.kew.org/read-and-watch/plant-seed-dispersal-animal-poo',
}


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def memory_card(title, words, wonder, pack_id):
    """Original vector teaching card, deliberately labelled as a word diagram."""
    esc = html.escape
    parts = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1280 960" role="img">',
             '<rect width="1280" height="960" fill="#edf3df"/>',
             '<rect x="70" y="70" width="1140" height="820" rx="45" fill="#ffffff"/>',
             '<g font-family="Verdana, sans-serif" fill="#244a36">',
             '<text x="130" y="145" font-size="22" letter-spacing="4">NOTICE • CONNECT • EXPLAIN</text>']
    for index, line in enumerate(textwrap.wrap(title, 38)):
        parts.append(f'<text x="130" y="{220+index*55}" font-size="44" font-weight="bold">{esc(line)}</text>')
    # Two clearly separated vocabulary panels create a readable visual map.
    for index, (term, meaning) in enumerate(words):
        x = 130 + index * 535
        parts.append(f'<rect x="{x}" y="360" width="485" height="290" rx="24" fill="{"#e8f3ee" if index == 0 else "#fff5dc"}"/>')
        for n, line in enumerate(textwrap.wrap(term, 20)):
            parts.append(f'<text x="{x+28}" y="{418+n*35}" font-size="28" font-weight="bold">{esc(line)}</text>')
        for n, line in enumerate(textwrap.wrap(meaning, 28)):
            parts.append(f'<text x="{x+28}" y="{500+n*32}" font-size="23">{esc(line)}</text>')
    for index, line in enumerate(textwrap.wrap(wonder, 67)):
        parts.append(f'<text x="130" y="{735+index*36}" font-size="25">{esc(line)}</text>')
    parts.extend(['<text x="130" y="840" font-size="19" fill="#62746b">Word diagram • Explore the lesson to investigate</text>', '</g></svg>'])
    return '\n'.join(parts)


def main():
    selected = []
    changed = False
    for pack_id, records in LESSONS.items():
        path = CONTENT / 'packs' / pack_id / f'{pack_id}.src.json'
        pack = json.loads(path.read_text(encoding='utf-8'))
        before = json.dumps(pack, sort_keys=True)
        for index, item in enumerate(records):
            entry = next(entry for entry in pack['entries'] if entry['id'] == item['id'])
            slug = item['id']
            source = SOURCE_FIXES.get(slug, item['source'])
            asset_id = f'foundation-{slug}'
            rel = f'images/foundations/{asset_id}.svg'
            target = CONTENT / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(memory_card(entry['title'], item['words'], item['wonder'], pack_id), encoding='utf-8')
            asset = {'id': asset_id, 'full': rel, 'thumb': rel, 'width': 1280, 'height': 960, 'alt': f"Word diagram for {entry['title']}: " + '; '.join(term for term, _ in item['words'])}
            old_asset = next((n for n, asset in enumerate(pack['assets']) if asset['id'] == asset_id), None)
            if old_asset is None: pack['assets'].append(asset)
            else: pack['assets'][old_asset] = asset
            pack['attributions'][asset_id] = {'title': f"{entry['title']} word diagram", 'creator': 'Kids Discovery World', 'license': 'CC0 1.0', 'licenseUrl': 'https://creativecommons.org/publicdomain/zero/1.0/', 'sourceUrl': 'https://github.com/afyjaslamvp-create/kdw-content', 'attributionRequired': False, 'modifications': 'Original vector word diagram created for the foundation lesson.'}
            choice_id, tf_id, skill_id = [f'foundation-{slug}-{suffix}' for suffix in ['choose', 'think', 'connect']]
            choices = item['choices'][:]
            offset = index % len(choices)
            choices = choices[-offset:] + choices[:-offset] if offset else choices
            truth = index % 2 == 0
            claim = item['easy'].split('. ')[0].rstrip('.') + '.' if truth else item['false_claim']
            questions = [
                {'id': choice_id, 'type': 'multiple-choice', 'prompt': item['question'], 'options': choices, 'answerIndex': offset, 'difficulty': 1, 'explanation': item['easy'], 'tags': [slug, 'reviewed-foundations', 'apply']},
                {'id': tf_id, 'type': 'true-false', 'prompt': f"Thinking about {entry['title'].lower()}: {claim}", 'answer': truth, 'difficulty': 1, 'explanation': item['easy'], 'tags': [slug, 'reviewed-foundations', 'explain']},
                {'id': skill_id, 'type': 'matching', 'prompt': f"Connect the new words from {entry['title'].lower()} to their meanings.", 'pairs': [{'left': term, 'right': definition} for term, definition in item['words']], 'difficulty': 1, 'explanation': ' '.join(f'{term}: {definition}' for term, definition in item['words']), 'tags': [slug, 'reviewed-foundations', 'identify']},
            ]
            # Ten natural activity sequences give children a second interaction.
            if index == 9 or (pack_id in ['science-and-nature', 'health-and-hygiene'] and index in [2, 7, 8]):
                questions[2] = {**questions[2], 'type': 'ordering', 'items': item['activity'][:], 'prompt': f"Arrange the investigation steps for {entry['title'].lower()}.", 'explanation': ' Then '.join(item['activity'])}
                questions[2].pop('pairs', None)
            ids = {q['id'] for q in questions}
            pack['questions'] = [q for q in pack['questions'] if q['id'] not in ids] + questions
            sections = [
                {'id': f'{slug}-foundation-facts', 'title': 'Two ideas to remember', 'type': 'facts', 'grade': 'both', 'facts': [
                    {'title': 'The big idea', 'text': item['easy'].split('. ')[0].rstrip('.') + '.'},
                    {'title': 'Look closer', 'text': item['deeper'].split('. ')[0].rstrip('.') + '.'}]},
                {'id': f'{slug}-foundation-words', 'title': 'Say it and understand it', 'type': 'vocabulary', 'grade': 'both', 'vocabulary': [{'term': term, 'definition': definition} for term, definition in item['words']]},
                {'id': f'{slug}-foundation-try', 'title': 'Try with a grown-up', 'type': 'activity', 'grade': 'both', 'activity': {'title': item['wonder'], 'description': 'A short observation, model, or conversation. A grown-up chooses safe materials and helps throughout.', 'materials': ['Paper or a notebook', 'Crayons or a pencil', 'A responsible grown-up'], 'steps': item['activity']}},
                *[{'id': f'{slug}-foundation-check-{n}', 'title': title, 'type': 'quiz', 'grade': 'both', 'questionId': qid} for n, (title, qid) in enumerate([('Choose and explain', choice_id), ('Think it through', tf_id), ('Connect or sequence', skill_id)])],
                {'id': f'{slug}-foundation-wonder', 'title': 'Tell someone your discovery', 'type': 'curiosity', 'grade': 'both', 'curiosity': f"How would you explain {entry['title'].lower()} to someone who has not read this lesson?"},
            ]
            entry.update({'summary': item['easy'].split('. ')[0].rstrip('.') + '.', 'body': item['easy'], 'introduction': item['wonder'], 'grade1': {'body': item['easy'], 'keyWords': [term for term, _ in item['words']]}, 'grade2': {'body': item['deeper'], 'keyWords': [term for term, _ in item['words']]}, 'sections': sections, 'facts': [], 'vocabulary': [], 'imageIds': [asset_id], 'diagrams': [], 'sources': [source], 'learningObjectives': [f"Explain the big idea of {entry['title'].lower()}.", 'Use two topic words and apply the idea in a safe activity.'], 'keywords': list(dict.fromkeys([*entry.get('keywords', []), *[term for term, _ in item['words']]]))[:30], 'readMinutes': 3, 'difficulty': 1, 'curiosityQuestion': None})
            entry.pop('curiosityQuestion', None)
            entry.setdefault('extra', {})['review'] = {'collection': 'foundations-50', 'sourceCheckedOn': DATE, 'status': 'source-checked', 'teacherReviewed': False, 'activityType': 'adult-supported observation or model'}
            entry['extra']['practiceHints'] = {choice_id: f"Think about this idea: {item['words'][0][1]}", tf_id: 'Compare every part of the statement with the big idea. Does anything disagree?', skill_id: 'Say each word aloud. Think about its job or meaning before you connect or move it.'}
            selected.append({'packId': pack_id, 'entryId': slug, 'title': entry['title'], 'source': source, 'sourceCheckedOn': DATE})
        # Keep existing IDs and old questions for saved history, then bump once.
        if json.dumps(pack, sort_keys=True) != before:
            major, minor, patch = map(int, pack['packVersion'].split('.'))
            pack['packVersion'] = f'{major}.{minor + 1}.0'
            write(path, pack)
            changed = True
    write(CONTENT / 'foundation-collection.json', {'title': 'Fifty foundation discoveries', 'sourceCheckedOn': DATE, 'teacherReviewComplete': False, 'lessons': selected})
    if changed:
        path = CONTENT / 'library.json'
        library = json.loads(path.read_text(encoding='utf-8'))
        library['libraryVersionNumber'] += 1
        library['libraryVersion'] = f"{DATE}-foundations-{library['libraryVersionNumber']}"
        write(path, library)
    print(f'Applied {len(selected)} source-linked lessons, 50 activities and 150 reviewed questions. Existing entry IDs retained.')


if __name__ == '__main__': main()
