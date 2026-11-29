[CmdletBinding()]
param(
  [string]$Project = (Get-Location).Path,
  [string]$AgsDirectory = 'C:\Program Files (x86)\Adventure Game Studio 3.6.3'
)
$ErrorActionPreference = 'Stop'
if ([IntPtr]::Size -ne 4) { throw 'Use 32-bit Windows PowerShell; see README.md.' }
$projectPath = (Resolve-Path -LiteralPath $Project).Path
$gamePath = Join-Path $projectPath 'Game.agf'
if (-not (Test-Path -LiteralPath $gamePath -PathType Leaf)) { throw "Missing Game.agf: $gamePath" }
$xml = New-Object System.Xml.XmlDocument
$xml.Load($gamePath)
$problems = 0
$warnings = 0
function Issue([string]$message) { $script:problems++; Write-Output "ERROR: $message" }
function Hint([string]$message) { $script:warnings++; Write-Output "REVIEW: $message" }
function Has-Function([string]$file, [string]$name) {
  if (-not (Test-Path -LiteralPath $file -PathType Leaf)) { return $false }
  $contents = [IO.File]::ReadAllText($file)
  return [regex]::IsMatch($contents, '(?m)^\s*(?:(?:function|void|int|bool|String)\s+)' + [regex]::Escape($name) + '\s*\(')
}
function Check-Event([string]$kind,[string]$owner,$interactions,[string]$defaultScript) {
  if ($null -eq $interactions) { return }
  $module = [string]$interactions.ScriptModule
  if (-not $module) { $module = $defaultScript }
  $modulePath = Join-Path $projectPath $module
  for ($i=0; $i -lt $interactions.ScriptFunctionNames.Count; $i++) {
    $handler = [string]$interactions.ScriptFunctionNames[$i]
    if (-not $handler) { continue }
    $suffix = if ($i -lt $interactions.FunctionSuffixes.Count) { $interactions.FunctionSuffixes[$i] } else { "event $i" }
    Write-Output "  $kind $owner / $suffix -> ${module}:$handler"
    if (-not (Has-Function $modulePath $handler)) { Issue "Handler $handler for $kind $owner not found in $module (static check)." }
    [void]$script:boundHandlers.Add($handler)
  }
}
Write-Output "Project: $projectPath"
$rooms = @($xml.SelectNodes('//Rooms//UnloadedRoom'))
$characters = @($xml.SelectNodes('//Characters//Character'))
$dialogs = @($xml.SelectNodes('//Dialogs//Dialog'))
Write-Output "Registered rooms: $(@($rooms | ForEach-Object { $_.Number }) -join ', ')"
Write-Output "Characters: $(@($characters | ForEach-Object { $_.ScriptName }) -join ', ')"
Write-Output "Dialogs: $(@($dialogs | ForEach-Object { $_.Name }) -join ', ')"
foreach ($character in $characters) {
  $module = [string]$character.Interactions.ScriptModule
  foreach ($evt in @($character.SelectNodes('./Interactions/Event'))) {
    $handler = $evt.InnerText.Trim()
    if (-not $handler) { continue }
    Write-Output "Character $($character.ScriptName) / event $($evt.GetAttribute('Index')) -> ${module}:$handler"
    if (-not (Has-Function (Join-Path $projectPath $module) $handler)) { Issue "Character handler $handler not found in $module (static check)." }
  }
}
$guiHandlers = [System.Collections.Generic.HashSet[string]]::new([StringComparer]::Ordinal)
foreach ($gui in @($xml.SelectNodes('//GUIs//GUIMain'))) {
  $main = $gui.NormalGUI
  if ($null -eq $main) { continue }
  $module = [string]$main.ScriptModule
  $handler = [string]$main.OnClick
  if ($main.Clickable -eq 'False' -and $main.Visible -eq 'False') { Write-Output "INACTIVE initially: GUI $($main.Name) (may be enabled by script; retain intentional ID-preserving stubs)." }
  if ($handler) {
    [void]$guiHandlers.Add($handler)
    Write-Output "GUI $($main.Name) -> ${module}:$handler (clickable=$($main.Clickable), visible=$($main.Visible), size=$($main.Width)x$($main.Height))"
    if (-not (Has-Function (Join-Path $projectPath $module) $handler)) { Issue "GUI handler $handler not found in $module (static check)." }
    if ($main.Clickable -eq 'True' -and [int]$main.Width -ge 640 -and [int]$main.Height -ge 320) { Hint "Large clickable GUI $($main.Name) routes to $handler; inspect whether it intercepts room input. A close-up or menu may be intentional." }
    if ($main.Clickable -eq 'False' -or $main.Visible -eq 'False') { Hint "GUI $($main.Name) has an OnClick but is initially hidden or not clickable; scripts may enable it later." }
  }
  foreach ($control in @($gui.SelectNodes('./Controls/*'))) {
    $click = [string]$control.OnClick
    if ($control.LocalName -eq 'GUIButton' -and $control.Clickable -eq 'False' -and $control.Visible -eq 'False' -and -not $click) {
      Write-Output "  INACTIVE initially: control $($control.Name), no OnClick (may be used dynamically or preserve IDs)."
    }
    if ($click) {
      [void]$guiHandlers.Add($click)
      Write-Output "  Control $($control.Name) -> ${module}:$click"
      if (-not (Has-Function (Join-Path $projectPath $module) $click)) { Issue "Control handler $click not found in $module (static check)." }
      if ($control.Clickable -eq 'False' -or $control.Enabled -eq 'False') { Hint "Control $($control.Name) has a callback but starts disabled or unclickable; scripts may enable it later." }
    }
  }
}
$globalScript = Join-Path $projectPath 'GlobalScript.asc'
if (Test-Path -LiteralPath $globalScript -PathType Leaf) {
  $globalText = [IO.File]::ReadAllText($globalScript)
  foreach ($match in [regex]::Matches($globalText,'(?m)^\s*function\s+([A-Za-z_][A-Za-z0-9_]*_Click)\s*\(')) {
    $name = $match.Groups[1].Value
    if (-not $guiHandlers.Contains($name)) { Hint "GlobalScript.asc defines $name but no GUI/control OnClick has that name; inspect for indirect calls or obsolete routing." }
  }
}
$nativePath = Join-Path $AgsDirectory 'AGS.Native.dll'
$typesPath = Join-Path $AgsDirectory 'AGS.Types.dll'
if (-not (Test-Path -LiteralPath $nativePath) -or -not (Test-Path -LiteralPath $typesPath)) { throw 'AGS native libraries not found; pass -AgsDirectory.' }
[Reflection.Assembly]::LoadFrom($typesPath) | Out-Null
[Reflection.Assembly]::LoadFrom($nativePath) | Out-Null
$oldDirectory = [Environment]::CurrentDirectory
$native = $null
try {
  [Environment]::CurrentDirectory = $projectPath
  $native = New-Object AGS.Native.NativeMethods '3.6.3.17'
  $native.Initialize()
  foreach ($entry in $rooms) {
    $id = [int]$entry.Number
    $roomFile = Join-Path $projectPath "room$id.crm"
    $scriptFile = "room$id.asc"
    if (-not (Test-Path -LiteralPath $roomFile -PathType Leaf)) { Issue "Registered room $id is missing $roomFile"; continue }
    if (-not (Test-Path -LiteralPath (Join-Path $projectPath $scriptFile) -PathType Leaf)) { Issue "Registered room $id is missing $scriptFile"; continue }
    $descriptionNode = $entry.SelectSingleNode('./Description')
    $roomDescription = if ($descriptionNode) { $descriptionNode.InnerText } else { '' }
    Write-Output "Room $id ($roomDescription) configured events:"
    $script:boundHandlers = [System.Collections.Generic.HashSet[string]]::new([StringComparer]::Ordinal)
    $room = $null
    try {
      $room = $native.LoadRoomForEditing((New-Object AGS.Types.UnloadedRoom $id),[Text.Encoding]::UTF8)
      Check-Event 'Room' "$id" $room.Interactions $scriptFile
      foreach ($hotspot in $room.Hotspots) { Check-Event 'Hotspot' "$($hotspot.ID) $($hotspot.Name)" $hotspot.Interactions $scriptFile }
      foreach ($object in $room.Objects) { Check-Event 'Object' "$($object.ID) $($object.Name)" $object.Interactions $scriptFile }
      foreach ($region in $room.Regions) { Check-Event 'Region' "$($region.ID)" $region.Interactions $scriptFile }
      $roomScript = [IO.File]::ReadAllText((Join-Path $projectPath $scriptFile))
      foreach ($match in [regex]::Matches($roomScript,'(?m)^\s*function\s+([A-Za-z_][A-Za-z0-9_]*_AnyClick)\s*\(')) {
        $name = $match.Groups[1].Value
        if (-not $script:boundHandlers.Contains($name)) { Hint "$scriptFile defines $name without a matching room hotspot/object/region binding; it may be unused or called indirectly." }
      }
    } catch { Issue "Unable to inspect room $id`: $($_.Exception.Message)" }
    finally { if ($room) { $native.UnloadRoom($room) } }
  }
} finally { if ($native) { $native.Shutdown() }; [Environment]::CurrentDirectory = $oldDirectory }
Write-Output "Audit complete: $problems errors, $warnings review items. Static findings do not establish runtime behavior or prove absence of stale resources."
if ($problems) { exit 1 }
