[CmdletBinding()]
param(
  [Parameter(Mandatory)][string]$Spec,
  [ValidateSet('prompt','slice')][string]$Action = 'prompt',
  [string]$Sheet,
  [string]$OutputDirectory
)
$ErrorActionPreference = 'Stop'
$s = Get-Content -LiteralPath $Spec -Raw | ConvertFrom-Json
if (-not $s.name -or -not $s.description -or -not $s.style -or -not $s.directions -or $s.frameWidth -lt 1 -or $s.frameHeight -lt 1 -or $s.framesPerDirection -lt 1) { throw 'Spec needs name, description, style, directions, positive frameWidth, frameHeight and framesPerDirection.' }
$directions = @($s.directions)
if ($directions.Count -eq 0) { throw 'At least one direction is required.' }
$width = [int]$s.frameWidth * [int]$s.framesPerDirection
$height = [int]$s.frameHeight * $directions.Count
if ($Action -eq 'prompt') {
  Write-Output "Create a character animation sprite sheet for $($s.name). Appearance: $($s.description). Style: $($s.style)."
  Write-Output "Canvas ${width}x${height} pixels; transparent background; grid of $($s.framesPerDirection) columns by $($directions.Count) rows; each cell $($s.frameWidth)x$($s.frameHeight) pixels."
  Write-Output "Rows in order: $($directions -join ', '). Each row is a walk cycle, one frame per cell. Keep character design, scale and foot position consistent. No lettering, borders or extra figures."
  Write-Output 'Inspect generated art for exact dimensions, alpha, cell alignment and animation continuity before import; image generators may not obey the grid.'
  exit 0
}
if (-not $Sheet -or -not $OutputDirectory) { throw 'Slice requires -Sheet and -OutputDirectory.' }
if (Test-Path -LiteralPath $OutputDirectory) { throw 'Output directory already exists; choose a new directory to avoid overwriting assets.' }
Add-Type -AssemblyName System.Drawing
$image = [System.Drawing.Image]::FromFile((Resolve-Path -LiteralPath $Sheet).Path)
try {
  if ($image.Width -ne $width -or $image.Height -ne $height) { throw "Expected ${width}x${height}; got $($image.Width)x$($image.Height)." }
  New-Item -ItemType Directory -Path $OutputDirectory | Out-Null
  for ($row = 0; $row -lt $directions.Count; $row++) {
    $safe = [regex]::Replace($directions[$row].ToLowerInvariant(), '[^a-z0-9_-]', '-')
    for ($col = 0; $col -lt $s.framesPerDirection; $col++) {
      $frame = New-Object System.Drawing.Bitmap ([int]$s.frameWidth), ([int]$s.frameHeight), ([System.Drawing.Imaging.PixelFormat]::Format32bppArgb)
      $graphics = [System.Drawing.Graphics]::FromImage($frame)
      try {
        $graphics.CompositingMode = [System.Drawing.Drawing2D.CompositingMode]::SourceCopy
        $dest = New-Object System.Drawing.Rectangle 0,0,([int]$s.frameWidth),([int]$s.frameHeight)
        $graphics.DrawImage($image,$dest,($col * [int]$s.frameWidth),($row * [int]$s.frameHeight),[int]$s.frameWidth,[int]$s.frameHeight,[System.Drawing.GraphicsUnit]::Pixel)
        $frame.Save((Join-Path (Resolve-Path -LiteralPath $OutputDirectory).Path ("{0}-{1:D2}.png" -f $safe,$col)),[System.Drawing.Imaging.ImageFormat]::Png)
      } finally { $graphics.Dispose(); $frame.Dispose() }
    }
  }
} finally { $image.Dispose() }
Write-Output 'Frames saved. Review them visually; AGS import and animation assignment are not automated.'
