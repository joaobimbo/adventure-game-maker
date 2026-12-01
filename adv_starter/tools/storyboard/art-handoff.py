#!/usr/bin/env python3
"""Compose ready-to-paste image prompts for an external artist or agent.

Every artwork prompt in a storyboard needs the same style bible, canvas
rules, layer separation, text-free reminder and delivery path. Writing those
by hand for each room is repetitive and drifts. This tool reads:

  storyboard.art_direction : {"style", "palette", "lighting", "camera",
                              "figures", "avoid", "reference_note"} (text)
  node.prompt              : the scene-specific description
  node.art                 : {"kind", "width", "height", "delivery",
                              "layers": [...], "frames": "...", "notes": "..."}

and writes one Markdown handoff with a complete prompt per asset, the
acceptance checks, and the storyboard status of each node. It does not
generate images, approve prompts or claim that any asset exists.

  python tools/storyboard/art-handoff.py --input design/storyboard.json --output design/art-handoff.md [--force]
"""
import argparse
import json
import sys
from pathlib import Path

KIND_RULES = {
    'background': 'A clean room background with no characters in it. Leave the walkable floor readable and unobstructed. Paint movable or state-changing props as separate layers, not into the background.',
    'layer': 'A single foreground or state layer on a fully transparent background, painted to sit exactly over the matching background at the same canvas size and perspective.',
    'character': 'A full-length character on a fully transparent background, neutral pose, whole figure visible with margin, consistent proportions for animation. No cast shadow on the canvas. Deliver two images of the identical pose: mouth closed, and mouth slightly open (speech frame). State which way the figure faces relative to the room it stands in (a helmsman at a wheel faces the way the boat goes, which may be away from the viewer), every visible detail the book gives (scars, ornaments, clothing), and each prop the character uses: painted in the figure and also alone, so it can stay behind when the character moves.',
    'sheet': 'A sprite sheet on a fully transparent background laid out as an exact grid; every cell the same size, the figure centred on the same baseline in every cell.',
    'object': 'An isolated prop on a fully transparent background, lit to match its room, with a clean silhouette and margin.',
    'inventory': 'A small inventory icon on a fully transparent background, readable at small size, strong silhouette, lit from the upper left.',
    'closeup': 'A full-screen close-up illustration used for a detail view or cutscene; leave the lower fifth calm enough for overlaid captions.',
}
ORDER = ['style', 'palette', 'lighting', 'camera', 'figures', 'avoid']


def walk(nodes, path=()):
    for node in nodes:
        yield node, path
        yield from walk(node.get('children', []), path + (node,))


def sizing(native, width, height):
    """Plan a request for generators with fixed output sizes (e.g. "1536x1024, 1024x1536, 1024x1024").

    Picks the native size whose aspect is closest to the target. Wider targets
    than any native size are produced as side-by-side tiles that continue the
    same scene, then stitched, cropped to the target aspect and scaled.
    """
    sizes = [tuple(int(v) for v in s.strip().lower().split('x')) for s in (native or '').split(',') if s.strip()]
    if not sizes:
        return None
    target = width / height
    w, h = min(sizes, key=lambda s: abs(s[0] / s[1] - target))
    # A single image can reach a wider aspect by cropping its height; add tiles
    # only when that crop would leave fewer pixels than the final height.
    tiles = 1
    while min(tiles * w, h * target) / target < height and tiles < 4:
        tiles += 1
    full_w = tiles * w
    crop_w = round(min(full_w, h * target))
    crop_h = round(crop_w / target)
    band = 'central' if tiles == 1 else 'stitched'
    if tiles == 1:
        prompt = (f"Image size: {w} x {h}. Compose so that everything important lies inside the {band} {crop_w} x {crop_h} area; "
                  f"the edges outside it will be cropped.")
    else:
        prompt = (f"Panorama made of {tiles} images of {w} x {h}, left to right: tile 1 is the left part of the scene; each next tile continues "
                  f"seamlessly to the right with the same horizon, camera and light. Keep important content inside the vertical band of {crop_h} px "
                  f"centred in each tile.")
    director = (f"Request {tiles} x {w}x{h}; " + ('stitch left to right; ' if tiles > 1 else '') +
                f"crop centred to {crop_w}x{crop_h}; scale to {width}x{height}.")
    return {'prompt': prompt, 'director': director}


def compose(direction, node, path):
    art = node.get('art', {})
    kind = art.get('kind', 'background' if node['type'] == 'background' else 'object')
    if kind not in KIND_RULES:
        raise ValueError(f"{node['id']}: unknown art kind {kind!r}")
    for key in ('width', 'height'):
        if type(art.get(key)) is not int or not 16 <= art[key] <= 8192:
            raise ValueError(f"{node['id']}: art.{key} must be an integer pixel size")
    room = next((p for p in reversed(path) if p['type'] in ('room', 'scene')), None)
    parts = [node['prompt'].strip()]
    if room and room is not node:
        parts.append(f"Setting: {room['title']}. {room.get('description', '').strip()}")
    for key in ORDER:
        if direction.get(key):
            parts.append(f"{key.capitalize()}: {direction[key].strip()}")
    refs = [r.strip() for r in direction.get('reference_images', '').split(',') if r.strip()] + list(art.get('references', []))
    if refs:
        parts.append('Match the painting style, palette, light and level of detail of the attached reference images exactly; this must look like the same game.')
    parts.append(KIND_RULES[kind])
    alpha = kind not in ('background', 'closeup')
    request = sizing(direction.get('native_sizes'), art['width'], art['height'])
    if request:
        parts.append(request['prompt'] + (' Transparent background (PNG with alpha).' if alpha else ''))
        art = dict(art, _request=request['director'])
    else:
        parts.append(f"Canvas: exactly {art['width']} x {art['height']} pixels" + (', PNG with alpha.' if alpha else ', PNG, no transparency.'))
    if art.get('layers'):
        parts.append('Paint these separately (one image each, same canvas and camera): ' + '; '.join(art['layers']) + '.')
    if art.get('frames'):
        parts.append('Frames: ' + art['frames'])
    parts.append('No readable lettering, signage, numbers, captions, borders or watermarks anywhere in the image.')
    return '\n\n'.join(parts), kind, art


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--input', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('--force', action='store_true')
    parser.add_argument('--root', action='append', default=[], help='limit to these node ids and their subtrees (repeatable)')
    parser.add_argument('--include-delivered', action='store_true', help='also write prompts for nodes that already link delivered assets')
    args = parser.parse_args()
    try:
        data = json.loads(args.input.read_text(encoding='utf-8-sig'))
        direction = data.get('art_direction', {})
        out = [f"# Artwork handoff — {data['title']}", '',
               'Generated from `design/storyboard.json` by `tools/storyboard/art-handoff.py`. '
               'Prompts follow the storyboard; an asset is not approved or finished until it is returned, checked and linked in the storyboard.', '']
        if direction.get('reference_note'):
            out += ['## Working with the image tool', '', direction['reference_note'].strip(), '']
        out += ['## Style bible (included in every prompt)', '']
        out += [f"- **{k.capitalize()}**: {direction[k]}" for k in ORDER if direction.get(k)] + ['']
        style_refs = [r.strip() for r in direction.get('reference_images', '').split(',') if r.strip()]
        if style_refs:
            out += ['**Style reference images** — attach these to the ChatGPT conversation (once) and keep them attached:', ''] + [f'- `{r}`' for r in style_refs] + ['']
        delivered = []
        count, rows = 0, []
        sections = []
        roots = data.get('nodes', [])
        if args.root:
            found = {n['id']: (n, p) for n, p in walk(roots)}
            missing = [r for r in args.root if r not in found]
            if missing:
                raise ValueError('unknown --root: ' + ', '.join(missing))
            pairs = [pair for r in args.root for pair in walk([found[r][0]], found[r][1])]
            out.insert(2, 'Scope: ' + ', '.join(found[r][0]['title'] for r in args.root) + '.')
            out.insert(3, '')
        else:
            pairs = list(walk(roots))
        for node, path in pairs:
            if not node.get('prompt', '').strip() or 'art' not in node:
                continue
            # a placeholder in use is not the delivered art: the prompt is still needed
            available = [a for a in node.get('assets', []) if a.get('status', 'available') == 'available' and a.get('path') and a.get('kind') != 'placeholder' and Path(a['path']).suffix.lower() in ('.png', '.jpg', '.jpeg', '.gif', '.webp')]
            if available and not args.include_delivered:
                delivered.append(f"| `{node['id']}` | {node['title']} | " + ', '.join(f"`{a['path']}`" for a in available[:3]) + (' …' if len(available) > 3 else '') + ' |')
                continue
            prompt, kind, art = compose(direction, node, path)
            count += 1
            delivery = art.get('delivery', f"assets/staging/{node['id']}/")
            where = ' / '.join(p['title'] for p in path)
            rows.append(f"| {count} | `{node['id']}` | {node['title']} | {kind} | {art['width']}×{art['height']} | `{delivery}` | {node['status']} |")
            sections += [f"## {count}. {node['title']}", '', f"*{where}* · storyboard `{node['id']}` · status **{node['status']}**", '',
                         f"- Deliver to: `{delivery}` (keep the untouched master as `*-master.png`)",
                         f"- Kind / final canvas: {kind}, {art['width']}×{art['height']} px"]
            if art.get('_request'):
                sections.append(f"- Sizing (director): {art['_request']}")
            game_path = delivery.replace('assets/', 'assets/game/', 1).rstrip('/') + '/' + node['id'] + '.png'
            sections.append(f"- Fit (director): `python tools/scale/fit-art.py one --input <download(s), left to right> --width {art['width']} --height {art['height']} --output {game_path}`")
            if art.get('notes'):
                sections.append(f"- Integration notes: {art['notes']}")
            if art.get('references'):
                sections.append('- Also attach: ' + ', '.join(f'`{r}`' for r in art['references']))
            sections += ['', '```text', prompt, '```', '']
        out += ['## To make', '', '| # | Node | Asset | Kind | Canvas | Delivery | Status |', '|---|---|---|---|---|---|---|'] + rows + ['']
        if delivered:
            out += ['## Already delivered (no prompt needed)', '', '| Node | Asset | Files |', '|---|---|---|'] + delivered + ['']
        out += ['## Acceptance checks for every returned image', '',
                '- Exact canvas size; resize or crop only with the director, never stretch.',
                '- No lettering, numbers or watermarks; transparent background where required.',
                '- Perspective, horizon and light direction match the room background it belongs to.',
                '- Scale rule: a standing figure is the stated height at the front of the floor; furniture and props in proportion (a chair seat at knee height).',
                '- Figures face the way the scene needs (see each request), and show every visible detail the book gives.',
                '- Every frame of one action comes from one sitting, same figure, same light; walk sheets: four frames walking right, same foot line, clear space between figures.',
                '- Check the delivery with `tools/art/check-delivery.py` (missing files, noisy transparency) and the content against the book by eye.',
                '- Walkable floor and every hotspot from the storyboard remain visible and tappable.',
                '- Record the prompt actually used, tool/model, date and any edits next to the file (`*.provenance.json`).', '']
        out += sections
        mode = 'w' if args.force else 'x'
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open(mode, encoding='utf-8', newline='\n') as stream:
            stream.write('\n'.join(out))
        print(f'Wrote {args.output}: {count} asset prompts, {len(delivered)} already delivered. No images were generated.')
        return 0
    except (OSError, ValueError, KeyError, json.JSONDecodeError) as exc:
        print(f'Error: {exc}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
