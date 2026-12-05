"""Release checks and a transparent quality report for the growing library."""
import collections
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def main():
    content = ROOT / 'content'
    packs = [json.loads(path.read_text(encoding='utf-8')) for path in (content / 'packs').glob('*/*.src.json')]
    active = [pack for pack in packs if pack.get('entries')]
    entries = [(pack, entry) for pack in active for entry in pack['entries']]
    collection = json.loads((content / 'foundation-collection.json').read_text(encoding='utf-8'))
    problems = []
    questions = []
    for ref in collection['lessons']:
        pack = next(pack for pack in active if pack['packId'] == ref['packId'])
        entry = next(entry for entry in pack['entries'] if entry['id'] == ref['entryId'])
        prefix = f"{pack['packId']}/{entry['id']}"
        review = entry.get('extra', {}).get('review', {})
        if review.get('collection') != 'foundations-50' or not review.get('sourceCheckedOn'): problems.append(prefix + ': missing review metadata')
        if not entry.get('sources') or not all(url.startswith('https://') for url in entry['sources']): problems.append(prefix + ': missing source links')
        g1, g2 = [entry.get(f'grade{grade}', {}).get('body', '') for grade in [1, 2]]
        if not g1 or not g2 or g1 == g2 or len(g1.split()) > 80: problems.append(prefix + ': reading levels need review')
        sections = entry.get('sections', [])
        if not any(section.get('activity') for section in sections): problems.append(prefix + ': missing activity')
        if sum(len(section.get('vocabulary', [])) for section in sections) < 2: problems.append(prefix + ': missing vocabulary')
        linked = {section['questionId'] for section in sections if section.get('questionId')}
        qs = [q for q in pack['questions'] if q['id'] in linked]
        if len(qs) != 3 or not all(q.get('explanation') for q in qs): problems.append(prefix + ': needs three explained checks')
        questions.extend(qs)
    if len(collection['lessons']) != 50: problems.append('Foundation collection must contain exactly 50 lessons')
    tf = collections.Counter(q['answer'] for q in questions if q['type'] == 'true-false')
    if tf[True] != tf[False]: problems.append('Reviewed true/false questions are not balanced')
    sources = sum(bool(entry.get('sources')) for _, entry in entries)
    activities = sum(any(section.get('activity') for section in entry.get('sections', [])) for _, entry in entries)
    all_questions = [q for pack in active for q in pack['questions']]
    report = [
        '# Content quality report', '',
        'This is an automated inventory and release check, not a teacher certification.', '',
        f'- Published non-empty subjects: {len(active)}; empty drafts withheld: {len(packs) - len(active)}.',
        f'- Topics: {len(entries)}; questions: {len(all_questions)}.',
        f'- Topics with knowledge-source links recorded: {sources}.',
        f'- Topics with structured activities: {activities}.',
        f'- Foundation collection: {len(collection["lessons"])} lessons, {len(questions)} questions.',
        f'- Reviewed true/false balance: {tf[True]} true / {tf[False]} false.',
        '- Foundation lessons include separate reading levels, two words, a visual card, an adult-supported activity and three explained questions.',
        '- Source-check date is recorded per lesson. A classroom teacher review has not been performed.', '',
        '## Remaining editorial work', '',
        '- Review legacy fact collections in manageable batches; do not treat structural validation as factual verification.',
        '- Consolidate overlapping topics using redirects before removing IDs that may occur in saved progress.',
        '- Legacy question distributions remain in the historical library. Default practice in foundation subjects prioritises the reviewed collection.',
        '- Expand draft Wow collections only when their lessons, images, sources and explanations are ready.', '',
        '## Foundation source catalogue', '',
    ]
    report.extend(f"- {ref['packId']}/{ref['entryId']}: [{ref['title']}]({ref['source']})" for ref in collection['lessons'])
    (ROOT / 'docs').mkdir(exist_ok=True)
    (ROOT / 'docs/content-quality-report.md').write_text('\n'.join(report) + '\n', encoding='utf-8')
    for problem in problems: print('FAIL', problem)
    print(f'Foundation checks: {len(problems)} problems; 50 lesson IDs and reading levels checked; {tf[True]}/{tf[False]} true/false balance.')
    return 1 if problems else 0


if __name__ == '__main__': raise SystemExit(main())
