# Python AGS project tools

Pure Python (standard library + Pillow); no AGS installation and no 32-bit PowerShell. AGS is still needed to compile (`tools/Build-Game.ps1`).

| Tool | What it does |
|---|---|
| `spritefile.py` | Reads AGS sprite files version 4–12 (uncompressed, RLE, "LZW" (LZSS), deflate; palette-optimised sprites) and writes version 12. Rewrites unchanged sprites byte for byte; re-encoding matches AGS's own output exactly on this project. CLI: `info`, `export`, `verify`. |
| `roomfile.py` | Reads and writes AGS 3.6.3 room files (`.crm`, room version 36315): backgrounds and frames, the four masks, hotspots, room and hotspot events, walkable-area scaling, edges. Blocks it does not edit (properties, objects, string options) are kept as bytes; an unedited room is rewritten byte for byte. CLI: `info`, `verify`, `export` (backgrounds and masks as PNG). |
| `rooms.py` | Creates or updates a room from the `Create-Room` JSON spec (plus `backgroundFrames`, `roomEvents`, `anyClick`, `edges`), registers it in Game.agf and adds handler stubs to `roomN.asc`. Uses `template-room.crm` (blank 960×600). Replaces `tools/rooms/Create-Room.ps1` + `Integrate-Room.ps1`. |
| `gamefile.py` + `agfxml.py` | Edits Game.agf: `info`, `setting`, `view add/frames`, `character add/set`, `inventory add`, `dialog add/set` (script from a file, options as `"Text|show|say"`), `gui button/set`, `module add` (placed before the global script), `bind` (character and inventory events; `--event All` binds every inventory event Tumbleweed-style). `agfxml.py` edits by splicing element spans, so untouched XML, comments and CDATA dialog scripts stay byte-identical; no lxml needed. |
| `sprites.py` | Keeps `acsprset.spr` and Game.agf's `<Sprite>` entries in step: `import`, `replace`, `depth`, `scale`, `export`, `check`. Always stores sprites at the game's colour depth; in a 16-bit game transparency is the magenta key (alpha < 128), real magenta is nudged so it stays visible. |

Close the AGS editor before changing sprites. Backups go to `.sprite-backups/`. `sprindex.dat` is deleted on write (AGS rebuilds it).

Verified on the Heart of Darkness v2 project, where these tools were built (2026-11-30): rewriting the 277-sprite file is byte-identical; re-encoding every sprite is byte-identical to AGS's file; sprites imported and replaced by `sprites.py` compile and read back through AGS's own library with transparency in the right place and colours within one level (16-bit rounding). `python tools/ags/test_spritefile.py` runs the unit tests.

Rooms verified (2026-11-30): room 1 rewritten byte for byte; room 1 rebuilt from its spec with `rooms.py update` is identical to the editor-made room in masks, backgrounds, hotspots, events and walkable data; a new room created with a scaled walkable area and a hotspot compiles, passes the resource audit, and AGS's own library reads its hotspot, walk-to point, handler, scaling 60-100 % and masks exactly. `python tools/ags/test_rooms.py` runs the unit tests.

Game.agf verified (2026-11-30) by `bash tools/ags/smoke-test.sh <scratch folder>`: on a throwaway copy it adds a view, character, inventory item, dialog, GUI button, script module, sprite and room with these tools, then compiles and runs the resource audit (0 errors). Inventory event order (Look, Interact, UseInv, Talk, OtherClick) was confirmed by the AGS compiler.

Rooms not yet supported: room objects (kept when updating, not created), region masks from the spec (existing region masks are preserved on update), legacy room messages, room versions other than 36315.

Not implemented: writing AGS's LZW (LZSS) compression (deflate is written instead; the engine reads both), 8-bit palette games.

Replaces the PowerShell tools `Scale-Sprites`, `Key-Sprites`, `Depth-Sprites` and `Export-Sprites` (removed). The maker's `tools/resources/sprites/Stage-Sprites.ps1` still works but imports alpha channels, which 16-bit games do not support: use `sprites.py import` here.

The smoke test requires a new, nonexistent scratch folder and will refuse an existing path. Room updates replace the specified room backgrounds, hotspots, walkable areas and events; existing region and walk-behind masks are preserved unless a replacement walk-behind is supplied. Resizing a room with a nonempty preserved mask is refused.
