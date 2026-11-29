[CmdletBinding()]
param([Parameter(Mandatory)][string]$Project,[Parameter(Mandatory)][string]$Stage,[switch]$AllowOtherEditor)
$ErrorActionPreference='Stop'
function Hash([string]$p){(Get-FileHash -LiteralPath $p -Algorithm SHA256).Hash}
$root=(Resolve-Path -LiteralPath $Project).Path; $stagePath=(Resolve-Path -LiteralPath $Stage).Path
$game=Join-Path $root 'Game.agf'; $sprites=Join-Path $root 'acsprset.spr'
$m=Get-Content -Raw -LiteralPath (Join-Path $stagePath 'sprite-manifest.json') | ConvertFrom-Json
if($m.version -ne 1 -or -not $m.gameGuid -or -not $m.images){throw 'Invalid sprite manifest.'}
$sources=@('Game.agf','acsprset.spr')
foreach($name in $sources){$p=$m.source.PSObject.Properties[$name];if(-not $p -or $p.Value -notmatch '^[A-Fa-f0-9]{64}$' -or -not(Test-Path -LiteralPath (Join-Path $root $name) -PathType Leaf) -or (Hash (Join-Path $root $name)) -ne $p.Value){throw "Project changed or missing: $name. Restage."}}
$stagedGame=Join-Path $stagePath 'Game.agf';$stagedSprites=Join-Path $stagePath 'acsprset.spr'
if(-not(Test-Path -LiteralPath $stagedGame) -or -not(Test-Path -LiteralPath $stagedSprites) -or (Hash $stagedGame) -ne $m.stagedGameSha256 -or (Hash $stagedSprites) -ne $m.stagedSpritesSha256){throw 'Stage changed or incomplete.'}
if(Get-Process -Name AGSEditor -ErrorAction SilentlyContinue){
  if(-not $AllowOtherEditor){throw 'AGS Editor is running. Close it or, only if it is editing a different worktree, pass -AllowOtherEditor.'}
  Write-Warning 'AllowOtherEditor specified: verify AGS is not editing this project.'
}
$live=New-Object System.Xml.XmlDocument; $live.PreserveWhitespace=$true; $live.Load($game)
$staged=New-Object System.Xml.XmlDocument; $staged.PreserveWhitespace=$true; $staged.Load($stagedGame)
$guids=$live.SelectNodes('//GUIDAsString');$stageGuids=$staged.SelectNodes('//GUIDAsString')
if($guids.Count -ne 1 -or $stageGuids.Count -ne 1 -or $guids[0].InnerText -ne $m.gameGuid -or $stageGuids[0].InnerText -ne $m.gameGuid){throw 'Game identity mismatch.'}
$rootPrefix=$root.TrimEnd([IO.Path]::DirectorySeparatorChar)+[IO.Path]::DirectorySeparatorChar
$used=@{}; foreach($entry in $m.images){
  if($entry.spriteId -isnot [int] -or $entry.spriteId -lt 1 -or $used.ContainsKey([string]$entry.spriteId)){throw 'Invalid or duplicate staged sprite ID.'};$used[[string]$entry.spriteId]=$true
  if(-not($entry.file -is [string]) -or [IO.Path]::IsPathRooted($entry.file)){throw 'Invalid source image path.'}
  $image=[IO.Path]::GetFullPath((Join-Path $root $entry.file)); if(-not $image.StartsWith($rootPrefix,[StringComparison]::OrdinalIgnoreCase) -or -not(Test-Path -LiteralPath $image -PathType Leaf) -or (Hash $image) -ne $entry.sha256){throw 'Source image missing or changed.'}
  if($live.SelectNodes("//Sprite[@Slot='$($entry.spriteId)']").Count -ne 0){throw 'Sprite ID collision.'}
  $matches=$staged.SelectNodes("//Sprite[@Slot='$($entry.spriteId)']");if($matches.Count -ne 1 -or $matches[0].SelectSingleNode('./Source/FileName').InnerText -ne $entry.file){throw 'Staged sprite metadata does not match manifest.'}
  [void]$matches[0].ParentNode.RemoveChild($matches[0])
}
if($staged.OuterXml -ne $live.OuterXml){throw 'Stage includes changes beyond the declared sprite registrations; refusing overwrite.'}
$backup=Join-Path (Join-Path $root '.sprite-backups') ([guid]::NewGuid().ToString('N')); New-Item -ItemType Directory -Path $backup -Force | Out-Null
foreach($name in $sources){Copy-Item -LiteralPath (Join-Path $root $name) -Destination (Join-Path $backup $name);if((Hash (Join-Path $backup $name)) -ne $m.source.$name){throw "Backup failed: $name"}}
$spriteTemp=Join-Path $root ('.sprite-'+[guid]::NewGuid().ToString('N')+'.spr.tmp');$gameTemp=Join-Path $root ('.sprite-'+[guid]::NewGuid().ToString('N')+'.agf.tmp');$spriteApplied=$false
try {
  Copy-Item -LiteralPath $stagedSprites -Destination $spriteTemp;Copy-Item -LiteralPath $stagedGame -Destination $gameTemp
  foreach($name in $sources){if((Hash (Join-Path $root $name)) -ne $m.source.$name){throw "Project changed during integration: $name"}}
  [IO.File]::Replace($spriteTemp,$sprites,(Join-Path $backup 'replaced.spr'));$spriteApplied=$true
  if((Hash $game) -ne $m.source.'Game.agf'){throw 'Game.agf changed during integration.'}
  [IO.File]::Replace($gameTemp,$game,(Join-Path $backup 'replaced.agf'))
} catch {
  if($spriteApplied -and (Hash $sprites) -eq $m.stagedSpritesSha256){Copy-Item -LiteralPath (Join-Path $backup 'acsprset.spr') -Destination $sprites -Force}
  throw "Sprite integration failed; inspect project and backup $backup. $($_.Exception.Message)"
} finally {foreach($p in @($spriteTemp,$gameTemp)){if(Test-Path -LiteralPath $p){Remove-Item -LiteralPath $p -Force}}}
Write-Output "Integrated $(@($m.images).Count) sprite(s); IDs: $(($m.images | ForEach-Object { $_.name + '=' + $_.spriteId }) -join ', '). Backup: $backup"
Write-Output 'Structural import only; assign sprite IDs to AGS resources, compile and visually inspect transparency and scale.'
