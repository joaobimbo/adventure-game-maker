# Low-context production kit

These tools reduce repeated setup and inspection; they do not replace reading the whole source, creative decisions, or a playtest. Work only on the deliverable the user requested. Follow AGENTS.md.

From a generated game root:

```powershell
powershell -ExecutionPolicy Bypass -File tools/Preflight.ps1
powershell -ExecutionPolicy Bypass -File tools/Inspect-Assets.ps1 assets/example.png
powershell -ExecutionPolicy Bypass -File tools/Build-Game.ps1
```

Pass `-AgsDirectory` for another installation or `-Project` for another game. Preflight checks file presence, not actual editor version or translation completeness. Asset inspection reports dimensions and whether the pixel format supports alpha, not whether any pixel is transparent. Build invokes the editor in hidden compile mode; it does not package title-specific external assets or launch the game. Inspect compile output and verify actual output. Follow the user's restrictions on launch and computer control.

## Compact handoff template

Keep one short, current project handoff. Link to detailed decisions rather than repeating the source.

```text
Scope and user-approved decisions:
Open questions and prohibited departures:
Source guide and relevant passage anchors:
Current game paths, build command, external assets:
Task, owned files, dependencies and asset dimensions:
Expected interaction/state changes and translation implications:
Checks actually run, build identity, known failures and unverified items:
```

## Smoke test for the requested playable scope

Record build identity, environment, steps and observed results. Check a fresh start, required interactions and progression, wrong actions and recovery, inventory, dialogue retries, transitions, save/load and replay where applicable. Inspect walkable areas, occlusion and scaling in motion. Test mouse and physical one-finger touch independently when available, including controls that may rely on hover. Check language switching, glyphs, longer text and translated clues when translations exist. Record anything not tested; a compile or code review is not a runtime test.
