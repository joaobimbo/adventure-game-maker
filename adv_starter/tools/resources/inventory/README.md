# Inventory item resource

Use an approved JSON specification like `example.json`. The sprite ID must already be registered in the target game's `Game.agf`; ID 0 is permitted only with explicit `allowPlaceholder: true`. The tool does not generate art or import sprites. It writes an artist prompt and a manifest with the actual inventory ID.

```powershell
python tools/resources/inventory/inventory.py stage --project . --spec item.json --out staged-item
python tools/resources/inventory/inventory.py integrate --project . --stage staged-item
```

Close AGS before integration. Staging never edits the project. Integration checks project identity and the original project hash, refuses changed or duplicate input, backs up Game.agf, and merges only the inventory registration. Restage after any project change. Check the manifest and import approved art through AGS separately. This tool does not create a room object, implement item use or pickup, translate text, or test behavior. Compile and playtest the requested result. Backups are in `.inventory-backups/`; keep them out of Git.
