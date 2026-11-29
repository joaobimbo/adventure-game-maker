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
