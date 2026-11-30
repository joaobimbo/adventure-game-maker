# Reader continuity: helping the player follow the story between scenes

A book carries its reader from place to place with a sentence: "One thing more remained to do",
"It was upward of thirty days before I saw the mouth of the big river." A game that only swaps
rooms loses those sentences, and the first playtest says the same thing every time: *it is too
fast; I don't understand how I got here; people appear out of nowhere.* Plan for continuity
the way the book does, scene by scene, from the storyboard on.

These are defaults for every adaptation. Each title decides where and how much (record it in
`design/game.md`); the book's own words come first.

## 1. Mark every change of place or time

For each transition in the storyboard, note what the reader is told in the book between the two
scenes (travel, time passing, a mood) and choose one of:

- **Interlude** — the scene darkens to black, the bridging line from the book is read on the
  black, a short pause, then the next room fades in. The default for any change of place.
  Without a bridging line, a plain slow fade is still better than a cut.
- **Journey** — when the book makes the travel itself matter (a voyage, a march, a descent),
  show it: a map or a sequence of stops, one passage of the book at each, advanced by the
  player's click. Nothing to solve; it is pacing.
- **Cut** — only inside one place and one moment (a close-up and back).

Ask: could a player who has not read the book say where they are now, how they got there and
how much time has passed? If not, the transition needs an interlude or a journey.

## 2. Give the story's big steps a vignette

Chapters, parts, a revelation, a moment the book dwells on: give these a **vignette** — a
full-screen painted image (or a darkened, desaturated, vignetted treatment of one), faded in
slowly and held while the passage is read, then faded out. Vignettes carry what a room cannot:
a procession passing, a memory, a horror the player should not walk around in. Treat them as
part of the art plan, one per big step, not as an afterthought.

## 3. Let each scene settle

- Pause a moment after a room fades in before the first narration.
- Let the narration be read: hold it until the player clicks, with a sensible minimum time.
- Walk the hero in, or start them where the previous scene left them; never pop them into place.

## 4. Nobody pops in or out

A character who arrives in the current room walks in or fades in; one who leaves walks off or
fades out. Figures that only pass (a crowd, a procession) slide and fade. A playtester notices
every exception. This needs art: plan walk cycles for every character who moves on screen in
the book (see §6), and use fades until they arrive.

## 5. Keep the player oriented inside a scene

- Hotspot names say what the player sees, in plain words (not a quotation that only makes sense
  later).
- A short aim line (what the hero is about now) is always available, in the book's words.
- When the book gives the scene's point in one sentence, that sentence is the scene's first
  narration.

## 6. Art that supports continuity

Write these into every art handoff:

- **A scale rule per room:** the height of a standing figure in game pixels at the front of the
  floor, and furniture in proportion (a chair seat at knee height). Oversized furniture breaks
  the scene before anything else.
- **Props a character uses come twice:** inside the figure (seated on the chair) and alone (the
  empty chair), or the prop vanishes when the character gets up.
- **Every frame of one action in one sitting:** sit, rise, walk, stop — painted together from
  the same figure, so the light does not jump between frames.
- **Walk cycles** as sheets of four frames walking to the right, same height and foot line,
  clear space between figures (the game mirrors them for walking left).
- **Talking frames** as the identical image with the mouth slightly open (expect to rebuild them
  with `tools/art/talk-frame.py`).

## 7. Check before the playtest

- `tools/art/check-delivery.py` — every requested file delivered, real transparency.
- `tools/art/room-preview.py` — figures at the room's scale, hotspots, walkable floor, walk-to
  points; look for oversized furniture, figures on figures, perspective that fights the painting.
- Read the transitions in order, as a player would, from the first room to the last: is every
  change of place announced?

## 8. Spoken lines: no speech tags

On screen the speaker is visible and the line appears by them, so the book's attributions ("he
said", "grunted the uncle", "she said, brightly") only get in the way. Drop them. Where a tag also
carries something the player cannot see (an action, a look, a tone), keep that part as narration
("he said, looking away" → "He looked away.") and mark it adapted. `tools/storyboard/check-game-text.py`
reports tags left in narration.

## 9. Scenes in danger

An attack, a storm, a fire or a collapse must feel urgent, not read like a list of text boxes:
the screen trembles and jolts, things fly, smoke drifts, light flashes, and everything stops dead
when the danger ends (the silence after is part of the effect). The `SceneFX` module does this in
code, under the narration, with an intensity that follows the passage. Who the danger comes from
must be visible or clearly shown (projectiles from one side, a vignette of the attackers), and the
people in it need animations of their own (a frightened helmsman, a man firing) in the art plan.

## 10. What the starter provides

| Need | Use |
|---|---|
| Narration band, aim line, hotspot marks (Tab/H or a GUI button) | `Storytelling`: `Narrate`, `SetAim`, `ShowHotspots` |
| Interlude between places, pause on arrival | `Storytelling`: `Interlude(text)` before `ChangeRoom`; the arrival pause is automatic |
| Vignettes, close-ups, figures passing | `Storytelling`: `FadeInCloseup`/`FadeOutCloseup`, `FadeInRoomImage`/`MoveRoomImage` |
| Lighting steps, a scene that changes in place | `Storytelling`: `SetDarkness`, `BeginCrossfade`/`FinishCrossfade` |
| The player as an unseen narrator (a frame story, a close-up room) | `Storytelling`: `SetNarratorMode`, `Refuse` |
| A journey told in stops | `JourneyMap` (`Journey_Clear` when it ends) |
| Seeing gradually in the dark | `RevealStages` |
| A scene in danger | `SceneFX` |
| Testing a late scene without replaying | `PlaytestJump` (debug builds only) |
| Placeholder rooms, figures and icons from the room spec | `tools/art/placeholder.py` |
| Every shipped line checked against the book; speech tags | `tools/storyboard/check-game-text.py` |
