# Storyboard-first game making

The review page's project settings let the user edit writing and target
languages, artwork preference and project-wide questions. These choices are
included in exported JSON and must be reconciled by the agent; they do not
automatically approve the storyboard or run a production plan.

Keep source attribution and adaptation details in a node's `notes` field.
The review page saves user feedback separately in `review_notes`; unresolved
review notes block production planning until incorporated or resolved.

The game director reads the complete supplied book and authors `design/storyboard.json`. The script does not infer a story or create a book-specific storyboard by itself. `example.json` is a fictional format demonstration, not content for production. Create a draft with proposed statuses, source references and open questions; keep settled decisions in `design/game.md` and the full source guide in `design/source-guide.md`. For text source navigation, `source-reader.py` lists heuristic headings and retrieves cited line ranges. For PDF sources use the PDF reading workflow and cite pages.

```powershell
python tools/storyboard/storyboard.py validate --input design/storyboard.json
python tools/storyboard/storyboard.py render --input design/storyboard.json --output design/storyboard.html
```

Open the local HTML file to browse and edit the tree. Editing an approved entry makes it proposed again. Mark status explicitly; exporting does not approve anything by itself. Use **Save review** to download the JSON, then give that file to the director, who validates it, reconciles feedback and replaces the project storyboard intentionally. Browser edits do not automatically write to the project. Regenerate with `--force` only after preserving or incorporating unsaved reviews.

Nodes can contain rooms, backgrounds, characters, hotspots, objects, inventory, dialogue, puzzles, minigames and transitions. Each may include source, description, art prompt, actions, questions and dependencies. Puzzle nodes have fields for goal, clues, solution, feedback, recovery and consequences. `assets` is a list of `{ "label": "...", "path": "assets/...", "kind": "..." }` with project-relative paths. The generated page is expected in `design/`; links resolve one directory above it, so keep it there. Record generated background, sprite, animation and other deliverable paths after they exist; the page does not generate assets or test the links. Paths outside the project or URLs are rejected.

After the user explicitly approves the relevant content, scope and languages, and unresolved questions and dependencies are addressed:

```powershell
python tools/storyboard/storyboard.py plan --input design/storyboard.json --art-mode handoff --output design/masterplan.json
python tools/storyboard/storyboard.py plan --input design/storyboard.json --room room-id --art-mode generate --output design/room-plan.json
```

Ask the user which asset mode to use unless already decided: `generate` means create art using available authorized tools; `handoff` means prepare prompts for an external artist or agent. Each artwork task carries the storyboard prompt and context as an `artist_brief`. The director must complete any missing dimensions, format, visual references, animation layout and delivery requirements before presenting it for use. In handoff mode artwork-dependent integrations wait for returned assets, while independent approved work may proceed.

The plan has a master plan, component tasks, subtasks, roles, dependencies and owned outputs. It does not dispatch agents, create art, alter AGS, or publish. The director checks that approvals reflect the user's actual decisions, delegates independent tasks in parallel when available, sequences shared AGS writes, integrates, builds and playtests. `--room` includes declared dependencies; the entire selected subtree and its dependencies must be approved and its review notes resolved. Structural validation cannot check source fidelity, ownership conflicts beyond its fixed template, artistic quality or gameplay. Update the storyboard with actual asset links and changed decisions during production.


## Source and art handoffs

For UTF-8 books, add `source_anchors` (a list of quoted phrases or `start|end` ranges) to nodes, and `origin` (`original`, `adapted`, or `new`) and an optional `anchor` to actions. Run `python tools/storyboard/source-cite.py --source source/book.txt apply --input design/storyboard.json` after incorporating review edits; use `--check` to avoid writing, or `cite "phrase"` to look up a passage. Repeated matches are warnings; review citations and fidelity manually.

Define `art_direction` on the project and an `art` object on each asset node with `kind`, integer `width` and `height`, and optionally `layers`, `delivery`, `frames` and `notes`. Run `python tools/storyboard/art-handoff.py --input design/storyboard.json --output design/art-handoff.md` to prepare prompts, or add `--root ID` to limit scope. `native_sizes` in art direction accepts comma-separated sizes such as `1536x1024, 1024x1536`. Review the crop and prompts before use.

Sound works the same way. Define `sound_direction` on the project (text fields `idea`, `instruments`,
`avoid`, `silence`, `motifs`, `format`; editable on the review page) and a `sound` object on any node that
has a cue: `kind` (`music`, `sting`, `ambience` or `effect`), `file` (a name without extension such as
`sfx-steam-whistle`), `plays` (where and when), `length`, `loop` (true/false), `prompt` and `notes`. The
node's `source` is the passage the cue comes from: every sound should cite the book, as the text and the
art do. Run `python tools/storyboard/audio-handoff.py --input design/storyboard.json --output
design/audio-handoff.md` to prepare the request for music and sound generators; it lists cues without a
source passage or prompt as warnings. Deliveries go to `design/generated-audio/` (keep it out of Git); the
game uses small Ogg Vorbis files (about 7 MB for two parts of a long book).

Run `python tools/check-text.py` to flag likely UTF-8 mojibake in design files and translations. Results are heuristics and require human review.

## Living production overview

Keep the JSON and rendered HTML current throughout production, not only during review. Each node may have `production_status` (`not_started`, `in_progress`, `blocked`, or `complete`) and `production_notes` describing actual work, blockers and checks. These fields are separate from design approval (`status`). Updating production progress or file references does not approve or revoke a design.

Use `assets` for art, scripts, specifications, reports and other project files. A placeholder such as `{ "label": "Room background", "kind": "background", "status": "planned", "path": "" }` can have an optional anticipated project-relative path but has no clickable link. Set `status` to `available` and provide the actual safe project-relative path once the file exists. Existing entries without `status` remain available for compatibility. The page does not verify file existence, so check it before marking a file available. Reconcile any exported review before editing JSON; validate and regenerate the HTML after meaningful production changes.

## Production overview

`production.py` keeps the storyboard's living production overview current, separately from design
approval: `placeholders` adds planned placeholder files for art nodes and the spec/AGS room for each
room; `link` marks a file available (or upgrades a planned placeholder); `status` sets a node's
production status and note; `check` reports linked files that are missing and counts by status. The
review page shows production marks in the outline and a production summary. Validate and render the
page after updates.
