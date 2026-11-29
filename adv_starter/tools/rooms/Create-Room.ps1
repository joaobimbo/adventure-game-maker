[CmdletBinding()]
param(
  [Parameter(Mandatory)][string]$Project,
  [Parameter(Mandatory)][string]$Spec,
  [Parameter(Mandatory)][string]$OutputDirectory,
  [string]$AgsDirectory = 'C:\Program Files (x86)\Adventure Game Studio 3.6.3'
)
$ErrorActionPreference = 'Stop'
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
$xml.Load($gamePath)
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
      if ($s.walkable) {
        $w=$s.walkable
        if ($w.x1 -lt 0 -or $w.y1 -lt 0 -or $w.x2 -ge $bitmap.Width -or $w.y2 -ge $bitmap.Height -or $w.x1 -gt $w.x2 -or $w.y1 -gt $w.y2) { throw 'Walkable rectangle must be within image bounds.' }
        $native.DrawFilledRectOntoMask($r,[AGS.Types.RoomAreaMaskType]::WalkableAreas,[int]$w.x1,[int]$w.y1,[int]$w.x2,[int]$w.y2,1)
      }
      $native.SaveRoomFile($r)
    } finally { $native.UnloadRoom($r) }
    Set-Content -LiteralPath (Join-Path $output ($roomName + '.asc')) -Value '// New room. Add game-specific events here.' -Encoding ASCII
  } finally { if ($native) { $native.Shutdown() }; Pop-Location; [Environment]::CurrentDirectory = (Get-Location).Path }
} finally { $bitmap.Dispose() }
Remove-Item -LiteralPath (Join-Path $output 'acsprset.spr') -Force
Write-Output "Created staged $roomName and updated Game.agf in $output. Original project unchanged; review and integrate as documented."
