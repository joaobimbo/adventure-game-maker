#!/usr/bin/env python3
"""Generate a compact artist handoff from an approved asset specification."""
import argparse
import json
import sys
from pathlib import Path

KINDS = {'room', 'character', 'object', 'inventory'}


def brief(spec):
    if not isinstance(spec, dict) or spec.get('kind') not in KINDS:
        raise ValueError('kind must be room, character, object or inventory')
    for field in ('name', 'description', 'style'):
        if not isinstance(spec.get(field), str) or not spec[field].strip():
            raise ValueError(f'{field} must be a nonempty string')
    for field in ('width', 'height'):
        if type(spec.get(field)) is not int or not 1 <= spec[field] <= 8192:
            raise ValueError(f'{field} must be an integer from 1 to 8192')
    kind = spec['kind']
    lines = [f"Asset: {spec['name']} ({kind})", f"Subject: {spec['description']}",
             f"Visual direction: {spec['style']}", f"Output: {spec['width']} x {spec['height']} pixels."]
    if kind == 'room':
        lines.append('Create a clean room background. Keep interactive, movable or state-changing props separate; leave walkable space and entry/exit areas as specified.')
    else:
        lines.append('Create an isolated asset with a transparent background; preserve clear silhouettes and space around the edges.')
    lines.append('Do not bake readable lettering into the artwork. Follow the approved scene and reference material; do not invent material story details.')
    for key, label in [('reference', 'Reference'), ('layout', 'Layout / interaction requirements'), ('source', 'Source / notes'), ('delivery', 'Delivery path')]:
        if spec.get(key):
            if not isinstance(spec[key], str):
                raise ValueError(f'{key} must be a string')
            lines.append(f'{label}: {spec[key]}')
    lines.append('Deliver original master, integration PNG, exact generation prompt, dimensions, provenance and any limitations. Validate art before AGS import.')
    return '\n'.join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('spec', type=Path)
    args = parser.parse_args()
    try:
        data = json.loads(args.spec.read_text(encoding='utf-8-sig'))
        print(brief(data))
        return 0
    except (OSError, ValueError) as error:
        print(f'Error: {error}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
