$ErrorActionPreference = 'SilentlyContinue'
Add-Type -AssemblyName System.Drawing
Add-Type @"
using System;
using System.Runtime.InteropServices;
public class W32 {
  [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr h, out RECT r);
  [DllImport("user32.dll")] public static extern bool PrintWindow(IntPtr h, IntPtr dc, uint flags);
  public struct RECT { public int L, T, R, B; }
}
"@
Get-Process D2R | Stop-Process -Force
Get-Process BlizzardError | Stop-Process -Force
Start-Sleep -Milliseconds 1000
Start-Process "steam://run/2536520//-mod nez -txt -w/"
$t0 = Get-Date
$idx = 0
$result = $null
while (((Get-Date) - $t0).TotalSeconds -lt 90) {
  Start-Sleep -Milliseconds 900
  $el = [int]((Get-Date) - $t0).TotalSeconds
  if (Get-Process BlizzardError) { $result = "CRASH(${el}s)"; break }
  $p = Get-Process D2R | Where-Object { $_.MainWindowHandle -ne 0 } | Select-Object -First 1
  if (-not $p) {
    if ($idx -gt 0) { $result = "GONE(${el}s)"; break }
    continue
  }
  $r = New-Object W32+RECT
  [W32]::GetWindowRect($p.MainWindowHandle, [ref]$r) | Out-Null
  $w = $r.R - $r.L; $h = $r.B - $r.T
  if ($w -lt 50) { continue }
  $bmp = New-Object System.Drawing.Bitmap $w, $h
  $g = [System.Drawing.Graphics]::FromImage($bmp)
  $dc = $g.GetHdc()
  [W32]::PrintWindow($p.MainWindowHandle, $dc, 2) | Out-Null
  $g.ReleaseHdc($dc)
  $slot = $idx % 3
  $bmp.Save("C:\Project2\nez109\tools\pw$slot.png")
  $g.Dispose(); $bmp.Dispose()
  $idx++
}
if (-not $result) { $result = "ALIVE(90s)" }
Write-Output "$result captures=$idx last-slot=$((($idx-1) % 3))"
Get-Process D2R | Stop-Process -Force
Get-Process BlizzardError | Stop-Process -Force
