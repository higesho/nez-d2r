$ErrorActionPreference = 'SilentlyContinue'
Add-Type -AssemblyName System.Drawing
Add-Type @"
using System;
using System.Runtime.InteropServices;
public class Win32 {
  [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr h, out RECT r);
  public struct RECT { public int L, T, R, B; }
}
"@
Get-Process D2R | Stop-Process -Force
Get-Process BlizzardError | Stop-Process -Force
Start-Sleep -Milliseconds 1000
Start-Process "C:\Program Files (x86)\Steam\steam.exe" `
  -ArgumentList @('-applaunch', '2536520', '-mod', 'nez', '-txt', '-w')
$t0 = Get-Date
$idx = 0
while (((Get-Date) - $t0).TotalSeconds -lt 60) {
  Start-Sleep -Milliseconds 900
  $p = Get-Process D2R | Where-Object { $_.MainWindowHandle -ne 0 } | Select-Object -First 1
  if (-not $p) {
    if ($idx -gt 0) { Write-Output "D2R gone at $([int]((Get-Date)-$t0).TotalSeconds)s after $idx captures"; break }
    continue
  }
  $r = New-Object Win32+RECT
  [Win32]::GetWindowRect($p.MainWindowHandle, [ref]$r) | Out-Null
  $w = $r.R - $r.L; $h = $r.B - $r.T
  if ($w -lt 50 -or $h -lt 50) { continue }
  $bmp = New-Object System.Drawing.Bitmap $w, $h
  $g = [System.Drawing.Graphics]::FromImage($bmp)
  $g.CopyFromScreen($r.L, $r.T, 0, 0, $bmp.Size)
  $slot = $idx % 3
  $bmp.Save("C:\Project2\nez109\tools\d2rwin$slot.png")
  $g.Dispose(); $bmp.Dispose()
  $idx++
}
Write-Output "captures: $idx (rolling d2rwin0..2.png)"
Get-Process D2R | Stop-Process -Force
Get-Process BlizzardError | Stop-Process -Force
