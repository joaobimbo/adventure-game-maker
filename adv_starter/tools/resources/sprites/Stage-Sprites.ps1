[CmdletBinding()]
param([Parameter(Mandatory)][string]$Project,[Parameter(Mandatory)][string]$Spec,[Parameter(Mandatory)][string]$OutputDirectory,[string]$AgsDirectory='C:\Program Files (x86)\Adventure Game Studio 3.6.3')
$ErrorActionPreference='Stop'
if ([IntPtr]::Size -ne 4) { throw 'Run in 32-bit Windows PowerShell.' }
$root=(Resolve-Path -LiteralPath $Project).Path
$specPath=(Resolve-Path -LiteralPath $Spec).Path
$gamePath=Join-Path $root 'Game.agf'; $spritesPath=Join-Path $root 'acsprset.spr'
foreach($file in @($gamePath,$spritesPath)){if(-not(Test-Path -LiteralPath $file -PathType Leaf)){throw "Missing $file"}}
if(Test-Path -LiteralPath $OutputDirectory){throw 'OutputDirectory already exists.'}
$s=Get-Content -Raw -LiteralPath $specPath | ConvertFrom-Json
if(-not $s.images -or @($s.images).Count -lt 1 -or @($s.images).Count -gt 100){throw 'Specify 1 to 100 images.'}
$xml=New-Object System.Xml.XmlDocument; $xml.PreserveWhitespace=$true; $xml.Load($gamePath)
$guid=$xml.SelectNodes('//GUIDAsString'); if($guid.Count -ne 1 -or -not $guid[0].InnerText){throw 'Game identity missing or ambiguous.'}
$folder=$xml.SelectSingleNode('//Sprites/SpriteFolder[@Name="Main"]/Sprites'); if(-not $folder){throw 'Main sprite folder not found.'}
$existingSlots=@{}; foreach($node in $xml.SelectNodes('//Sprite[@Slot]')){$existingSlots[$node.GetAttribute('Slot')]=$true}
$hashes=@{ 'Game.agf'=(Get-FileHash -LiteralPath $gamePath -Algorithm SHA256).Hash; 'acsprset.spr'=(Get-FileHash -LiteralPath $spritesPath -Algorithm SHA256).Hash }
$rootPrefix=$root.TrimEnd([IO.Path]::DirectorySeparatorChar)+[IO.Path]::DirectorySeparatorChar
$names=@{}; $paths=@{}; $inputs=@()
Add-Type -AssemblyName System.Drawing
foreach($entry in $s.images){
  if($entry.name -notmatch '^[A-Za-z][A-Za-z0-9_-]*$' -or $names.ContainsKey($entry.name)){throw 'Each image needs a unique simple name.'}; $names[$entry.name]=$true
  if(-not($entry.file -is [string]) -or [IO.Path]::IsPathRooted($entry.file)){throw 'Each file must be a project-relative PNG path.'}
  $full=[IO.Path]::GetFullPath((Join-Path $root $entry.file)); if(-not $full.StartsWith($rootPrefix,[StringComparison]::OrdinalIgnoreCase) -or [IO.Path]::GetExtension($full).ToLowerInvariant() -ne '.png' -or -not(Test-Path -LiteralPath $full -PathType Leaf)){throw "Invalid project-relative PNG: $($entry.file)"}
  if($paths.ContainsKey($full)){throw 'Do not import the same image twice in one batch.'}; $paths[$full]=$true
  if($entry.requireTransparency -isnot [bool]){throw 'Each image must specify boolean requireTransparency.'}
  $bitmap=[System.Drawing.Bitmap]::new($full)
  try {
    if($bitmap.Width -lt 1 -or $bitmap.Height -lt 1 -or $bitmap.Width -gt 4096 -or $bitmap.Height -gt 4096){throw 'Image dimensions must be between 1 and 4096.'}
    if($null -ne $entry.width -and ($entry.width -isnot [int] -or $entry.width -ne $bitmap.Width)){throw "Width mismatch: $($entry.file)"}
    if($null -ne $entry.height -and ($entry.height -isnot [int] -or $entry.height -ne $bitmap.Height)){throw "Height mismatch: $($entry.file)"}
    $hasAlpha=[System.Drawing.Image]::IsAlphaPixelFormat($bitmap.PixelFormat); $transparent=$false
    if($hasAlpha){for($y=0;$y -lt $bitmap.Height -and -not $transparent;$y++){for($x=0;$x -lt $bitmap.Width;$x++){if($bitmap.GetPixel($x,$y).A -lt 255){$transparent=$true;break}}}}
    if($entry.requireTransparency -and -not $transparent){throw "Image has no transparent pixels: $($entry.file)"}
    $inputs += [ordered]@{ name=[string]$entry.name; file=[string]$entry.file; full=$full; width=$bitmap.Width; height=$bitmap.Height; hasAlpha=$hasAlpha; hasTransparency=$transparent; sha256=(Get-FileHash -LiteralPath $full -Algorithm SHA256).Hash }
  } finally {$bitmap.Dispose()}
}
$out=[IO.Path]::GetFullPath($OutputDirectory); New-Item -ItemType Directory -Path $out | Out-Null
Copy-Item -LiteralPath $gamePath,$spritesPath -Destination $out
[Reflection.Assembly]::LoadFrom((Join-Path $AgsDirectory 'AGS.Types.dll')) | Out-Null
[Reflection.Assembly]::LoadFrom((Join-Path $AgsDirectory 'AGS.Native.dll')) | Out-Null
$old=[Environment]::CurrentDirectory; $native=$null
try {
  [Environment]::CurrentDirectory=$out
  $native=[AGS.Native.NativeMethods]::new('3.6.3.17'); $native.Initialize()
  $stagedGame=Join-Path $out 'Game.agf'; $gameXml=New-Object System.Xml.XmlDocument; $gameXml.Load($stagedGame)
  $game=[AGS.Types.Game]::new(); $game.FromXml($gameXml.DocumentElement); $game.DirectoryPath=$out
  $messages=[AGS.Types.CompileMessages]::new(); $native.NewGameLoaded($game,$messages)
  foreach($entry in $inputs){
    $bitmap=[System.Drawing.Bitmap]::new($entry.full)
    try {$sprite=$native.AddSpriteFromBitmap($bitmap,[int][AGS.Types.SpriteImportTransparency]::LeaveAsIs,0,$false,$false,$entry.hasAlpha)} finally {$bitmap.Dispose()}
    if($null -eq $sprite -or $existingSlots.ContainsKey([string]$sprite.Number)){throw 'Native importer returned an invalid or existing sprite ID.'}
    $entry['spriteId']=[int]$sprite.Number; $existingSlots[[string]$sprite.Number]=$true
  }
  $native.SaveGame($game)
} finally {if($native){$native.Shutdown()}; [Environment]::CurrentDirectory=$old}
$folder=$xml.SelectSingleNode('//Sprites/SpriteFolder[@Name="Main"]/Sprites')
foreach($entry in $inputs){
  $node=$xml.CreateElement('Sprite')
  foreach($pair in @(@('Slot',$entry.spriteId),@('Width',$entry.width),@('Height',$entry.height),@('ColorDepth',32),@('Resolution','Real'),@('AlphaChannel',$(if($entry.hasAlpha){'True'}else{'False'})))){$attr=$xml.CreateAttribute($pair[0]);$attr.Value=[string]$pair[1];[void]$node.Attributes.Append($attr)}
  $source=$xml.CreateElement('Source')
  $fields=[ordered]@{FileName=$entry.file;OffsetX='0';OffsetY='0';ImportHeight=[string]$entry.height;ImportWidth=[string]$entry.width;ImportAsTile='False';Frame='0';RemapToGamePalette='False';RemapToRoomPalette='False';ImportMethod='LeaveAsIs';TransparentColorIndex='0';ImportAlphaChannel=$(if($entry.hasAlpha){'True'}else{'False'})}
  foreach($field in $fields.GetEnumerator()){$child=$xml.CreateElement($field.Key);$child.InnerText=$field.Value;[void]$source.AppendChild($child)}
  [void]$node.AppendChild($source); [void]$folder.AppendChild($node)
}
foreach($name in $hashes.Keys){if((Get-FileHash -LiteralPath (Join-Path $root $name) -Algorithm SHA256).Hash -ne $hashes[$name]){throw 'Source project changed while staging; discard stage.'}}
foreach($entry in $inputs){if((Get-FileHash -LiteralPath $entry.full -Algorithm SHA256).Hash -ne $entry.sha256){throw 'Source image changed during staging; discard stage.'}; $entry.Remove('full')}
$xml.Save((Join-Path $out 'Game.agf'))
$manifest=[ordered]@{version=1;gameGuid=$guid[0].InnerText;source=$hashes;stagedGameSha256=(Get-FileHash -LiteralPath (Join-Path $out 'Game.agf') -Algorithm SHA256).Hash;stagedSpritesSha256=(Get-FileHash -LiteralPath (Join-Path $out 'acsprset.spr') -Algorithm SHA256).Hash;images=$inputs}
$manifest | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath (Join-Path $out 'sprite-manifest.json') -Encoding UTF8
Write-Output "Staged $($inputs.Count) sprite(s); IDs: $(($inputs | ForEach-Object { $_.name + '=' + $_.spriteId }) -join ', '). No live files changed."
