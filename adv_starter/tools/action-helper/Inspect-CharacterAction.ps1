[CmdletBinding()]
param(
  [Parameter(Mandatory)][string]$Character,
  [string]$Project = '.',
  [ValidateSet('LookAt','TalkTo','Use','PickUp','GiveTo','Open','Close','Push','Pull','WalkTo')][string]$Verb = 'TalkTo'
)
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path -LiteralPath $Project).Path
$game = Join-Path $root 'Game.agf'
$xml = New-Object System.Xml.XmlDocument
$xml.Load($game)
$matches = @($xml.SelectNodes('//Characters//Character') | Where-Object { $_.ScriptName -eq $Character })
if ($matches.Count -ne 1) { throw "Expected one character named $Character; found $($matches.Count)." }
$c = $matches[0]
$module = [string]$c.Interactions.ScriptModule
if (-not $module) { $module = 'GlobalScript.asc' }
$scriptPath = Join-Path $root $module
Write-Output "Character: $Character; requested verb: $Verb; script: $module"
$events = @($c.SelectNodes('./Interactions/Event') | Where-Object { $_.InnerText.Trim() })
if (-not $events.Count) { Write-Output 'No registered character event handlers found. Bind a native event in AGS; do not assume an action exists.'; exit 0 }
if (-not (Test-Path -LiteralPath $scriptPath -PathType Leaf)) { throw "Registered script missing: $scriptPath" }
$lines = Get-Content -LiteralPath $scriptPath
foreach ($event in $events) {
  $handler = $event.InnerText.Trim()
  $indices = @(for ($i=0; $i -lt $lines.Count; $i++) { if ($lines[$i] -match ('^\s*(function|void|int|bool|String)\s+' + [regex]::Escape($handler) + '\s*\(')) { $i } })
  Write-Output "Event index $($event.GetAttribute('Index')): $handler"
  if ($indices.Count -ne 1) { Write-Output "  REVIEW: found $($indices.Count) matching declarations; inspect manually."; continue }
  $start = $indices[0]
  Write-Output "  Declaration: ${module}:$($start + 1)"
  $end = [Math]::Min($lines.Count - 1, $start + 29)
  for ($i = $start; $i -le $end; $i++) {
    if ($i -gt $start -and $lines[$i] -match '^\s*(function|void|int|bool|String)\s+\w+\s*\(') { break }
    Write-Output ('  {0}: {1}' -f ($i + 1), $lines[$i])
  }
}
Write-Output 'Read-only inspection: confirm event semantics, prerequisites, dispatch and touch behavior in the project; this does not prove an action works.'
