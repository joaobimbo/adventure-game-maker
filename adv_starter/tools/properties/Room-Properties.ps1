[CmdletBinding()]
param(
  [Parameter(Mandatory)][ValidateSet('list','stage','apply')][string]$Action,
  [Parameter(Mandatory)][string]$Project,
  [ValidateRange(1,999)][int]$Room,
  [ValidateSet('room','hotspot','object')][string]$Kind = 'room',
  [string]$Name,
  [string]$Query = '',
  [string]$Property,
  [string]$Value,
  [string]$Stage,
  [switch]$AllowOtherEditor,
  [string]$AgsDirectory = 'C:\Program Files (x86)\Adventure Game Studio 3.6.3'
)
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path -LiteralPath $Project).Path
function Hash($path) { (Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash }
if ($Action -eq 'apply') {
  if (-not $Stage) { throw 'apply requires -Stage.' }
  $stagePath = (Resolve-Path -LiteralPath $Stage).Path
  $m = Get-Content -Raw -LiteralPath (Join-Path $stagePath 'room-property-manifest.json') | ConvertFrom-Json
  if ($m.version -ne 1 -or $m.room -isnot [int] -or $m.room -lt 1 -or $m.room -gt 999) { throw 'Invalid stage manifest.' }
  $roomFile = "room$($m.room).crm"
  $paths = @('Game.agf','acsprset.spr',$roomFile)
  foreach ($fileName in $paths) {
    $entry = $m.source.PSObject.Properties[$fileName]
    if (-not $entry -or $entry.Value -notmatch '^[A-Fa-f0-9]{64}$' -or (Hash (Join-Path $root $fileName)) -ne $entry.Value) { throw "Changed or missing $fileName; restage." }
  }
  $stagedRoom = Join-Path $stagePath $roomFile
  if ((Hash $stagedRoom) -ne $m.stagedRoomSha256) { throw 'Staged room was changed.' }
  if ((Get-Process -Name AGSEditor -ErrorAction SilentlyContinue) -and -not $AllowOtherEditor) { throw 'AGS Editor is open. Close it, or use -AllowOtherEditor only after confirming it is editing a different worktree.' }
  $backupDir = Join-Path (Join-Path $root '.room-property-backups') ([guid]::NewGuid().ToString('N'))
  New-Item -ItemType Directory -Path $backupDir -Force | Out-Null
  $temp = Join-Path $root ('.room-property-' + [guid]::NewGuid().ToString('N') + '.tmp')
  try {
    Copy-Item -LiteralPath $stagedRoom -Destination $temp
    foreach ($fileName in $paths) { if ((Hash (Join-Path $root $fileName)) -ne $m.source.$fileName) { throw "Project changed during apply: $fileName" } }
    [IO.File]::Replace($temp, (Join-Path $root $roomFile), (Join-Path $backupDir $roomFile))
  } finally { if (Test-Path -LiteralPath $temp) { Remove-Item -LiteralPath $temp -Force } }
  Write-Output "Applied $($m.kind) $($m.name) property $($m.property); backup: $backupDir. Compile and test in game."
  exit 0
}
if ([IntPtr]::Size -ne 4) { throw 'list/stage require 32-bit Windows PowerShell and AGS 3.6.3.' }
if ($Room -lt 1) { throw 'list/stage require -Room.' }
if ($Kind -ne 'room' -and -not $Name) { throw 'hotspot/object require -Name.' }
if ($Action -eq 'stage' -and (-not $Stage -or -not $Property -or -not $PSBoundParameters.ContainsKey('Value'))) { throw 'stage requires -Stage, -Property and -Value.' }
if ($Action -eq 'stage' -and (Test-Path -LiteralPath $Stage)) { throw 'Stage directory already exists.' }
$roomFile = "room$Room.crm"
$paths = @('Game.agf','acsprset.spr',$roomFile)
$hashes = @{}
foreach ($fileName in $paths) { $hashes[$fileName] = Hash (Join-Path $root $fileName) }
$scratch = if ($Action -eq 'stage') { [IO.Path]::GetFullPath($Stage) } else { Join-Path ([IO.Path]::GetTempPath()) ('ags-properties-' + [guid]::NewGuid().ToString('N')) }
$old = [Environment]::CurrentDirectory; $native = $null; $loaded = $null
try {
  New-Item -ItemType Directory -Path $scratch | Out-Null
  foreach ($fileName in $paths) { Copy-Item -LiteralPath (Join-Path $root $fileName) -Destination $scratch }
  [Reflection.Assembly]::LoadFrom((Join-Path $AgsDirectory 'AGS.Types.dll')) | Out-Null
  [Reflection.Assembly]::LoadFrom((Join-Path $AgsDirectory 'AGS.Native.dll')) | Out-Null
  [Environment]::CurrentDirectory = $scratch
  $native = [AGS.Native.NativeMethods]::new('3.6.3.17'); $native.Initialize()
  $loaded = $native.LoadRoomForEditing([AGS.Types.UnloadedRoom]::new($Room), [Text.Encoding]::UTF8)
  if ($Kind -eq 'room') { $resource = $loaded }
  elseif ($Kind -eq 'hotspot') { $matches = @($loaded.Hotspots | Where-Object { $_.Name -eq $Name }) }
  else { $matches = @($loaded.Objects | Where-Object { $_.Name -eq $Name }) }
  if ($Kind -ne 'room') { if ($matches.Count -ne 1) { throw "Expected one $Kind named $Name; found $($matches.Count)." }; $resource = $matches[0] }
  if ($Action -eq 'list') {
    $properties = @($resource.GetType().GetProperties() | Where-Object { $_.Name -like "*$Query*" -and $_.GetIndexParameters().Count -eq 0 })
    foreach ($p in ($properties | Select-Object -First 40)) {
      $type = $p.PropertyType
      if ($type.IsPrimitive -or $type.IsEnum -or $type -eq [string]) { $display = [string]$p.GetValue($resource,$null) } else { $display = '<complex>' }
      Write-Output ("{0} = {1} (type={2}; writable={3})" -f $p.Name,$display,$type.Name,$p.CanWrite)
    }
    if ($properties.Count -gt 40) { Write-Output "Showing 40 of $($properties.Count); use -Query to narrow." }
  } else {
    if ($Property -in @('ID','Name','ScriptName','Interactions','Properties','Width','Height','Image')) { throw 'Identity, sprite references, event bindings and room dimensions require their dedicated tools.' }
    $p = $resource.GetType().GetProperty($Property)
    if (-not $p -or -not $p.CanWrite -or $p.GetIndexParameters().Count -ne 0) { throw 'Unknown or read-only property.' }
    $type = $p.PropertyType
    if ($type -eq [bool]) { $parsed = [bool]::Parse($Value) }
    elseif ($type -eq [int]) { $parsed = [int]::Parse($Value, [Globalization.CultureInfo]::InvariantCulture) }
    elseif ($type -eq [string]) { $parsed = $Value }
    elseif ($type.IsEnum) { $parsed = [Enum]::Parse($type, $Value, $true); if (-not [Enum]::IsDefined($type,$parsed)) { throw 'Unknown enum value.' } }
    else { throw "Unsupported property type $($type.Name); use the AGS editor." }
    $before = [string]$p.GetValue($resource,$null); $p.SetValue($resource,$parsed,$null)
    $native.SaveRoomFile($loaded)
    foreach ($fileName in $paths) { if ((Hash (Join-Path $root $fileName)) -ne $hashes[$fileName]) { throw 'Project changed during staging; discard stage.' } }
    [ordered]@{ version=1; room=$Room; kind=$Kind; name=$Name; property=$Property; before=$before; after=[string]$p.GetValue($resource,$null); source=$hashes; stagedRoomSha256=(Hash (Join-Path $scratch $roomFile)) } | ConvertTo-Json -Depth 4 | Set-Content -LiteralPath (Join-Path $scratch 'room-property-manifest.json') -Encoding UTF8
    Write-Output "Staged $Kind $Name $Property from '$before' to '$($p.GetValue($resource,$null))'. Review and apply separately; runtime overrides may supersede it."
  }
} finally {
  if ($loaded -and $native) { $native.UnloadRoom($loaded) }
  if ($native) { $native.Shutdown() }
  [Environment]::CurrentDirectory = $old
  if ($Action -eq 'list' -and (Test-Path -LiteralPath $scratch)) {
    $resolved = (Resolve-Path -LiteralPath $scratch).Path
    $prefix = [IO.Path]::GetFullPath([IO.Path]::GetTempPath()).TrimEnd([IO.Path]::DirectorySeparatorChar) + [IO.Path]::DirectorySeparatorChar
    if (-not $resolved.StartsWith($prefix,[StringComparison]::OrdinalIgnoreCase) -or -not (Split-Path $resolved -Leaf).StartsWith('ags-properties-')) { throw 'Refusing unsafe cleanup.' }
    Remove-Item -LiteralPath $resolved -Recurse -Force
  }
}
