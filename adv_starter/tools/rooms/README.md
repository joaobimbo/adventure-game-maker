# Create a new AGS room

This tool creates a *staged* new native room from a JSON specification and a supplied background. It does not edit the project. Use a new, unused room number and output directory; it refuses to overwrite existing room files or room registrations. It imports the background, draws walkable and hotspot masks, generates basic interaction handlers, and registers the room in a copy of Game.agf. The original project and its masks stay untouched.

Copy `example.json`, select an unused room number, change the description and point `background` to an existing PNG (relative to the spec file or absolute). Update the shapes and destination to fit the approved art and scene. The sample's dimensions and room 3 destination are placeholders, not a playable doctor scene. Invoke 32-bit Windows PowerShell with AGS 3.6.3 installed:

```powershell
& "$env:WINDIR/SysWOW64/WindowsPowerShell/v1.0/powershell.exe" -ExecutionPolicy Bypass -File tools/rooms/Create-Room.ps1 -Project . -Spec room.json -OutputDirectory generated-room
```

`walkableAreas` contains IDs 1–15, each with one or more inclusive rectangles. Optional `minScale` and `maxScale` set continuous scaling. The older single `walkable` rectangle is still supported, as area 1. `hotspots` contains IDs 1–49, unique AGS names starting with `h`, descriptions, rectangles, optional walk-to points, and optional `look`, `use` or `talk` actions. A rectangle covers both end coordinates. Each action either displays `say` text or transitions to `room` at target `x` and `y`. Check that the destination exists and coordinates are walkable; the tool cannot determine that. Names, coordinates and authored interactions are inputs: the tool cannot infer them from a picture.

Generated event handlers use the Tumbleweed `Verbs.UsedAction` API and normal `Room.ProcessClick` dispatch. Games that intercept clicks, including this project's Heart of Darkness preview, need explicit integration with their own input code. Inventory use, conditional state, branching dialogue, objects, occlusion masks, polygons and automatic entrance transitions are not supported. Multiple rectangles can approximate a complex mask but require visual review; overlapping hotspots are rejected. Text passed to `Display` and hotspot descriptions must be included in AGS translation sources and tested in agreed languages.

Close AGS before integrating. Review the staged room, then run `powershell -ExecutionPolicy Bypass -File tools/rooms/Integrate-Room.ps1 -Project . -Stage generated-room`. The integrator checks the stage manifest, project identity, room collisions and current project hash; it makes a backup and merges only the room registration into the current Game.agf. Do not copy the staged Game.agf over the project. If the project changed after staging, review those changes and dependencies, then pass the reviewed current Game.agf SHA256 with `-ExpectedProjectSha256` or regenerate the stage. The guard cannot detect unsaved editor state or prove compatibility.

Add an entrance from the previous scene, integrate any custom input and dialogue, audit resource bindings, compile, and playtest with mouse and touch. Inspect all masks, walk-to points, scale and action text visually. The generator does not produce artwork, translations or characters. The integration checks do not verify character/dialog references, hotspot bindings, event handlers, runtime behavior or save/load. Native support and integration have not been validated on all AGS versions or configurations.

After integration, run the separate resource audit described in `tools/audit/README.md`. A clean audit and successful compile do not prove that generated actions are reachable or that every dependency and puzzle condition is correct.
