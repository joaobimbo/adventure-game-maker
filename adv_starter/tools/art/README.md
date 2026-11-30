# Art tools: from a generated delivery to game-ready frames

Python 3 with Pillow. They work on the artist's masters (`*-master.png`) and write game-size
frames finished for the game's colour depth (RGB565 dithering and hard alpha for 16-bit games,
via `tools/scale/fit-art.py`). Import the results with `tools/ags/sprites.py`.

| Tool | Use it when |
|---|---|
| `check-delivery.py` | A delivery arrives: which requested `*-master.png` files are there or missing, their sizes, and whether figure backgrounds are really transparent. Exit code 1 on problems. It cannot judge content: compare every image with the source passage by eye. |
| `fit-set.py` | Frames that belong together (stand/talk, knit a/b, any animation): one crop and one scale for the whole set, so the figure cannot shake between frames. Fitting them one by one is the usual cause of a character trembling while talking. |
| `talk-frame.py` | A "mouth slightly open" image came back regenerated or with a noisy background: keeps the standing figure and its alpha, takes only the head from the talk image. |
| `walk-sheet.py` | A walk sheet (four frames walking right): frames scaled to the standing sprite's height, on its foot line, mirrored for walking left; prints how to build the view with the standing sprite as frame 0. `--alpha-cut` cleans a sheet without real transparency. |
| `steady-frames.py` | Two frames that alternate (knitting, a beckoning finger, a blink) flicker because the generator repainted the whole figure: rebuilds each frame from the reference, keeping only the region that really moves. Fixed the knitting and beckoning flicker in a real production. |
| `colour-match.py` | Frames from different painting sessions flicker when they alternate: matches colour and light to a reference frame. |
| `placeholder.py` | Before the art exists: labelled placeholder rooms drawn from the room spec (every hotspot as a named box, the walkable floor), figures and icons, so a scene can be built and played first. |
| `room-preview.py` | Before playing a room: the painting with a grid, walkable areas, hotspots and walk-to points from the room spec, and figures at the room's scaling. Catches oversized furniture, figures on figures and perspective that fights the painting. |

`python tools/art/test_art.py` runs the unit tests (synthetic images, no project files).

See `docs/READER-CONTINUITY.md` for what to ask the artist for (scale rule, props alone, every
frame of an action in one sitting, walk sheets, talk frames).

Verified on a real production (Heart of Darkness v2, 2026-11-30): `check-delivery.py` flagged
every noisy talk frame the generator returned; `walk-sheet.py` built six characters' walks and a
jig from four-frame sheets; `talk-frame.py` produced clean talk frames for nine characters.
