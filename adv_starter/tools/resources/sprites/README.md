# Import sprites into AGS 3.6.3

Given approved PNG files already inside the target project, fill in `example.json` with a unique label per image, project-relative path, optional expected dimensions, and whether transparent pixels are required. Each image must be at most 4096 by 4096 pixels. The tool examines actual pixel alpha, imports into a copied sprite set through AGS.Native, adds native sprite metadata, and writes `sprite-manifest.json` mapping your labels to the IDs assigned by AGS. It is not an artist or image generator and never changes artwork.

```powershell
& "$env:WINDIR/SysWOW64/WindowsPowerShell/v1.0/powershell.exe" -ExecutionPolicy Bypass -File tools/resources/sprites/Stage-Sprites.ps1 -Project . -Spec sprites.json -OutputDirectory staged-sprites
powershell -ExecutionPolicy Bypass -File tools/resources/sprites/Apply-Sprites.ps1 -Project . -Stage staged-sprites
```

Staging copies Game.agf and acsprset.spr and does not alter the target. Review the IDs and alpha observations before applying. Applying requires unchanged original Game.agf, sprite set, source images and staged outputs. It verifies project identity, checks for sprite ID collisions, checks that staged Game.agf differs only by the declared sprite metadata, backs up both original files, and replaces the pair; failures attempt to restore the original sprite set if it remains unchanged since replacement. Backups are retained in `.sprite-backups/`. If the editor is open, the command refuses by default. Use `-AllowOtherEditor` **only** after confirming the editor is working in another worktree: unsaved editor state for this project cannot be detected.

After import, use the returned IDs when creating character views, inventory items or room objects. Import does not automatically assign the sprite, create a walk animation, change scene logic, refresh translations, or prove correct appearance. Compile and inspect visually; test relevant mouse/touch behavior. Transparency requirement means at least one alpha value is below 255; it does not assess image quality. Image or project changes after staging require restaging. AGS native and editor save behavior must be tested for unusual project configurations.
