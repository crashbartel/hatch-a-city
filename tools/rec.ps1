# Lead's recording helper (milestone 15; the owner allowed recording, window-to-front and injected input for LOCAL Studios).
# Only ever targets the Studio window whose title contains the given file name (default: HatchACity_local). It refuses
# the cloud window (a title without ".rbxlx").
#   powershell -File tools\rec.ps1 -Action list
#   powershell -File tools\rec.ps1 -Action front  [-Match HatchACity_local]
#   powershell -File tools\rec.ps1 -Action toggle [-Match HatchACity_local]   (front, then Win+Alt+R: start or stop Game Bar)
#   powershell -File tools\rec.ps1 -Action shot -Out <png>                    (front, then a screenshot of that window)
# Clips land in %USERPROFILE%\Videos\Captures; recording really starts about 3 s after the key press.
param(
	[ValidateSet("list", "front", "toggle", "shot")] [string]$Action = "list",
	[string]$Match = "HatchACity_local",
	[string]$Out = ""
)
Add-Type @"
using System;
using System.Runtime.InteropServices;
public class HacWin {
	[DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr h);
	[DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr h, int n);
	[DllImport("user32.dll")] public static extern bool IsIconic(IntPtr h);
	[DllImport("user32.dll")] public static extern IntPtr GetForegroundWindow();
	[DllImport("user32.dll")] public static extern void keybd_event(byte vk, byte scan, uint flags, UIntPtr extra);
	[DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr h, out RECT r);
	[StructLayout(LayoutKind.Sequential)] public struct RECT { public int L, T, R, B; }
}
"@
$all = Get-Process RobloxStudioBeta -ErrorAction SilentlyContinue | Where-Object { $_.MainWindowTitle -ne "" }
if ($Action -eq "list") {
	$all | ForEach-Object { "{0}`t{1}" -f $_.Id, $_.MainWindowTitle }
	exit 0
}
$hit = @($all | Where-Object { $_.MainWindowTitle -like "*$Match*" -and $_.MainWindowTitle -like "*.rbxlx*" })
if ($hit.Count -ne 1) {
	Write-Output ("REFUSED: {0} windows match '{1}' with a .rbxlx title" -f $hit.Count, $Match)
	exit 1
}
$h = $hit[0].MainWindowHandle
if ([HacWin]::IsIconic($h)) { [void][HacWin]::ShowWindow($h, 9) }
# Alt tap lets SetForegroundWindow succeed from a background process
[HacWin]::keybd_event(0x12, 0, 0, [UIntPtr]::Zero); [HacWin]::keybd_event(0x12, 0, 2, [UIntPtr]::Zero)
[void][HacWin]::SetForegroundWindow($h)
Start-Sleep -Milliseconds 600
$front = ([HacWin]::GetForegroundWindow() -eq $h)
Write-Output ("window: {0} | foreground: {1}" -f $hit[0].MainWindowTitle, $front)
if (-not $front) { exit 2 }
if ($Action -eq "toggle") {
	# Win (0x5B) + Alt (0x12) + R (0x52)
	[HacWin]::keybd_event(0x5B, 0, 0, [UIntPtr]::Zero); [HacWin]::keybd_event(0x12, 0, 0, [UIntPtr]::Zero)
	[HacWin]::keybd_event(0x52, 0, 0, [UIntPtr]::Zero); Start-Sleep -Milliseconds 80
	[HacWin]::keybd_event(0x52, 0, 2, [UIntPtr]::Zero); [HacWin]::keybd_event(0x12, 0, 2, [UIntPtr]::Zero)
	[HacWin]::keybd_event(0x5B, 0, 2, [UIntPtr]::Zero)
	Write-Output "sent Win+Alt+R"
}
if ($Action -eq "shot") {
	Add-Type -AssemblyName System.Drawing
	$r = New-Object HacWin+RECT
	[void][HacWin]::GetWindowRect($h, [ref]$r)
	$w = $r.R - $r.L; $ht = $r.B - $r.T
	$bmp = New-Object System.Drawing.Bitmap $w, $ht
	$g = [System.Drawing.Graphics]::FromImage($bmp)
	$g.CopyFromScreen($r.L, $r.T, 0, 0, (New-Object System.Drawing.Size $w, $ht))
	$bmp.Save($Out, [System.Drawing.Imaging.ImageFormat]::Png)
	$g.Dispose(); $bmp.Dispose()
	Write-Output ("saved {0} ({1} x {2})" -f $Out, $w, $ht)
}
