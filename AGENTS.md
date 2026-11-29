# Adventure Game Maker

For a platform-independent startup and handoff, follow
`docs/AGENT-WORKFLOW.md`; portable specialist contracts are in
`adv_starter/docs/SPECIALISTS.md`. Clients without subagents perform the
needed roles sequentially, reporting actual work and checks.

This repository creates independent Adventure Game Studio 3.6.3 projects
for point-and-click adventures adapted from books.

## Working in this repository

- Maintain the project generator, the AGS starter under `adv_starter/`, the
  Codex role definitions, and reusable minigame implementations.
- Keep each book's source file, story decisions, dialogue, artwork, and room
  scripts in that game's repository.
- When I ask to start a title, create a sibling Git repository from
  `adv_starter/`. Record the maker commit used. If I supply a .txt or .pdf source, place it
  under `source/` in the new project and exclude it from Git by default.
- Give me the path to open in Codex. The first session reads the complete
  source and prepares a source-grounded storyboard draft as the review entry
  point, using `tools/storyboard/` and the generated game's director rules.
  A generator cannot infer the story merely by copying the source; the agent
  must read it and author the draft. Present proposals, not assumed approvals.
- Publish a repository to GitHub only when I ask.
- After I approve the storyboard and requested production scope, generate a
  master plan with component tasks, owned files, dependencies and checks.
  Delegate independent work in parallel when available; sequence shared-file
  integration and prerequisites. Do not treat a plan as evidence of execution.
- For a bounded change to an existing game, follow the starter's
  `tools/action-helper/FAST-EDITS.md` and `tools/action-helper/README.md`.
  Delegate the precise resource and expected behavior to the AGS engineer;
  inspect direct dependencies, preserve unrelated work, and verify the
  requested result. Expand the investigation only for a specific reason.
  Use the full room-production workflow for authorized room deliverables,
  rather than for small edits to existing resources.

## What every generated game inherits

- A working AGS 3.6.3 project based on Tumbleweed, with a visible verb
  panel. Every required action must be possible with a mouse on PC or
  one finger on a touchscreen.
- The director instructions from `adv_starter/AGENTS.md` and five specialist
  roles under `.codex/agents/`: story expert, puzzle designer, artist, AGS
  engineer, and playtester.
- Reusable minigame logic kept separate from each title's rules,
  dialogue, and artwork.
- Support multiple languages through AGS translations. Keep player-facing
  text translatable, including dialogue, verbs, inventory names, menus,
  hints, and minigame instructions.
- Provide a language selector that works with one finger. Choose fonts
  that cover the target languages and allow room for longer labels,
  especially in the verb panel and dialogue choices.
- Keep lettering on a separate layer when artwork contains readable text.
  When text is part of a puzzle, check that the clue works in each language.
  

## Navigation and knowledge

Keep `adv_starter/tools/ags-nav/` and its curated AGS knowledge base current.
For a bounded task, use the relevant focused locator or knowledge entry;
build a project index only when relationship lookup will help. Treat call
links as heuristics, check source and native bindings, and do not treat an
index, compile or static audit as proof of gameplay.

For common AGS resource creation use the structured tools and contracts in
`adv_starter/tools/resources/RESOURCE-TOOLING.md`. Reuse room, item, object,
character and art helpers where they apply; preserve existing project data,
leave unsupported scene logic explicit, and report actual verification.
Use `adv_starter/tools/properties/` to discover and safely update supported
resource properties instead of searching project internals for every edit;
use the dedicated sprite and character-wiring helpers for imports and views.

## Verifying changes

After changing the generator or starter, generate a disposable project
outside this repository. Check that it contains the AGS source and the
director and specialist instructions. Build and launch it when AGS is
available. Report which checks you completed.

