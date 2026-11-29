[CmdletBinding()]
param([Parameter(Mandatory)][string]$Project, [Parameter(Mandatory)][string]$Spec,
      [Parameter(Mandatory)][string]$OutputDirectory,
      [string]$AgsDirectory = 'C:\Program Files (x86)\Adventure Game Studio 3.6.3')
$ErrorActionPreference='Stop'
if ([IntPtr]::Size -ne 4) { throw 'Run with 32-bit Windows PowerShell.' }
$root=(Resolve-Path -LiteralPath $Project).Path
$specPath=(Resolve-Path -LiteralPath $Spec).Path
$s=Get-Content -Raw -LiteralPath $specPath | ConvertFrom-Json
if ($s.room -isnot [int] -or $s.room -lt 1 -or $s.room -gt 999) { throw 'room must be an integer 1..999.' }
if ($s.objectName -notmatch '^o[A-Za-z][A-Za-z0-9_]*$') { throw 'objectName must be an AGS identifier beginning with o.' }
if ($s.spriteId -isnot [int] -or $s.spriteId -lt 1 -or $s.x -isnot [int] -or $s.y -isnot [int]) { throw 'spriteId, x and y must be integers, with spriteId > 0.' }
if (-not ($s.description -is [string]) -or -not $s.description.Trim()) { throw 'description is required.' }
if ($null -eq $s.initiallyVisible -or $s.initiallyVisible -isnot [bool]) { throw 'initiallyVisible must be true or false.' }
foreach ($value in @($s.description,$s.lookText)) { if ($value -and $value -match '[\x00-\x1f]') { throw 'Descriptions and lookText must be single-line text.' } }
if ($s.pickupItem -and $s.pickupItem -notmatch '^i[A-Za-z][A-Za-z0-9_]*$') { throw 'pickupItem must be an AGS inventory identifier beginning with i.' }
$game=Join-Path $root 'Game.agf'; $sprites=Join-Path $root 'acsprset.spr'
$roomName='room' + $s.room; $room=Join-Path $root ($roomName+'.crm'); $script=Join-Path $root ($roomName+'.asc')
foreach($file in @($game,$sprites,$room,$script)){if(-not (Test-Path -LiteralPath $file -PathType Leaf)){throw "Missing file: $file"}}
if (Test-Path -LiteralPath $OutputDirectory) { throw 'OutputDirectory already exists.' }
$hashes=@{}; foreach($f in @($game,$sprites,$room,$script)){$hashes[[IO.Path]::GetFileName($f)]=(Get-FileHash -Algorithm SHA256 -LiteralPath $f).Hash}
$xml=New-Object System.Xml.XmlDocument; $xml.Load($game)
$guidNodes=$xml.SelectNodes('//GUIDAsString'); if($guidNodes.Count -ne 1){throw 'Missing or ambiguous game GUID.'}; $guid=$guidNodes[0].InnerText
if (@($xml.SelectNodes('//Sprites//Sprite') | Where-Object { $_.GetAttribute('Slot') -eq [string]$s.spriteId }).Count -eq 0) { throw 'spriteId is not registered in Game.agf.' }
if ($s.pickupItem -and @($xml.SelectNodes('//InventoryItem') | Where-Object { $_.Name -eq $s.pickupItem }).Count -ne 1) { throw 'pickupItem is not registered exactly once in Game.agf.' }
$sourceScript=[IO.File]::ReadAllText($script)
if ([regex]::IsMatch($sourceScript, '\b'+[regex]::Escape($s.objectName)+'_AnyClick\b')) { throw 'Object handler name already occurs in room script.' }
$output=[IO.Path]::GetFullPath($OutputDirectory); New-Item -ItemType Directory -Path $output | Out-Null
foreach($f in @($game,$sprites,$room)) { Copy-Item -LiteralPath $f -Destination $output }
[Reflection.Assembly]::LoadFrom((Join-Path $AgsDirectory 'AGS.Types.dll')) | Out-Null
[Reflection.Assembly]::LoadFrom((Join-Path $AgsDirectory 'AGS.Native.dll')) | Out-Null
$old=[Environment]::CurrentDirectory; $n=$null; $r=$null
try {
  [Environment]::CurrentDirectory=$output
  $n=[AGS.Native.NativeMethods]::new('3.6.3.17'); $n.Initialize()
  $r=$n.LoadRoomForEditing([AGS.Types.UnloadedRoom]::new([int]$s.room),[Text.Encoding]::UTF8)
  if ($s.x -lt 0 -or $s.x -ge $r.Width -or $s.y -lt 0 -or $s.y -ge $r.Height) { throw 'Object coordinates are outside the room.' }
  if (@($r.Objects | Where-Object { $_.Name -eq $s.objectName }).Count -ne 0) { throw 'Object already exists in room.' }
  if ($r.Objects.Count -ge 40) { throw 'Room object limit reached.' }
  if ($null -ne $s.baseline -and ($s.baseline -isnot [int] -or $s.baseline -lt 0 -or $s.baseline -ge $r.Height)) { throw 'baseline must be an integer within the room.' }
  $obj=[AGS.Types.RoomObject]::new($r); $obj.ID=$r.Objects.Count; $obj.Name=$s.objectName; $obj.Description=$s.description
  $obj.Image=$s.spriteId; $obj.StartX=$s.x; $obj.StartY=$s.y; $obj.Visible=$s.initiallyVisible; $obj.Clickable=$true
  if ($null -ne $s.baseline) { $obj.BaselineOverridden=$true; $obj.Baseline=$s.baseline }
  $handler=$s.objectName+'_AnyClick'
  if ($s.lookText -or $s.pickupItem) { $obj.Interactions.ScriptFunctionNames[4]=$handler }
  [void]$r.Objects.Add($obj)
  $lines=@()
  if ($s.lookText -or $s.pickupItem) {
    $lines=@('',"// Generated native object $($s.objectName); verify behavior in-game.","function $handler(Object *thisObject, CursorMode mode) {",'  if (Verbs.UsedAction(eGA_WalkTo)) Verbs.GoTo();')
    if ($s.lookText) { $escaped=$s.lookText.Replace('\','\\').Replace('"','\"').Replace('%','%%'); $lines+=('  else if (Verbs.UsedAction(eGA_LookAt)) Display("'+$escaped+'");') }
    if ($s.pickupItem) { $lines+=('  else if (Verbs.UsedAction(eGA_PickUp)) { if (!player.HasInventory('+ $s.pickupItem + ')) player.AddInventory(' + $s.pickupItem + '); thisObject.Visible = false; }') }
    $lines+='  else Verbs.Unhandled();'; $lines+='}'
  }
  if ($s.pickupItem) {
    $loadHandler=[string]$r.Interactions.ScriptFunctionNames[5]
    if (-not $loadHandler) {
      $loadHandler='room_LoadGenerated'+$s.objectName
      if ($sourceScript -match ('\b'+[regex]::Escape($loadHandler)+'\b')) { throw 'Generated room-load handler already exists.' }
      $r.Interactions.ScriptFunctionNames[5]=$loadHandler
      $lines+=@('',"function $loadHandler() {",('  if (player.HasInventory('+ $s.pickupItem + ')) '+$s.objectName+'.Visible = false;'),'}')
    } else {
      $pattern='(?m)(\b(?:function|void)\s+'+[regex]::Escape($loadHandler)+'\s*\(\s*\)\s*\{)'
      $matches=[regex]::Matches($sourceScript,$pattern)
      if ($matches.Count -ne 1) { throw "Cannot safely update room load handler $loadHandler; no project files changed." }
      $replacement=$matches[0].Value+"`r`n  if (player.HasInventory("+$s.pickupItem+")) "+$s.objectName+".Visible = false;"
      $sourceScript=$sourceScript.Substring(0,$matches[0].Index)+$replacement+$sourceScript.Substring($matches[0].Index+$matches[0].Length)
    }
  }
  $n.SaveRoomFile($r)
  [IO.File]::WriteAllText((Join-Path $output ($roomName+'.asc')), ($sourceScript.TrimEnd()+"`r`n"+($lines -join "`r`n")+"`r`n"),[Text.UTF8Encoding]::new($false))
} finally { if($r -and $n){$n.UnloadRoom($r)}; if($n){$n.Shutdown()}; [Environment]::CurrentDirectory=$old }
foreach($f in @($game,$sprites,$room,$script)) { if ((Get-FileHash -Algorithm SHA256 -LiteralPath $f).Hash -ne $hashes[[IO.Path]::GetFileName($f)]) { throw 'Project changed during staging; discard this stage.' } }
$manifest=[ordered]@{ version=1; gameGuid=$guid; room=[int]$s.room; objectName=$s.objectName; objectId=$obj.ID; spriteId=[int]$s.spriteId; pickupItem=$s.pickupItem; source=$hashes; stagedRoomSha256=(Get-FileHash -LiteralPath (Join-Path $output ($roomName+'.crm'))).Hash; stagedScriptSha256=(Get-FileHash -LiteralPath (Join-Path $output ($roomName+'.asc'))).Hash }
$manifest | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath (Join-Path $output 'object-stage-manifest.json') -Encoding UTF8
Remove-Item -LiteralPath (Join-Path $output 'Game.agf'),(Join-Path $output 'acsprset.spr') -Force
Write-Output "Staged $($s.objectName) in $roomName; object ID $($obj.ID). Original project unchanged. Compile and playtest after guarded integration."
