# Character sheet helper

Copy `example.json` and supply an approved character description, style, frame size, number of frames per direction and ordered direction names. Run:

```powershell
powershell -ExecutionPolicy Bypass -File tools/sprites/Character-Sheet.ps1 -Spec character.json
powershell -ExecutionPolicy Bypass -File tools/sprites/Character-Sheet.ps1 -Spec character.json -Action slice -Sheet sheet.png -OutputDirectory frames
```

The first command prints a prompt; it does not generate an image. Supply an image from your chosen image tool. The second requires exact canvas dimensions and a new output directory, then slices the grid to PNGs. Review transparency, alignment and every animation visually. Image generators may not follow exact dimensions or grid layout. This prototype does not import sprites, create AGS characters, assign views or validate animation quality. Preserve originals and record provenance separately.
