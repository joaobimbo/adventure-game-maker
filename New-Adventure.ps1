[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$Name,
    [ValidatePattern('^[a-z0-9]+(-[a-z0-9]+)*$')][string]$Slug,
    [Parameter(Mandatory)][string]$Source,
    [string]$Destination
)
$ErrorActionPreference = 'Stop'
$maker = $PSScriptRoot
if ([string]::IsNullOrWhiteSpace($Name) -or $Name -in '.', '..' -or $Name.IndexOfAny([IO.Path]::GetInvalidFileNameChars()) -ge 0) { throw 'Name must be a valid folder name.' }
if (-not $Slug) { $Slug = $Name.ToLowerInvariant() }
if ($Slug -cnotmatch '^[a-z0-9]+(-[a-z0-9]+)*$') { throw 'Name does not produce a valid slug; supply -Slug using lowercase letters, digits and hyphens.' }
$sourcePath = (Resolve-Path -LiteralPath $Source).Path
$extension = [IO.Path]::GetExtension($sourcePath).ToLowerInvariant()
if ($extension -notin '.txt', '.pdf') { throw 'Source must be a .txt or .pdf file.' }
if (-not (Test-Path -LiteralPath $sourcePath -PathType Leaf)) { throw 'Source must be a file.' }
if (-not $Destination) { $Destination = Join-Path (Split-Path $maker -Parent) $Name }
$destinationPath = [IO.Path]::GetFullPath($Destination)
if (Test-Path -LiteralPath $destinationPath) { throw "Destination already exists: $destinationPath" }
if ($destinationPath.StartsWith($maker + [IO.Path]::DirectorySeparatorChar, [StringComparison]::OrdinalIgnoreCase)) {
    throw 'Generate games outside the maker repository.'
}
$commit = & git -C $maker rev-parse HEAD
if ($LASTEXITCODE -ne 0) { throw 'Cannot resolve maker commit.' }
$dirty = [bool](& git -C $maker status --porcelain --untracked-files=no)
if (-not $dirty) { $dirty = [bool](& git -C $maker ls-files --others --exclude-standard -- adv_starter/) }
$starter = Join-Path $maker 'adv_starter'
$required = @('Game.agf', 'acsprset.spr', 'room1.crm', 'verbgui.asc', 'AGENTS.md',
    '.codex/agents/puzzle-designer.toml', '.codex/agents/artist.toml',
    '.codex/agents/ags-engineer.toml', '.codex/agents/playtester.toml', '.codex/agents/story-expert.toml',
    'tools/storyboard/storyboard.py')
foreach ($file in $required) {
    if (-not (Test-Path -LiteralPath (Join-Path $starter $file))) { throw "Missing starter file: $file" }
}
New-Item -ItemType Directory -Path $destinationPath | Out-Null
$manifest = @()
foreach ($file in Get-ChildItem -LiteralPath $starter -Recurse -Force -File) {
    $relative = $file.FullName.Substring($starter.Length + 1).Replace('\', '/')
    if ($relative -match '(^|/)(Compiled|_Debug|__pycache__|\.git)(/|$)' -or
        $file.Name -match '(\.agf\.(user|bak)$|^_OpenInEditor\.lock$|^sprindex\.dat$)') { continue }
    $target = Join-Path $destinationPath $relative
    New-Item -ItemType Directory -Path (Split-Path $target -Parent) -Force | Out-Null
    Copy-Item -LiteralPath $file.FullName -Destination $target
    $manifest += [ordered]@{ path = $relative; sha256 = (Get-FileHash -LiteralPath $target).Hash }
}
@'
Compiled/
_Debug/
*.agf.user
*.agf.bak
_OpenInEditor.lock
sprindex.dat
.inventory-backups/
.character-backups/
.room-object-backups/
.room-property-backups/
.room-backups/
.scale-backups/
.ags-property-backups/
.character-wiring-backups/
.sprite-backups/
.agf-backups/
__pycache__/
*.pyc
/design/source-excerpts.json
/design/generated-art/
/design/generated-audio/
/source/*
!/source/README.md
'@ | Set-Content -LiteralPath (Join-Path $destinationPath '.gitignore') -Encoding utf8
New-Item -ItemType Directory -Path (Join-Path $destinationPath 'source') | Out-Null
$sourceName = [IO.Path]::GetFileName($sourcePath)
$sourceRelative = "source/$sourceName"
Copy-Item -LiteralPath $sourcePath -Destination (Join-Path $destinationPath $sourceRelative)
"# Source

The original book is stored locally as $sourceName and excluded from Git.
Preserve its bytes. After cloning, restore the same original at the path in maker-origin.json and verify its SHA-256 before source-dependent work. If it is missing or mismatched, obtain the same edition from the user. Read the complete source before drafting the review storyboard; see AGENTS.md and tools/storyboard/." |
    Set-Content -LiteralPath (Join-Path $destinationPath 'source/README.md') -Encoding utf8
[ordered]@{
    name = $Name
    slug = $Slug
    sourceOriginalName = $sourceName
    makerCommit = $commit.Trim()
    makerWorkingTreeDirty = $dirty
    generatorSha256 = (Get-FileHash -LiteralPath $PSCommandPath).Hash
    source = $sourceRelative
    sourceSha256 = (Get-FileHash -LiteralPath $sourcePath).Hash
    starterFiles = $manifest
} | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath (Join-Path $destinationPath 'maker-origin.json') -Encoding utf8
& git -C $destinationPath init -b main
if ($LASTEXITCODE -ne 0) { throw 'Git initialization failed.' }
& git -C $destinationPath add .
if ($LASTEXITCODE -ne 0) { throw 'Git staging failed.' }
& git -C $destinationPath commit -m "Initialize $Name from adventure-game-maker"
if ($LASTEXITCODE -ne 0) { throw 'Initial commit failed; project files are preserved.' }
Write-Output "Open the game directory in your coding agent: $destinationPath"
Write-Output 'Next: read the complete source and author a proposed design/storyboard.json; use tools/storyboard/storyboard.py to validate and render the review page. Setup has not generated the story or approved production.'
