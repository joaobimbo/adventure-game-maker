[CmdletBinding()]
param(
  [Parameter(Mandatory)][string]$Project,
  [Parameter(Mandatory)][string]$Stage,
  [string]$ExpectedProjectSha256
)
$ErrorActionPreference = 'Stop'
function Hash([string]$path) { return (Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash }
function Read-Xml([string]$path) {
  $doc = New-Object System.Xml.XmlDocument
  $doc.PreserveWhitespace = $true
  $doc.Load($path)
  return ,$doc
}
$projectPath = (Resolve-Path -LiteralPath $Project).Path
$stagePath = (Resolve-Path -LiteralPath $Stage).Path
$gamePath = Join-Path $projectPath 'Game.agf'
$stageGame = Join-Path $stagePath 'Game.agf'
$manifestPath = Join-Path $stagePath 'stage-manifest.json'
foreach ($file in @($gamePath, $stageGame, $manifestPath)) {
  if (-not (Test-Path -LiteralPath $file -PathType Leaf)) { throw "Required file missing: $file" }
}
$m = Get-Content -Raw -LiteralPath $manifestPath | ConvertFrom-Json
if ($m.version -ne 1 -or $m.roomNumber -isnot [int] -or $m.roomNumber -lt 1 -or $m.roomNumber -gt 999 -or -not $m.gameUniqueId) { throw 'Invalid stage manifest.' }
foreach ($field in @('sourceGameSha256','roomCrmSha256','roomAscSha256','stagedGameSha256')) {
  if ($m.$field -notmatch '^[a-fA-F0-9]{64}$') { throw "Invalid manifest hash: $field" }
}
$roomName = 'room{0}' -f $m.roomNumber
$stageCrm = Join-Path $stagePath ($roomName + '.crm')
$stageAsc = Join-Path $stagePath ($roomName + '.asc')
$destCrm = Join-Path $projectPath ($roomName + '.crm')
$destAsc = Join-Path $projectPath ($roomName + '.asc')
foreach ($file in @($stageCrm,$stageAsc)) { if (-not (Test-Path -LiteralPath $file -PathType Leaf)) { throw "Required file missing: $file" } }
if ((Hash $stageCrm) -ne $m.roomCrmSha256 -or (Hash $stageAsc) -ne $m.roomAscSha256 -or (Hash $stageGame) -ne $m.stagedGameSha256) { throw 'Staged files changed since the manifest was created; regenerate the staged room.' }
if ((Test-Path -LiteralPath $destCrm) -or (Test-Path -LiteralPath $destAsc)) { throw "Refusing to overwrite existing $roomName files." }
$currentHash = Hash $gamePath
if ($ExpectedProjectSha256) {
  if ($ExpectedProjectSha256 -notmatch '^[a-fA-F0-9]{64}$' -or $ExpectedProjectSha256 -ne $currentHash) { throw 'Expected project hash does not match the current Game.agf.' }
} elseif ($currentHash -ne $m.sourceGameSha256) {
  throw 'Game.agf changed since staging. Review its changes and room dependencies; to integrate the reviewed current project, pass its current SHA256 with -ExpectedProjectSha256.'
}
$live = Read-Xml $gamePath
$staged = Read-Xml $stageGame
$liveGuid = $live.SelectSingleNode('/AGSEditorDocument/Game/Settings/GUIDAsString')
$stageGuid = $staged.SelectSingleNode('/AGSEditorDocument/Game/Settings/GUIDAsString')
if (-not $liveGuid -or -not $stageGuid -or $liveGuid.InnerText -ne $m.gameUniqueId -or $stageGuid.InnerText -ne $m.gameUniqueId) { throw 'Stage and current project game IDs do not match.' }
$target = $live.SelectSingleNode('/AGSEditorDocument/Game/Rooms/UnloadedRoomFolder/UnloadedRooms')
if (-not $target) { throw 'Cannot find the main room list in the current project.' }
$existing = @($live.SelectNodes('//Rooms//UnloadedRoom/Number') | Where-Object { $_.InnerText -eq [string]$m.roomNumber })
if ($existing.Count -ne 0) { throw "Room $($m.roomNumber) is already registered." }
$registration = @($staged.SelectNodes('//Rooms//UnloadedRoom') | Where-Object { $_.SelectSingleNode('Number').InnerText -eq [string]$m.roomNumber })
if ($registration.Count -ne 1) { throw 'Staged Game.agf must contain exactly one registration for the room.' }
[void]$target.AppendChild($live.ImportNode($registration[0], $true))
$backupRoot = Join-Path $projectPath '.room-integration-backups'
$backupDir = Join-Path $backupRoot ([guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $backupDir -Force | Out-Null
$backup = Join-Path $backupDir 'Game.agf'
Copy-Item -LiteralPath $gamePath -Destination $backup
if ((Hash $backup) -ne $currentHash -or (Hash $gamePath) -ne $currentHash) { throw "Project changed while backing up; stopped. Backup: $backup" }
$tempGame = Join-Path $projectPath ('.room-integration-' + [guid]::NewGuid().ToString('N') + '.tmp')
$created = @()
try {
  $live.Save($tempGame)
  foreach ($pair in @(@($stageCrm,$destCrm),@($stageAsc,$destAsc))) {
    $inputStream = [IO.File]::OpenRead($pair[0])
    try {
      $outputStream = New-Object IO.FileStream($pair[1], [IO.FileMode]::CreateNew, [IO.FileAccess]::Write, [IO.FileShare]::None)
      $created += $pair[1]
      try { $inputStream.CopyTo($outputStream) } finally { $outputStream.Dispose() }
    } finally { $inputStream.Dispose() }
  }
  if ((Hash $destCrm) -ne $m.roomCrmSha256 -or (Hash $destAsc) -ne $m.roomAscSha256) { throw 'Copied room files do not match the staged manifest.' }
  if ((Hash $gamePath) -ne $currentHash) { throw 'Game.agf changed during integration; refusing to overwrite it.' }
  [IO.File]::Replace($tempGame, $gamePath, (Join-Path $backupDir 'Game.before-replace.agf'))
} catch {
  foreach ($file in $created) { Remove-Item -LiteralPath $file -Force -ErrorAction SilentlyContinue }
  throw
} finally {
  if (Test-Path -LiteralPath $tempGame) { Remove-Item -LiteralPath $tempGame -Force }
}
Write-Output "Merged $roomName registration and files into the current project. Backup: $backup"
Write-Output 'Structural merge only: run the AGS resource audit and compile before treating integration as validated. Character/dialog references, native hotspot bindings, event handlers, editor state and runtime behavior have not been fully validated. Close AGS before integration.'
