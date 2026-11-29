# Character events and animation views

Use a JSON spec like `example.json` with an **existing** character, an existing event handler, and/or a new view made from **existing** AGS sprite IDs. `event` and `animation` are individually optional; supply at least one. `event.type` is one of `Look`, `Interact`, `Talk`, `UseInv`, `AnyClick`, `PickUp`, `Mode8`, `Mode9`. The helper validates that the named function has the character event signature in the character's registered script module. If a slot has a different handler, it refuses replacement unless `expectedHandler` is supplied after review. It does not write event logic.

Animation `loops` is an ordered list of sprite-ID arrays; each inner array is one loop and each number is an existing nonzero sprite. Supply the correct AGS loop ordering and frames yourself. `delay` sets the frame delay; `assignNormalView` updates the character's normal view. This makes a native view, not a guarantee of correct walking, scaling or appearance.

```powershell
python tools/resources/wiring/character-wiring.py stage --project . --spec wiring.json --out staged-wiring
python tools/resources/wiring/character-wiring.py apply --project . --stage staged-wiring
```

Close AGS before applying. Staging does not modify the project. The manifest includes hashes of Game.agf and relevant scripts/sprite data. Apply refuses stale or altered dependencies, recalculates the same targeted changes against the current project, backs up Game.agf, and atomically updates it. Backups live in `.character-wiring-backups/` and should stay local. It does not create or import sprites, author behavior, handle every AGS view setting, or verify runtime dispatch. Compile and test the intended interaction and animation with mouse and touch. Review the stage and preserve unrelated project work.
