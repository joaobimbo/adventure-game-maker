[CmdletBinding()]
param([Parameter(Mandatory, Position=0)][string[]]$Path)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Drawing
$failed = $false
foreach ($item in $Path) {
    if (-not (Test-Path -LiteralPath $item -PathType Leaf)) { Write-Output "MISSING: $item"; $failed = $true; continue }
    try {
        $image = [System.Drawing.Image]::FromFile((Resolve-Path -LiteralPath $item).Path)
        try { Write-Output ("{0}: {1}x{2}, pixel format {3}, alpha channel {4}" -f $item,$image.Width,$image.Height,$image.PixelFormat,[System.Drawing.Image]::IsAlphaPixelFormat($image.PixelFormat)) }
        finally { $image.Dispose() }
    } catch { Write-Output "UNREADABLE: $item - $($_.Exception.Message)"; $failed = $true }
}
if ($failed) { exit 1 }
