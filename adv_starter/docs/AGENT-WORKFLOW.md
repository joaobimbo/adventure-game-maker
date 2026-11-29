# Portable agent workflow

This document is the platform-independent entry point for a coding agent. Follow the user's current instructions and the applicable `AGENTS.md`; if your client does not load that file automatically, read it explicitly. The game directory's `AGENTS.md` and approved design govern game work. The `.codex/agents/*.toml` files are optional Codex-specific role adapters; in the maker read `adv_starter/docs/SPECIALISTS.md`, and in a generated game read `docs/SPECIALISTS.md`.

## 1. Project creation

Confirm the supplied source exists and is a `.txt` or `.pdf`; never invent a missing book. Run the maker's `New-Adventure.ps1` with an unused slug and source path. The generator creates a sibling game Git repository, copies the starter and source, excludes source from Git, records `maker-origin.json`, and commits the starter. It does not analyze the book. Use a destination outside the maker repository. Do not overwrite a pre-existing path or publish without an explicit user request. Report the new path and environment/tool limitations.

The original source is ignored by Git and will not appear in a fresh clone of the game. Before source-dependent work, check `maker-origin.json` for its recorded source path and SHA-256. If the local source is absent, locate the already-authorized original locally or ask the user to provide the same edition; copy it to that path and verify its bytes against the recorded hash. Do not silently substitute a different edition or proceed as if missing passages were read. If the hash differs, report the mismatch and resolve it with the user before relying on references. Never add the book to Git or modify it.

## 2. Read and storyboard

The storyboard HTML also has project settings for writing and target languages,
asset preference and open questions. Exported edits are review data; after
receiving them, validate and reconcile them into the project. When planning,
pass the user's recorded asset choice explicitly as `--art-mode`.

Create `design/` if it does not exist. Write text and JSON as UTF-8 and
check that punctuation and non-ASCII names round-trip without corruption.

In the game repository, read the complete book before proposing an adaptation. Tell the user if the source is incomplete or unreadable. Write `design/source-guide.md` for the arc, causality, characters, chronology, knowledge and revelations with chapter/line references or PDF pages. Preserve ambiguity. Draft `design/storyboard.json` as proposed, then validate and render it with `tools/storyboard/storyboard.py`; see that tool's README and example schema. Cover the narrative arc with expandable rooms/scenes and relevant characters, objects, hotspots, player actions, dialogue, source-based descriptions, artwork prompts, puzzles, minigames, transitions, conditions and dependencies. Include puzzle goal, clues, solution, feedback, recovery and consequence, and identify additions. Add links to actual generated art or animation only once it exists. Keep player-facing text free of provenance labels.

Present the local review page and start discussion with one interesting adaptation choice. Record decisions and open questions separately in `design/game.md`, agree writing and target languages, and flag translation-sensitive clues. The review page exports JSON rather than writing directly to the game: import the user's returned review, validate it and consciously incorporate feedback. Editing an approved item makes it proposed again. Never treat saved or exported status alone as a substitute for the user's actual approval.

## 3. Plan and produce only the approved scope

Before planning asset production, ask the user whether this agent should
generate the artwork here, or prepare prompts and specifications for an
external artist or agent (for example, ChatGPT). Respect an existing explicit
choice; do not ask again. Record it in `design/game.md`. If local image
generation is unavailable, explain that and prepare a handoff when requested.
For external handoff, supply ready-to-use prompts, asset names, visual style,
references, dimensions, format/transparency, animation layout, output paths,
provenance and acceptance criteria. Continue independent approved programming
while awaiting art; do not treat a prompt as a finished asset or block the
entire project unnecessarily. Integrate and verify returned files when supplied.

When the user approves a whole storyboard or a defined section and its production scope, ensure relevant nodes, declared dependencies, languages and questions are resolved. Generate the master plan with `tools/storyboard/storyboard.py plan`, optionally `--room`, and inspect its tasks, source references, ownership and dependencies. A generated plan does not dispatch agents, implement or approve anything. Correct the plan to the real environment; do not assume independent tasks can all write shared AGS files concurrently.

Give each available specialist a precise deliverable, source anchors, input assets, exact owned files, dependencies, output and test expectations. See `docs/SPECIALISTS.md` in the game for the role contracts. Independent research, puzzle planning and artwork may run in parallel when genuinely supported; serialize shared AGS imports and integration, resolve conflicts without discarding changes, and verify each handoff. If the client lacks sub-agents, perform roles sequentially; do not claim delegation occurred. If image generation, external services, the AGS editor or physical touch is unavailable, continue independent work and clearly state what is missing or unverified. Do not send book or art to any external service without appropriate user authorization. The user decides material creative departures.

Use `tools/resources/RESOURCE-TOOLING.md` for supported reusable asset operations and `tools/action-helper/FAST-EDITS.md` for bounded edits. These tools have stated limits; verify inputs and stage guarded updates. Don't overwrite a live project with a stale staged `Game.agf`. Preserve source, existing room masks, assets, and translations; every required action must work with mouse or one finger. Use native AGS translations for player text and separate lettering from artwork. Record asset prompts, masters and provenance.

## 4. Integrate and verify

Build with the game's documented AGS 3.6.3 command, then test from a fresh start through the approved scope. Check source passage and wider arc, interactions and recovery, puzzle clues, translated text and font coverage, menu, inventory, transitions, save/load and replay where relevant. Test physical touch independently when available. Report build identity, observed behavior, defects, and tests not performed; compilation and static checks do not prove playability. Present the result for the user's next decision. Publish only on request.

During production, maintain `design/storyboard.json` as the overview: record planned deliverables as placeholders, link actual project files when produced, and update each affected node?s production status and notes with blockers and verification. Preserve design approval separately. After meaningful changes, validate and regenerate `design/storyboard.html`, first reconciling any outstanding exported review. Do not mark a deliverable available or complete without evidence.
