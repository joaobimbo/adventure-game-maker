# Static character and view

Use an approved JSON spec like `example.json`, with an existing sprite ID, registered starting room and coordinates. ID 0 requires explicit `allowPlaceholder: true`; it will not supply visible artwork. The tool stages a new native character and one static view containing the same sprite in four direction loops. It returns assigned IDs and an artist prompt; it does not import sprites or create a walk animation or character event handlers.

```powershell
python tools/resources/characters/stage-character.py --project . --spec character.json --out staged-character
python tools/resources/characters/integrate-character.py --project . --stage staged-character
```

Close AGS before integration. The integrator refuses a changed Game.agf, sprite set or stage; checks identity and collisions; backs up Game.agf; and merges only the staged character and view. Projects with multiple character or view folders require manual integration. Compile and inspect appearance, clickability, scaling and behavior in a running game. `.character-backups/` is local recovery data and should not be committed. Animation, source-specific dialogue and interactions are separate work.
