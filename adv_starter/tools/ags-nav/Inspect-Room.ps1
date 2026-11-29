[CmdletBinding()]
param(
  [Parameter(Mandatory)][string]$Project,
  [Parameter(Mandatory)][ValidateRange(1,999)][int]$Room,
  [string]$Name,
  [string]$AgsDirectory = 'C:\Program Files (x86)\Adventure Game Studio 3.6.3'
)
$ErrorActionPreference = 'Stop'
if ([IntPtr]::Size -ne 4) { throw 'Run with 32-bit Windows PowerShell.' }
$projectPath = (Resolve-Path -LiteralPath $Project).Path
$roomFile = "room$Room.crm"
foreach ($file in @('Game.agf','acsprset.spr',$roomFile)) {
  if (-not (Test-Path -LiteralPath (Join-Path $projectPath $file) -PathType Leaf)) { throw "Missing $file in $projectPath" }
}
$originalDirectory = [Environment]::CurrentDirectory
$scratch = Join-Path ([IO.Path]::GetTempPath()) ('ags-room-read-' + [guid]::NewGuid().ToString('N'))
$native = $null; $loadedRoom = $null
function Get-Handlers($interactions) {
  $result = @()
  if ($null -ne $interactions) {
    for ($i = 0; $i -lt $interactions.ScriptFunctionNames.Count; $i++) {
      $name = $interactions.ScriptFunctionNames[$i]
      if ($name) { $result += [ordered]@{ slot=$i; function=$name } }
    }
  }
  return ,$result
}
try {
  New-Item -ItemType Directory -Path $scratch | Out-Null
  foreach ($file in @('Game.agf','acsprset.spr',$roomFile)) { Copy-Item -LiteralPath (Join-Path $projectPath $file) -Destination $scratch }
  [Reflection.Assembly]::LoadFrom((Join-Path $AgsDirectory 'AGS.Types.dll')) | Out-Null
  [Reflection.Assembly]::LoadFrom((Join-Path $AgsDirectory 'AGS.Native.dll')) | Out-Null
  [Environment]::CurrentDirectory = $scratch
  $native = New-Object AGS.Native.NativeMethods '3.6.3.17'
  $native.Initialize()
  $loadedRoom = $native.LoadRoomForEditing((New-Object AGS.Types.UnloadedRoom $Room),[Text.Encoding]::UTF8)
  $hotspots = @($loadedRoom.Hotspots | Where-Object { $_.Description -or ($_.Name -and $_.Name -notmatch '^hHotspot\d+$') -or @($_.Interactions.ScriptFunctionNames | Where-Object { $_ }).Count -gt 0 } | ForEach-Object {
    [ordered]@{ id=$_.ID; name=$_.Name; description=$_.Description; walkTo=@{ x=$_.WalkToPoint.X; y=$_.WalkToPoint.Y }; eventHandlers=(Get-Handlers $_.Interactions) }
  })
  $objects = @($loadedRoom.Objects | ForEach-Object {
    [ordered]@{ id=$_.ID; name=$_.Name; description=$_.Description; x=$_.StartX; y=$_.StartY; sprite=$_.Image; eventHandlers=(Get-Handlers $_.Interactions) }
  })
  if ($Name) {
    $hotspots = @($hotspots | Where-Object { $_.name -eq $Name })
    $objects = @($objects | Where-Object { $_.name -eq $Name })
    if ($hotspots.Count + $objects.Count -eq 0) { throw "No hotspot or object named $Name in room $Room." }
  }
  [ordered]@{ project=$projectPath; room=$Room; script="room$Room.asc"; width=$loadedRoom.Width; height=$loadedRoom.Height; hotspots=$hotspots; objects=$objects; note='Slots are native AGS event indices; this report does not inspect mask geometry or establish runtime reachability.' } | ConvertTo-Json -Depth 8
} finally {
  if ($loadedRoom -and $native) { $native.UnloadRoom($loadedRoom) }
  if ($native) { $native.Shutdown() }
  [Environment]::CurrentDirectory = $originalDirectory
  if (Test-Path -LiteralPath $scratch) {
    $resolvedScratch = (Resolve-Path -LiteralPath $scratch).Path
    $tempRoot = [IO.Path]::GetFullPath([IO.Path]::GetTempPath()).TrimEnd([IO.Path]::DirectorySeparatorChar) + [IO.Path]::DirectorySeparatorChar
    if (-not $resolvedScratch.StartsWith($tempRoot, [StringComparison]::OrdinalIgnoreCase) -or -not (Split-Path $resolvedScratch -Leaf).StartsWith('ags-room-read-')) { throw "Refusing cleanup outside expected temporary folder: $resolvedScratch" }
    Remove-Item -LiteralPath $resolvedScratch -Recurse -Force
  }
}
