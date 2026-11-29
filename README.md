# Adventure Game Maker

Make a source-grounded point-and-click adventure in AGS 3.6.3. This repository supplies a Tumbleweed starter, an editable storyboard viewer, production tools and specialist instructions. A coding agent still reads the book, creates the design, coordinates the work and verifies the game; these files do not turn a book into a finished game by themselves.

## Start with a coding agent

1. Clone this repository and open it in your coding agent. Give the agent the book file (`.txt` or `.pdf`) and a short name for the game. Ask it to read `AGENTS.md` and `docs/AGENT-WORKFLOW.md` before starting. These are plain Markdown instructions usable with any agent; platform-specific role files are optional.
2. On Windows with PowerShell, Git, Python and AGS 3.6.3 available, create a separate game repository:

   ```powershell
   powershell -ExecutionPolicy Bypass -File ./New-Adventure.ps1 -Name my-game -Source 'C:/path/to/book.txt'
   ```

   The script creates a sibling repository by default, copies the original under `source/`, excludes it from Git and records provenance. It does not read or interpret the book. Use `-Destination` to choose another new directory outside this maker repository. Never overwrite an existing project. If dependencies, credentials or OS support are missing, report the specific limitation; do not claim a game was created or change the original source.
3. Open the new game directory with the agent. The agent reads the complete source and game `AGENTS.md`, creates a source guide and authors a proposed `design/storyboard.json`, then renders `design/storyboard.html` using `tools/storyboard/storyboard.py`. See `tools/storyboard/README.md` for commands and the review format. For plain text, `tools/storyboard/source-reader.py` helps find numbered lines; PDF work requires a PDF reader and page references. Report incomplete or unreadable sources.
4. Review the local HTML, propose changes, and share its exported review JSON with the agent. The agent reconciles the changes and regenerates the page. Story, puzzles, text, artwork descriptions, target languages and open questions stay proposed until you approve them. Approve the entire storyboard or a defined section and the production scope explicitly; do not infer approval from opening, exporting or changing the page.
5. The agent validates the approved scope and generates a master plan with component tasks, dependencies, ownership and checks. Independent tasks may be delegated in parallel when the environment supports it. Shared AGS project, sprite and room writes must be coordinated and integrated safely. The agent then implements only the approved scope, using the reusable tools and recording links to produced assets.
6. Compile and playtest the result. Check source fidelity, progression and puzzle recovery, translations, mouse and one-finger interaction, and save/load as applicable. Distinguish compilation, static inspection and actual runtime/touch tests. Publish a repository, game or website only on request.

## Agents and capabilities

Before asset production, the agent asks whether to generate art in its current
environment or prepare prompts for another artist or agent, unless the user
has already chosen. Prompt handoffs include specifications and references;
they do not claim an image exists until it is supplied.

Read `docs/AGENT-WORKFLOW.md` for the portable director workflow and `adv_starter/docs/SPECIALISTS.md` for role responsibilities. Codex may use `.codex/agents/`; other environments can delegate equivalent bounded tasks using the portable roles. If sub-agents are unavailable, one agent performs the roles sequentially with the same checks. If image generation or AGS is unavailable, prepare the exact brief or staged work, explain what is missing, and do not claim the artwork, compile or playtest occurred. Never use a hosted service or upload a book without the user's authorization and the environment's applicable rules.

The local storyboard tools are a review and planning aid. They do not dispatch workers, generate artwork, implement scene logic or prove that a game is playable. Tools and instructions may require adaptation to another platform; the checked implementation targets Windows and AGS 3.6.3.
