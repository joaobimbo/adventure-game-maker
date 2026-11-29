#!/usr/bin/env python3
"""Retrieve a few relevant entries from the curated AGS knowledge base."""
import argparse
import json
import re
from pathlib import Path

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('query', help='resource or task, e.g. "character event"')
parser.add_argument('--limit', type=int, default=2)
args = parser.parse_args()
data = json.loads((Path(__file__).parent / 'knowledge.json').read_text(encoding='utf-8'))
terms = set(re.findall(r'[a-z0-9]+', args.query.lower()))
ranked = []
for topic in data['topics']:
    keys = set(re.findall(r'[a-z0-9]+', ' '.join([topic['id'], *topic['aliases']]).lower()))
    score = len(terms & keys)
    if score:
        ranked.append((score, topic))
ranked.sort(key=lambda x: (-x[0], x[1]['id']))
for _, topic in ranked[:max(1, min(args.limit, 5))]:
    print(f"[{topic['id']}]")
    for section in ('facts', 'locate', 'verify', 'limitations'):
        for line in topic.get(section, []):
            print(f'{section}: {line}')
if not ranked:
    print('No matching topic. Try a resource name such as character, hotspot, object, dialog, room or translation.')
