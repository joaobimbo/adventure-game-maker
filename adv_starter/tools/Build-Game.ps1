[CmdletBinding()]
param([string]$Project = (Split-Path $PSScriptRoot -Parent), [string]$AgsDirectory = 'C:\Program Files (x86)\Adventure Game Studio 3.6.3', [switch]$NoRetry)
# Compile an AGS 3.6 project with the editor's /compile and report the result in a form agents and
# people can act on. AGS prints its errors ("Error (line 60): PE01: Parse error ... in room25.asc") to
# standard output; they are always printed, and repeated in a summary at the end, and the script exits
# with code 1 instead of throwing (a thrown error aborts a pipeline such as "| Select-Object -Last 5",
# which used to hide the very lines that explain the failure). A failure without any error line is
# usually transient (the compiled game is open, or a web server is reading Compiled/Web): retried once.
$ErrorActionPreference = 'Stop'
$projectPath = (Resolve-Path -LiteralPath $Project).Path
$editor = Join-Path $AgsDirectory 'AGSEditor.exe'
$game = Join-Path $projectPath 'Game.agf'
if (-not (Test-Path -LiteralPath $editor -PathType Leaf)) { Write-Output "BUILD FAILED: AGS editor not found: $editor"; exit 1 }
if (-not (Test-Path -LiteralPath $game -PathType Leaf)) { Write-Output "BUILD FAILED: project not found: $game"; exit 1 }
if (Get-Process -Name AGSEditor -ErrorAction SilentlyContinue) { Write-Output 'Note: the AGS editor is open; it may overwrite these files when it saves.' }

function Invoke-Compile {
    $out = Join-Path $env:TEMP ([guid]::NewGuid().ToString() + '.out.txt')
    $err = Join-Path $env:TEMP ([guid]::NewGuid().ToString() + '.err.txt')
    try {
        $process = Start-Process -FilePath $editor -ArgumentList @('/compile', ('"' + $game + '"')) -WorkingDirectory $projectPath -WindowStyle Hidden -RedirectStandardOutput $out -RedirectStandardError $err -PassThru -Wait
        $lines = @(Get-Content -LiteralPath $out -ErrorAction SilentlyContinue) + @(Get-Content -LiteralPath $err -ErrorAction SilentlyContinue)
        return [pscustomobject]@{ Code = $process.ExitCode; Lines = $lines }
    } finally {
        Remove-Item -LiteralPath $out,$err -Force -ErrorAction SilentlyContinue
    }
}

$result = Invoke-Compile
$result.Lines | ForEach-Object { Write-Output $_ }
$errors = @($result.Lines | Where-Object { $_ -match 'Error|error|Failed|failed' -and $_ -notmatch 'compiled successfully' })
if ($result.Code -ne 0 -and $errors.Count -le 1 -and -not $NoRetry) {
    Write-Output 'The compile failed without an error message (often a locked file: the game is running, or a server is reading Compiled/Web). Retrying once...'
    Start-Sleep -Seconds 3
    $result = Invoke-Compile
    $result.Lines | ForEach-Object { Write-Output $_ }
    $errors = @($result.Lines | Where-Object { $_ -match 'Error|error|Failed|failed' -and $_ -notmatch 'compiled successfully' })
}
if ($result.Code -ne 0) {
    Write-Output ''
    Write-Output "BUILD FAILED (AGS exit code $($result.Code))."
    if ($errors.Count -gt 0) { Write-Output 'Errors:'; $errors | ForEach-Object { Write-Output "  $_" } }
    else { Write-Output 'AGS gave no error message: close the running game (Compiled\Windows) and anything serving Compiled\Web, then build again.' }
    exit 1
}
Write-Output 'Compile succeeded. Package any project-specific external assets separately; runtime behavior is unverified.'
exit 0
