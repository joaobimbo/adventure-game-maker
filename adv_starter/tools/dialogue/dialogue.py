#!/usr/bin/env python3
"""Validate a small branching conversation and emit AGS integration material."""
import argparse
import json
import re
import sys
from pathlib import Path
from xml.sax.saxutils import escape

IDENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


def valid_text(value):
    return (isinstance(value, str) and bool(value.strip()) and
            all(ord(c) >= 32 and ord(c) not in (0xFFFE, 0xFFFF) for c in value))


def validate(data):
    errors = []
    if not isinstance(data, dict):
        return ["root must be an object"]
    for key in ("name", "function"):
        if not isinstance(data.get(key), str) or not IDENT.fullmatch(data[key]):
            errors.append(f"{key} must be an AGS identifier")
    options = data.get("options")
    if not isinstance(options, list) or not 1 <= len(options) <= 30:
        return errors + ["options must contain 1 to 30 choices"]
    if not any(isinstance(x, dict) and x.get("next") == "end" for x in options):
        errors.append("at least one choice must end the conversation")
    for i, option in enumerate(options, 1):
        if not isinstance(option, dict):
            errors.append(f"option {i} must be an object")
            continue
        if not valid_text(option.get("text")):
            errors.append(f"option {i}: text must be a nonempty single line")
        if option.get("next") not in ("retry", "end"):
            errors.append(f"option {i}: next must be retry or end")
        lines = option.get("lines")
        if not isinstance(lines, list):
            errors.append(f"option {i}: lines must be an array")
            continue
        for j, line in enumerate(lines, 1):
            if not isinstance(line, dict) or not isinstance(line.get("speaker"), str) or not IDENT.fullmatch(line["speaker"]):
                errors.append(f"option {i} line {j}: speaker must be an AGS character identifier")
            if not isinstance(line, dict) or not valid_text(line.get("text")):
                errors.append(f"option {i} line {j}: text must be a nonempty single line")
    return errors


def ags_string(value):
    return value.replace('\\', '\\\\').replace('"', '\\"')


def render(data):
    # The native topic displays options only. Its script is deliberately inert;
    # DisplayOptions returns the selection to the generated controller.
    options = data["options"]
    xml = ['<Dialog>', '  <ID>REPLACE_WITH_UNUSED_ID</ID>', f'  <Name>{escape(data["name"])}</Name>', '  <ShowTextParser>False</ShowTextParser>', '  <Script><![CDATA[// DisplayOptions is controlled by generated script.\n@S\nreturn']
    for i in range(1, len(options) + 1):
        xml.append(f'@{i}\nreturn')
    xml.extend([']]></Script>', '  <DialogOptions>'])
    for i, opt in enumerate(options, 1):
        xml.extend(['    <DialogOption>', f'      <ID>{i}</ID>', '      <Say>False</Say>', '      <Show>True</Show>', f'      <Text xml:space="preserve">{escape(opt["text"])}</Text>', '    </DialogOption>'])
    xml.extend(['  </DialogOptions>', '</Dialog>'])
    script = [f'function {data["function"]}() {{', '  bool active = true;', '  while (active) {', f'    int choice = {data["name"]}.DisplayOptions(eSayNever);']
    for i, opt in enumerate(options, 1):
        script.append(f'    {"if" if i == 1 else "else if"} (choice == {i}) {{')
        for line in opt["lines"]:
            script.append(f'      {line["speaker"]}.Say("{ags_string(line["text"])}");')
        if opt["next"] == "end":
            script.append('      active = false;')
        script.append('    }')
    script.extend(['    else { active = false; }', '  }', '}'])
    return '\n'.join(xml) + '\n', '\n'.join(script) + '\n'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('spec', type=Path)
    parser.add_argument('--out', required=True, type=Path, help='new output directory; never overwrites existing output')
    args = parser.parse_args()
    try:
        data = json.loads(args.spec.read_text(encoding='utf-8-sig'))
        errors = validate(data)
        if errors:
            raise ValueError('\n'.join(errors))
        xml, script = render(data)
        args.out.mkdir(parents=True, exist_ok=False)
        (args.out / 'dialog.xml').write_text(xml, encoding='utf-8')
        (args.out / 'controller.asc').write_text(script, encoding='utf-8')
        print(f'Generated {len(data["options"])} options in {args.out}. Manual AGS integration and testing required.')
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f'Error: {exc}', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
