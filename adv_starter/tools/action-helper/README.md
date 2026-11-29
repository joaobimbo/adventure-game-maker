# Small AGS action fast path

For a bounded request, give the AGS engineer: project/worktree, room, character script name, verb, desired response or state change, prerequisites, and the expected result. Include the source passage when the content depends on the book. Assign only the relevant files and avoid overlapping another active editor or agent.

```powershell
powershell -ExecutionPolicy Bypass -File tools/action-helper/Inspect-CharacterAction.ps1 -Project . -Character cSlimKnitter -Verb TalkTo
```

This read-only helper finds the character's registered events and shows the start of their script handlers. The verb argument labels the request; it does not prove the handler implements that verb. The helper is for AGS 3.6.3 Game.agf XML and does not change the project. It reports an event index, not its semantic name. Read the relevant handler and Tumbleweed dispatch when necessary. It shows at most 30 lines per handler and may not cover module-specific or uncommon declarations.

The engineer should change the smallest existing native AGS event handler or register a missing native event; preserve current interactions, state and translation-ready text. If an action is already present, identify why it cannot execute before adding a duplicate. Compile once after the change, then perform the requested mouse/touch check when possible. Report actual observations and untested behavior. Consult documentation or broader code only when a specific unknown requires it. Do not generate a room, artwork, or a new framework for a one-action edit.

Example request: `Room 2; cSlimKnitter; TalkTo; silently lead Marlow to the waiting-room continuation; keep LookAt and Use; check mouse/touch and compile.` This example illustrates a request, not authorization to change a game.
