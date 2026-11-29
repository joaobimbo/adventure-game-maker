[CmdletBinding()]
param([string]$Project = (Split-Path $PSScriptRoot -Parent), [string]$AgsDirectory = 'C:\Program Files (x86)\Adventure Game Studio 3.6.3')
$ErrorActionPreference = 'Stop'
$projectPath = (Resolve-Path -LiteralPath $Project).Path
$editor = Join-Path $AgsDirectory 'AGSEditor.exe'
$game = Join-Path $projectPath 'Game.agf'
if (-not (Test-Path -LiteralPath $editor -PathType Leaf)) { throw "AGS editor not found: $editor" }
if (-not (Test-Path -LiteralPath $game -PathType Leaf)) { throw "Project not found: $game" }
$out = Join-Path $env:TEMP ([guid]::NewGuid().ToString() + '.out.txt')
$err = Join-Path $env:TEMP ([guid]::NewGuid().ToString() + '.err.txt')
try {
    $process = Start-Process -FilePath $editor -ArgumentList @('/compile', ('"' + $game + '"')) -WorkingDirectory $projectPath -WindowStyle Hidden -RedirectStandardOutput $out -RedirectStandardError $err -PassThru -Wait
    Get-Content -LiteralPath $out
    Get-Content -LiteralPath $err
    if ($process.ExitCode -ne 0) { throw "AGS compile failed: exit $($process.ExitCode)" }
    Write-Output 'Compile succeeded. Package any project-specific external assets separately; runtime behavior is unverified.'
} finally {
    Remove-Item -LiteralPath $out,$err -Force -ErrorAction SilentlyContinue
}
