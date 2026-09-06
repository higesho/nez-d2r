param([int]$WaitSec = 60)
$ErrorActionPreference = 'SilentlyContinue'
Get-Process D2R -ErrorAction SilentlyContinue | Stop-Process -Force
Get-Process BlizzardError -ErrorAction SilentlyContinue | Stop-Process -Force
Start-Sleep -Milliseconds 1000
Start-Process "C:\Program Files (x86)\Steam\steam.exe" `
  -ArgumentList @('-applaunch', '2536520', '-mod', 'nez', '-txt', '-w')
$t0 = Get-Date
$seen = $false
$lastSeen = $null
$result = $null
while (((Get-Date) - $t0).TotalSeconds -lt $WaitSec) {
  Start-Sleep -Milliseconds 1500
  $el = [int]((Get-Date) - $t0).TotalSeconds
  if (Get-Process BlizzardError -ErrorAction SilentlyContinue) { $result = "CRASH(BlizzardError after ${el}s)"; break }
  $d2r = Get-Process D2R -ErrorAction SilentlyContinue
  if ($d2r) {
    $seen = $true
    $lastSeen = Get-Date
  }
  # Steam can replace the directly launched bootstrap process with the real
  # game process.  Allow that hand-off instead of reporting EXIT immediately.
  elseif ($seen -and $lastSeen -and ((Get-Date) - $lastSeen).TotalSeconds -ge 15) {
    $result = "EXIT(all D2R gone after ${el}s)"
    break
  }
}
if (-not $result) {
  if ($seen) { $result = "ALIVE($WaitSec s = likely OK)" }
  else { $result = "NOSTART(D2R never appeared in $WaitSec s)" }
}
Get-Process D2R -ErrorAction SilentlyContinue | Stop-Process -Force
Get-Process BlizzardError -ErrorAction SilentlyContinue | Stop-Process -Force
Write-Output $result
