# Place a native room object

Supply a registered room, existing sprite ID, unique object script name, position, initial visibility, optional baseline, optional Look at text and optional already-registered inventory item to pick up. See `example.json`. Stage using 32-bit Windows PowerShell and AGS 3.6.3:

```powershell
& "$env:WINDIR/SysWOW64/WindowsPowerShell/v1.0/powershell.exe" -ExecutionPolicy Bypass -File tools/resources/placement/Stage-RoomObject.ps1 -Project . -Spec prop.json -OutputDirectory staged-prop
powershell -ExecutionPolicy Bypass -File tools/resources/placement/Apply-RoomObject.ps1 -Project . -Stage staged-prop
```

Staging uses copies of the room, project metadata and sprite set. Applying requires AGS Editor to be closed and refuses changed inputs or stage; it backs up and replaces only the target room and room script. It does not edit the live project during staging. The generated object uses the native object AnyClick slot and the Tumbleweed verb handler. When configured for pickup, the generated handler adds the named inventory item, hides the object, and adds a room-load check to keep it hidden while the item is owned. This is not a general permanent-collected flag: dropping or consuming the item may make it reappear after re-entry. Use explicit story state for those cases. It does not create the inventory item, import the sprite, add translations, or guarantee correct walkable/occlusion masks. Review the staged script, compile, and test mouse, touch, pickup, revisit, save/load and visual layering. `.room-object-backups/` is local recovery data and should not be committed.
