[CmdletBinding()]
param([Parameter(Mandatory)][string]$Project,[Parameter(Mandatory)][string]$Stage)
$ErrorActionPreference='Stop'
function Hash([string]$p){ (Get-FileHash -LiteralPath $p -Algorithm SHA256).Hash }
$root=(Resolve-Path -LiteralPath $Project).Path; $stagePath=(Resolve-Path -LiteralPath $Stage).Path
$m=Get-Content -Raw -LiteralPath (Join-Path $stagePath 'object-stage-manifest.json') | ConvertFrom-Json
if($m.version -ne 1 -or $m.room -isnot [int] -or $m.room -lt 1 -or $m.room -gt 999 -or $m.objectName -notmatch '^o[A-Za-z][A-Za-z0-9_]*$'){throw 'Invalid manifest.'}
$roomName='room'+$m.room; $names=@('Game.agf','acsprset.spr',($roomName+'.crm'),($roomName+'.asc'))
foreach($name in $names){ $path=Join-Path $root $name; $property=$m.source.PSObject.Properties[$name]; if(-not $property -or $property.Value -notmatch '^[A-Fa-f0-9]{64}$' -or -not (Test-Path -LiteralPath $path -PathType Leaf) -or (Hash $path) -ne $property.Value){throw "Project changed or missing: $name. Restage; refusing overwrite."} }
$xml=New-Object System.Xml.XmlDocument; $xml.Load((Join-Path $root 'Game.agf')); $guids=$xml.SelectNodes('//GUIDAsString')
if($guids.Count -ne 1 -or $guids[0].InnerText -ne $m.gameGuid){throw 'Wrong game identity.'}
$stagedRoom=Join-Path $stagePath ($roomName+'.crm'); $stagedScript=Join-Path $stagePath ($roomName+'.asc')
if(-not (Test-Path -LiteralPath $stagedRoom -PathType Leaf) -or -not (Test-Path -LiteralPath $stagedScript -PathType Leaf) -or (Hash $stagedRoom) -ne $m.stagedRoomSha256 -or (Hash $stagedScript) -ne $m.stagedScriptSha256){throw 'Staged output missing or changed.'}
if(Get-Process -Name AGSEditor -ErrorAction SilentlyContinue){throw 'Close AGS Editor before applying a room change.'}
$backup=Join-Path (Join-Path $root '.room-object-backups') ([guid]::NewGuid().ToString('N')); New-Item -ItemType Directory -Path $backup -Force | Out-Null
foreach($name in $names){if($name -like '*.crm' -or $name -like '*.asc'){Copy-Item -LiteralPath (Join-Path $root $name) -Destination (Join-Path $backup $name); if((Hash (Join-Path $backup $name)) -ne $m.source.$name){throw 'Backup verification failed.'}}}
$roomTemp=Join-Path $root ('.room-object-'+[guid]::NewGuid().ToString('N')+'.crm.tmp'); $scriptTemp=Join-Path $root ('.room-object-'+[guid]::NewGuid().ToString('N')+'.asc.tmp')
$appliedScript=$false
try {
  Copy-Item -LiteralPath $stagedRoom -Destination $roomTemp; Copy-Item -LiteralPath $stagedScript -Destination $scriptTemp
  foreach($name in $names){if((Hash (Join-Path $root $name)) -ne $m.source.$name){throw "Project changed during integration: $name"}}
  [IO.File]::Replace($scriptTemp,(Join-Path $root ($roomName+'.asc')),(Join-Path $backup 'replaced-script.asc')); $appliedScript=$true
  if((Hash (Join-Path $root ($roomName+'.crm'))) -ne $m.source.($roomName+'.crm')) { throw 'Room changed during integration.' }
  [IO.File]::Replace($roomTemp,(Join-Path $root ($roomName+'.crm')),(Join-Path $backup 'replaced-room.crm'))
} catch {
  if($appliedScript -and (Hash (Join-Path $root ($roomName+'.asc'))) -eq $m.stagedScriptSha256) { Copy-Item -LiteralPath (Join-Path $backup ($roomName+'.asc')) -Destination (Join-Path $root ($roomName+'.asc')) -Force }
  throw "Integration failed. Review project and backups at $backup. $($_.Exception.Message)"
} finally { foreach($temp in @($roomTemp,$scriptTemp)){if(Test-Path -LiteralPath $temp){Remove-Item -LiteralPath $temp -Force}} }
Write-Output "Integrated $($m.objectName) (room $($m.room), object $($m.objectId)); backups: $backup"
Write-Output 'Structural change only. Compile, update translations as requested, inspect appearance and test pickup, visibility, mouse and touch.'
