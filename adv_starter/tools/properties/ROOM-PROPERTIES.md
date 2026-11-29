# Native room properties

Find a room, hotspot or object property by name substring with the AGS 3.6.3 native reader. It reads a temporary copy, not the live room:

```powershell
& "$env:WINDIR/SysWOW64/WindowsPowerShell/v1.0/powershell.exe" -ExecutionPolicy Bypass -File tools/properties/Room-Properties.ps1 -Action list -Project . -Room 3 -Kind object -Name oPen -Query base
```

Use `-Kind room` without a name for the room itself, or `-Kind hotspot -Name hName` for a hotspot. Results include scalar values, types and writable flags; complex values are identified but not expanded. A list is capped at 40 properties; narrow with `-Query`.

For supported scalar changes, stage into a new directory, review the result, then apply:

```powershell
& "$env:WINDIR/SysWOW64/WindowsPowerShell/v1.0/powershell.exe" -ExecutionPolicy Bypass -File tools/properties/Room-Properties.ps1 -Action stage -Project . -Room 3 -Kind object -Name oPen -Property Baseline -Value 600 -Stage staged-property
powershell -ExecutionPolicy Bypass -File tools/properties/Room-Properties.ps1 -Action apply -Project . -Stage staged-property
```

Apply checks hashes of Game.agf, the sprite set and room, checks the stage, and keeps a backup in `.room-property-backups/`. It refuses while AGS Editor is running unless `-AllowOtherEditor` is explicitly supplied after confirming the editor is open on a different worktree. Integer, Boolean, text and enum scalar types are supported; identity, image, events and room dimensions use dedicated tools. The helper does not validate every property's permissible range or edit masks or event wiring. Runtime scripts can override editor properties: inspect direct script references, compile and test the intended behavior. The helper cannot see unsaved editor changes or guarantee a conflict-free write if another process changes files during the final replacement.
