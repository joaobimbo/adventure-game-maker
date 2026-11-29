# AGS project property lookup and guarded edits

Find matching scalar properties, including their current values and the project hash:

```powershell
python tools/properties/ags-properties.py --project . find --type character --name cLawyer --match speech
```

The command supports resource types `character`, `inventory`, `dialog`, `view`, `gui`, `control` and registered `room` metadata. Use the resource's exact script/name or room number. It searches scalar XML properties in `Game.agf`, including nested paths; it does not read binary room objects/hotspots, room geometry, sprite pixels or runtime state. A room's name in Game.agf is not its native room mask. Use `tools/ags-nav/Inspect-Room.ps1` or AGS Editor for native room resources.

Add `--json` after `find` to receive an explicit `Game.agf` resource address,
the current value and hash, a guarded update argument array (with
`<NEW_VALUE>` as a placeholder), editability, and up to five literal direct
references in project-root `.asc` scripts, each with file and line. Review
references before using the array, and substitute a validated value; it is not
an executable command to run unchanged. The reference search can miss aliases,
dynamic assignments and modules in subdirectories, and a match can be a read
or comment rather than an override. No references is not proof of no override.

For searching and staging supported property updates on native room objects,
hotspots and rooms, use `tools/properties/ROOM-PROPERTIES.md`.

To change a scalar property, close the editor, read the property's exact current value and hash, then pass both as guards:

```powershell
python tools/properties/ags-properties.py --project . set --type character --name cLawyer --property SpeechColor --value 31 --expect 65535 --sha256 <HASH_FROM_FIND>
```

The numeric value is an AGS color value; check the project's color depth/palette and intended color before choosing one. The command validates Boolean and integer syntax, accepts selected free-text fields, creates an ignored local `.ags-property-backups/` backup, refuses stale hash or value, and atomically replaces Game.agf. It refuses identity, IDs, event bindings, custom-property structures and resource-reference fields such as view and sprite IDs; use a dedicated resource tool or AGS Editor for those. It cannot validate property-specific ranges, detect unsaved editor state, prevent an external write in the narrow interval between final hash check and replacement, or detect scripts overriding editor values. Reopen the project, inspect the result, compile, and test the requested behavior. Translate player-facing text according to the project instructions.

The example requires the actual values from the current project. `find` is read-only; `set` changes the project file. Event actions, masks and other binary data are not modified by this tool.
