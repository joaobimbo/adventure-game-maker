# Create a new AGS room

This tool creates a *staged* new native room from a JSON specification and a supplied background. It does not edit the project. Use a new, unused room number and output directory; it refuses to overwrite existing room files or room registrations. It creates a blank room, imports the background, optionally draws one rectangular walkable area, creates an empty room script, and registers the room in a copy of Game.agf. The original project and its masks stay untouched.

Copy `example.json`, select an unused room number, change the description and point `background` to an existing PNG (relative to the spec file or absolute). Update the optional walkable rectangle to fit the image. Invoke 32-bit Windows PowerShell with AGS 3.6.3 installed:

```powershell
& "$env:WINDIR/SysWOW64/WindowsPowerShell/v1.0/powershell.exe" -ExecutionPolicy Bypass -File tools/rooms/Create-Room.ps1 -Project . -Spec room.json -OutputDirectory generated-room
```

Close the editor; review the staged files. To integrate, back up the current Game.agf, ensure it has not changed since the staging run, and copy the staged Game.agf, roomN.crm, and roomN.asc into the project. Open in AGS, inspect the room and walkable mask, connect entrances/exits and interactions in project scripts, compile, and playtest. Staging only creates a new room; it does not create artwork, dialogue, hotspots, exits, translations, a character, or a scene transition. An empty script and simple rectangle are starting points, not a finished game. Native room support and project integration have not been validated on all AGS versions or project configurations.
