[CmdletBinding()]
param([string]$Project = (Split-Path $PSScriptRoot -Parent), [string]$AgsDirectory = 'C:\Program Files (x86)\Adventure Game Studio 3.6.3')
$ErrorActionPreference = 'Stop'
$projectPath = (Resolve-Path -LiteralPath $Project).Path
$missing = @()
foreach ($item in @('Game.agf','acsprset.spr','room1.crm','verbgui.asc','AGENTS.md','.codex/agents/artist.toml','.codex/agents/puzzle-designer.toml','.codex/agents/ags-engineer.toml','.codex/agents/playtester.toml')) {
    if (-not (Test-Path -LiteralPath (Join-Path $projectPath $item) -PathType Leaf)) { $missing += $item }
}
$editor = Join-Path $AgsDirectory 'AGSEditor.exe'
$hasEditor = Test-Path -LiteralPath $editor -PathType Leaf
$translations = @(Get-ChildItem -LiteralPath $projectPath -Filter '*.trs' -File | ForEach-Object Name)
Write-Output "Project: $projectPath"
Write-Output "AGS editor: $(if ($hasEditor) { $editor } else { 'NOT FOUND; pass -AgsDirectory' })"
Write-Output "Translation sources: $(if ($translations.Count) { $translations -join ', ' } else { 'none found; target languages may still be undecided' })"
if ($missing.Count) { Write-Output "Missing required files: $($missing -join ', ')"; exit 1 }
if (-not $hasEditor) { exit 2 }
Write-Output 'Preflight passed (presence checks only; version, game behavior and translations are not verified).'
