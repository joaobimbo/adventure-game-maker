# AGS resource audit

Run against a closed AGS 3.6.3 project in 32-bit Windows PowerShell:

```powershell
& "$env:WINDIR/SysWOW64/WindowsPowerShell/v1.0/powershell.exe" -ExecutionPolicy Bypass -File tools/audit/Audit-AGS.ps1 -Project .
```

Use `-AgsDirectory` if installed elsewhere. This reads `Game.agf`, room files and scripts. It lists registered rooms, characters, dialogs, GUI callbacks and native room, hotspot, object and region event bindings. Missing room files and handlers it cannot find in their configured script are errors. Large clickable GUI callbacks, initially disabled controls with callbacks and `_AnyClick` functions with no matching native room binding are review heuristics: legitimate menus, close-ups, dynamic visibility and indirect calls can trigger them. Investigate rather than deleting them automatically.

The audit lists initially hidden and unclickable GUIs and buttons without callbacks as informational, including ID-preserving stubs; those may be intentional. Global functions ending in `_Click` without a matching GUI/control OnClick are review candidates, not proof they are unused; other events and indirect calls may invoke them. Never delete resources based solely on this report.

The check reads function declarations as text and can miss uncommon valid AGS syntax or functions from other script modules. It does not validate room masks, all control event types, script runtime calls, character behavior, dialog content, inventory, translations, source fidelity, or gameplay. Registered does not mean reachable or active at runtime. Compiling and playtesting remain necessary. Exit code 1 means a static issue or room-read failure was found; other errors also fail the command. The audit does not modify project files.
