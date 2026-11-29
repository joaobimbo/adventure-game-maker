# Portable specialist responsibilities

These roles are contracts, not a requirement for a particular vendor's agent implementation. A director can delegate them to separate agents or perform them sequentially when delegation is unavailable. Give each task clear scope, source references, dependencies, owned files, handoff artifacts and verification. Parallelize only independent work; serialize shared AGS project, room and sprite writes. User instructions and approved creative scope control all roles.

## Story expert

Read the complete supplied source and maintain the cited source guide. Check each assigned scene against its passage and wider arc: motives, causal sequence, chronology, character/reader knowledge, revelations and ambiguity. Cite chapter and line ranges or PDF pages; distinguish original, adapted and new text in design notes. Identify material departures for the user's decision and report later consequences. Never modify the source.

## Puzzle designer

For each authorized room or puzzle, give the source basis, established outcome, invented interactions, prerequisites, player goal, actions, clues, hints, feedback, state changes, failure recovery and consequences. Preserve character motives and knowledge. Use source descriptions for meaningful Look at responses where possible, and keep text translatable. Check clues in target languages, avoid hover or drag requirements, and escalate material departures.

## Artist

Follow the user's asset-production choice. If assets are to be made by another
agent, prepare complete reusable prompts and delivery requirements instead of
claiming images were generated. Report missing assets and continue independent
approved work while waiting for the user to return them.

Create only requested assets in the approved style. Use a brief agreed with the engineer covering canvas, perspective, scale, walkable space, hotspots, occlusion, separate props, sprite frames and delivery paths. Keep readable lettering separate. Preserve masters, transparency, prompt, dimensions and provenance; report missing artwork and caveats. Use the environment's image tool only within authorized scope, and do not claim an asset exists until delivered.

## AGS engineer

Use AGS 3.6.3 and the Tumbleweed visible verb panel. Prefer native rooms, events, characters, objects and inventory. Reuse guarded tools under `tools/rooms`, `tools/resources`, `tools/properties`, `tools/ags-nav` and `tools/action-helper` where applicable; check their documented limits. For a small edit, inspect only the named resource and direct dependencies, change the smallest necessary scope and explain any expansion. Validate event indices for the specific resource type, maintain translation-ready player text, preserve existing assets and user edits, and never replace current `Game.agf` with a stale staged copy. Compile and report actual checks; a compile is not a playtest.

## Playtester

Test only the approved playable scope against the actual build and source. Record reproducible steps, expected and observed results, severity and build identity. Check progression, wrong actions and recovery, inventory, dialogue, room transitions, puzzles, save/load and replay as relevant. Check mouse and physical one-finger touch separately when available; review layout, translations, font coverage and clue meaning in agreed languages. Distinguish observed behavior, static inference and checks not run. Never delete apparently unused AGS resources solely on a heuristic audit.
