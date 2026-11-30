#!/usr/bin/env bash
# End-to-end check of the Python AGS tools on a throwaway copy of the project:
# every Game.agf command, a sprite import and a room, then an AGS compile and the resource audit.
# Usage (from the project root, Git Bash):  bash tools/ags/smoke-test.sh <new-folder>
set -e
ROOT="$(pwd)"
T="${1:?give a scratch folder}"
if [ -e "$T" ]; then echo "Scratch folder already exists: $T" >&2; exit 1; fi
mkdir -p "$T"
git ls-files -z . | xargs -0 -I{} cp --parents "{}" "$T/"
cp -r tools/ags tools/scale "$T/tools/"
cd "$T"
python - <<'PY'
from PIL import Image, ImageDraw
im = Image.new('RGBA', (24, 48), (0, 0, 0, 0)); ImageDraw.Draw(im).rectangle((6, 4, 18, 46), fill=(150, 90, 60, 255)); im.save('smoke-figure.png')
bg = Image.new('RGB', (320, 200), (60, 70, 80)); ImageDraw.Draw(bg).rectangle((0, 150, 319, 199), fill=(90, 80, 60)); bg.save('smoke-room.png')
PY
G="python tools/ags/gamefile.py"
$G setting GameName "Starter smoke test"
$G view add --name vTest --loops "1;1;1;1"
$G view frames --name vTest --loops "2,1;2;2;2" --delays "3,4;0;0;0"
$G view add --name vTestTalk --loops "1,2;1,2;1,2;1,2"
$G character add --script cTest --name "a test man" --view vTest --speech-view vTestTalk --room 1 --x 160 --y 180
$G character set --script cTest StartX=170
$G bind --character cTest --event AnyClick
$G inventory add --script iTest --name "a test item" --image 1
$G bind --inventory iTest --event All
printf '@S\r\nreturn\r\n@1\r\nTest: Hello.\r\nreturn\r\n@2\r\nstop\r\n' > dTest.txt
$G dialog add --script dTest --file dTest.txt --option "Say hello|show|say" --option "Leave|show|nosay"
$G gui button --gui gMain --name btnTest --left 10 --top 10 --width 20 --height 20 --text T --onclick btnTest_Click
$G gui set --gui gMain --control btnTest Left=12
printf '// test\r\nimport void Noop();\r\n' > Test.ash
printf 'void Noop() {}\r\n' > Test.asc
$G module add --name Test --header Test.ash --script Test.asc
printf '\r\nfunction cTest_AnyClick(Character *thisCharacter, CursorMode mode) { Noop(); player.Say("Test."); }\r\nfunction iTest_OtherClick(InventoryItem *thisItem, CursorMode mode) { player.Say("Item."); }\r\nfunction btnTest_Click(GUIControl *control, MouseButton button) { dTest.Start(); }\r\n' >> GlobalScript.asc
printf '{"images":[{"name":"t1","file":"smoke-figure.png"}]}' > spec.json
python tools/ags/sprites.py import --project . --spec spec.json --manifest man.json
python tools/ags/sprites.py check --project .
cat > room9.json <<'EOF'
{"number": 9, "description": "Test room", "background": "smoke-room.png",
 "roomEvents": {"Load": "room_Load"},
 "walkableAreas": [{"id": 1, "rectangles": [{"x1": 20, "y1": 150, "x2": 300, "y2": 195}], "minScale": 60, "maxScale": 100}],
 "hotspots": [{"id": 1, "name": "hRail", "description": "the rail", "anyClick": true, "rectangles": [{"x1": 40, "y1": 60, "x2": 200, "y2": 120}]}]}
EOF
python tools/ags/rooms.py create --project . --spec room9.json
$G info
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "$ROOT/tools/Build-Game.ps1" -Project . 2>&1 | head -5
"$WINDIR/SysWOW64/WindowsPowerShell/v1.0/powershell.exe" -NoProfile -ExecutionPolicy Bypass -File "$ROOT/tools/audit/Audit-AGS.ps1" -Project . 2>&1 | grep -i "error\|warn\|complete"
