[CmdletBinding()]
param(
  [Parameter(Mandatory)][string]$Project,
  [Parameter(Mandatory)][string]$Spec,
  [Parameter(Mandatory)][string]$OutputDirectory,
  [string]$AgsDirectory = 'C:\Program Files (x86)\Adventure Game Studio 3.6.3'
)
$ErrorActionPreference = 'Stop'
function Check-Rect($rect, $width, $height, $label) {
  foreach ($key in @('x1','y1','x2','y2')) { if ($rect.$key -isnot [int]) { throw "$label requires integer $key." } }
  if ($rect.x1 -lt 0 -or $rect.y1 -lt 0 -or $rect.x2 -ge $width -or $rect.y2 -ge $height -or $rect.x1 -gt $rect.x2 -or $rect.y1 -gt $rect.y2) { throw "$label rectangle is out of bounds or inverted." }
}
function Escape-AGS([string]$value) {
  if ($value -match '[\r\n\x00-\x1f]') { throw 'Interaction text must be a single line without control characters.' }
  return $value.Replace('\','\\').Replace('"','\"').Replace('%','%%')
}
if ([IntPtr]::Size -ne 4) { throw 'Run with 32-bit Windows PowerShell (see README).' }
$projectPath = (Resolve-Path -LiteralPath $Project).Path
$specPath = (Resolve-Path -LiteralPath $Spec).Path
$s = Get-Content -Raw -LiteralPath $specPath | ConvertFrom-Json
if ($s.number -isnot [int] -or $s.number -lt 1 -or $s.number -gt 999) { throw 'number must be an integer from 1 to 999.' }
if (-not $s.background -or -not $s.description) { throw 'background and description are required.' }
$imagePath = $s.background
if (-not [IO.Path]::IsPathRooted($imagePath)) { $imagePath = Join-Path (Split-Path $specPath -Parent) $imagePath }
$imagePath = (Resolve-Path -LiteralPath $imagePath).Path
$gamePath = Join-Path $projectPath 'Game.agf'
$sprites = Join-Path $projectPath 'acsprset.spr'
foreach ($item in @($gamePath,$sprites)) { if (-not (Test-Path -LiteralPath $item -PathType Leaf)) { throw "Missing file: $item" } }
$roomName = 'room{0}' -f $s.number
foreach ($suffix in @('.crm','.asc')) { if (Test-Path -LiteralPath (Join-Path $projectPath ($roomName + $suffix))) { throw "Room file already exists: $roomName$suffix" } }
if (Test-Path -LiteralPath $OutputDirectory) { throw 'Output directory already exists; choose a new directory.' }
$xml = New-Object System.Xml.XmlDocument
$xml.PreserveWhitespace = $true
$sourceHash = (Get-FileHash -LiteralPath $gamePath -Algorithm SHA256).Hash
$xml.Load($gamePath)
if ((Get-FileHash -LiteralPath $gamePath -Algorithm SHA256).Hash -ne $sourceHash) { throw 'Source Game.agf changed while reading; retry staging.' }
$guidNodes = $xml.SelectNodes('//GUIDAsString')
if ($guidNodes.Count -ne 1 -or -not [guid]::TryParse($guidNodes[0].InnerText, [ref]([guid]::Empty))) { throw 'Project must have exactly one valid game GUID.' }
$gameGuid = $guidNodes[0].InnerText
$folder = $xml.SelectSingleNode('//Rooms/UnloadedRoomFolder/UnloadedRooms')
if (-not $folder) { throw 'Cannot locate the main AGS room list.' }
foreach ($entry in $xml.SelectNodes('//Rooms//UnloadedRoom/Number')) { if ([int]$entry.InnerText -eq $s.number) { throw "Room number $($s.number) is already registered." } }
$room = $xml.CreateElement('UnloadedRoom')
$description = $xml.CreateElement('Description'); $description.InnerText = [string]$s.description; [void]$room.AppendChild($description)
$number = $xml.CreateElement('Number'); $number.InnerText = [string]$s.number; [void]$room.AppendChild($number)
[void]$folder.AppendChild($room)
Add-Type -AssemblyName System.Drawing
$bitmap = New-Object System.Drawing.Bitmap $imagePath
try {
  if ($bitmap.Width -lt 1 -or $bitmap.Height -lt 1) { throw 'Invalid image dimensions.' }
  $areas = @($s.walkableAreas)
  if (-not $s.walkableAreas) { $areas = @() }
  if ($s.walkable) { $areas += [pscustomobject]@{ id = 1; rectangles = @($s.walkable) } }
  $hotspots = @($s.hotspots)
  if (-not $s.hotspots) { $hotspots = @() }
  $ids = @{}; $names = @{}; $occupied = @()
  foreach ($area in $areas) {
    if ($area.id -isnot [int] -or $area.id -lt 1 -or $area.id -gt 15 -or $ids.ContainsKey([string]$area.id)) { throw 'Walkable area IDs must be unique integers from 1 to 15.' }
    $ids[[string]$area.id] = $true
    if (-not $area.rectangles -or @($area.rectangles).Count -eq 0) { throw 'A walkable area needs rectangles.' }
    foreach ($rect in $area.rectangles) { Check-Rect $rect $bitmap.Width $bitmap.Height 'Walkable area' }
    if ($null -ne $area.minScale -or $null -ne $area.maxScale) {
      if ($area.minScale -isnot [int] -or $area.maxScale -isnot [int] -or $area.minScale -lt 5 -or $area.maxScale -gt 200 -or $area.minScale -gt $area.maxScale) { throw 'Scaling needs integer minScale and maxScale between 5 and 200.' }
    }
  }
  $ids = @{}
  foreach ($h in $hotspots) {
    if ($h.id -isnot [int] -or $h.id -lt 1 -or $h.id -gt 49 -or $ids.ContainsKey([string]$h.id)) { throw 'Hotspot IDs must be unique integers from 1 to 49.' }
    if ($h.name -notmatch '^h[A-Za-z0-9_]+$' -or $names.ContainsKey([string]$h.name)) { throw 'Hotspot names must be unique AGS identifiers starting with h.' }
    if (-not $h.description -or -not $h.rectangles) { throw 'Each hotspot needs a description and at least one rectangle.' }
    $ids[[string]$h.id] = $true; $names[[string]$h.name] = $true
    foreach ($rect in $h.rectangles) {
      Check-Rect $rect $bitmap.Width $bitmap.Height 'Hotspot'
      foreach ($prev in $occupied) { if ($prev.id -ne $h.id -and $rect.x1 -le $prev.rect.x2 -and $rect.x2 -ge $prev.rect.x1 -and $rect.y1 -le $prev.rect.y2 -and $rect.y2 -ge $prev.rect.y1) { throw 'Hotspot rectangles overlap.' } }
      $occupied += @{ id = $h.id; rect = $rect }
    }
    if ($h.walkTo -and ($h.walkTo.x -isnot [int] -or $h.walkTo.y -isnot [int] -or $h.walkTo.x -lt 0 -or $h.walkTo.x -ge $bitmap.Width -or $h.walkTo.y -lt 0 -or $h.walkTo.y -ge $bitmap.Height)) { throw 'walkTo requires coordinates inside the room.' }
    if ($h.interactions) {
      foreach ($property in $h.interactions.PSObject.Properties) {
        if ($property.Name -notin @('look','use','talk')) { throw "Unsupported interaction: $($property.Name)" }
        $action = $property.Value
        if (($null -ne $action.say) -eq ($null -ne $action.room)) { throw 'Each interaction needs exactly one of say or room.' }
        if ($null -ne $action.say) { if (-not ($action.say -is [string]) -or -not $action.say.Trim()) { throw 'say must be nonempty text.' }; [void](Escape-AGS $action.say) }
        if ($null -ne $action.room) { if ($action.room -isnot [int] -or $action.room -lt 1 -or $action.room -gt 999 -or $action.x -isnot [int] -or $action.y -isnot [int] -or $action.x -lt 0 -or $action.y -lt 0) { throw 'A room exit needs a positive room number and nonnegative integer x and y.' } }
      }
    }
  }
  $output = [IO.Path]::GetFullPath($OutputDirectory)
  New-Item -ItemType Directory -Path $output | Out-Null
  Copy-Item -LiteralPath $gamePath -Destination (Join-Path $output 'Game.agf')
  Copy-Item -LiteralPath $sprites -Destination (Join-Path $output 'acsprset.spr')
  $xml.Save((Join-Path $output 'Game.agf'))
  [Reflection.Assembly]::LoadFrom((Join-Path $AgsDirectory 'AGS.Types.dll')) | Out-Null
  [Reflection.Assembly]::LoadFrom((Join-Path $AgsDirectory 'AGS.Native.dll')) | Out-Null
  Push-Location $output
  try {
    [Environment]::CurrentDirectory = $output
    $native = New-Object AGS.Native.NativeMethods '3.6.3.17'
    $native.Initialize()
    $blank = New-Object AGS.Types.Room ([int]$s.number)
    $blank.Width=$bitmap.Width; $blank.Height=$bitmap.Height
    $blank.LeftEdgeX=0; $blank.RightEdgeX=$bitmap.Width-1; $blank.TopEdgeY=0; $blank.BottomEdgeY=$bitmap.Height-1
    $native.SaveDefaultRoomFile($blank)
    $r = $native.LoadRoomForEditing((New-Object AGS.Types.UnloadedRoom ([int]$s.number)),[Text.Encoding]::UTF8)
    try {
      $r.Width=$bitmap.Width; $r.Height=$bitmap.Height
      $r.LeftEdgeX=0; $r.RightEdgeX=$bitmap.Width-1; $r.TopEdgeY=0; $r.BottomEdgeY=$bitmap.Height-1
      $native.ImportBackground($r,0,$bitmap,$false,$false)
      $native.AdjustRoomMaskResolution($r)
      foreach ($area in $areas) {
        foreach ($rect in $area.rectangles) { $native.DrawFilledRectOntoMask($r,[AGS.Types.RoomAreaMaskType]::WalkableAreas,$rect.x1,$rect.y1,$rect.x2,$rect.y2,$area.id) }
        if ($null -ne $area.minScale) { $r.WalkableAreas[$area.id].UseContinuousScaling = $true; $r.WalkableAreas[$area.id].MinScalingLevel = $area.minScale; $r.WalkableAreas[$area.id].MaxScalingLevel = $area.maxScale }
      }
      $scriptLines = @('// Generated room interactions. Text remains eligible for AGS translations.')
      foreach ($h in $hotspots) {
        $nativeHotspot = $r.Hotspots[$h.id]
        $nativeHotspot.Name = $h.name; $nativeHotspot.Description = $h.description
        if ($h.walkTo) { $nativeHotspot.WalkToPoint = New-Object System.Drawing.Point $h.walkTo.x,$h.walkTo.y }
        foreach ($rect in $h.rectangles) { $native.DrawFilledRectOntoMask($r,[AGS.Types.RoomAreaMaskType]::Hotspots,$rect.x1,$rect.y1,$rect.x2,$rect.y2,$h.id) }
        if ($h.interactions -and $h.interactions.PSObject.Properties.Count -gt 0) {
          $functionName = $h.name + '_AnyClick'
          $nativeHotspot.Interactions.ScriptFunctionNames[5] = $functionName
          $scriptLines += "function $functionName(Hotspot *theHotspot, CursorMode mode) {"
          foreach ($key in @('look','use','talk')) {
            $action = $h.interactions.$key
            if ($null -eq $action) { continue }
            $verb = @{ look='eGA_LookAt'; use='eGA_Use'; talk='eGA_TalkTo' }[$key]
            $scriptLines += "  if (Verbs.UsedAction($verb)) {"
            if ($null -ne $action.say) { $scriptLines += ('    Display("' + (Escape-AGS $action.say) + '");') }
            else { $scriptLines += ('    player.ChangeRoom({0}, {1}, {2});' -f $action.room, $action.x, $action.y) }
            $scriptLines += '  }'
          }
          $scriptLines += '}'
        }
      }
      $native.SaveRoomFile($r)
    } finally { $native.UnloadRoom($r) }
    [IO.File]::WriteAllText((Join-Path $output ($roomName + '.asc')), ($scriptLines -join "`r`n") + "`r`n", [Text.UTF8Encoding]::new($false))
  } finally { if ($native) { $native.Shutdown() }; Pop-Location; [Environment]::CurrentDirectory = (Get-Location).Path }
} finally { $bitmap.Dispose() }
Remove-Item -LiteralPath (Join-Path $output 'acsprset.spr') -Force
[ordered]@{
  version = 1
  roomNumber = [int]$s.number
  gameUniqueId = $gameGuid
  sourceGameSha256 = $sourceHash
  stagedGameSha256 = (Get-FileHash -LiteralPath (Join-Path $output 'Game.agf') -Algorithm SHA256).Hash
  roomCrmSha256 = (Get-FileHash -LiteralPath (Join-Path $output ($roomName + '.crm')) -Algorithm SHA256).Hash
  roomAscSha256 = (Get-FileHash -LiteralPath (Join-Path $output ($roomName + '.asc')) -Algorithm SHA256).Hash
} | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $output 'stage-manifest.json') -Encoding UTF8
if ((Get-FileHash -LiteralPath $gamePath -Algorithm SHA256).Hash -ne $sourceHash) { throw 'Source Game.agf changed while staging; discard the stage and retry.' }
Write-Output "Created staged $roomName and updated Game.agf in $output. Original project unchanged; review and integrate as documented."
