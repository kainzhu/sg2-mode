param(
    [ValidateSet('sharp','big','full')]
    [string]$Mode = 'sharp'
)

# 三国群英传2 修正高配版 启动器
# sharp = 1600x1200 整数 2 倍，文字最清晰（推荐）
# big   = 2048x1536 2.56 倍，更大但仍不变形
# full  = 2880x1800 铺满整屏，最大但横向拉伸约 20%、画面偏软

$ErrorActionPreference = 'Stop'
$gameDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$exe     = Join-Path $gameDir 'Sango2.exe'
$conf    = Join-Path $gameDir 'dgVoodoo.conf'

$modes = @{
    sharp = @{ w = 1600; h = 1200; res = '1600x1200'; isf = 1 }
    big   = @{ w = 2048; h = 1536; res = '2048x1536'; isf = 1 }
    full  = @{ w = 2880; h = 1800; res = '1920x1440'; isf = 3 }
}
$m = $modes[$Mode]

Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
[StructLayout(LayoutKind.Sequential, CharSet=CharSet.Unicode)]
public struct DEVMODE_L {
  [MarshalAs(UnmanagedType.ByValTStr, SizeConst=32)] public string dmDeviceName;
  public short dmSpecVersion, dmDriverVersion, dmSize, dmDriverExtra;
  public int dmFields;
  public int dmPositionX, dmPositionY, dmDisplayOrientation, dmDisplayFixedOutput;
  public short dmColor, dmDuplex, dmYResolution, dmTTOption, dmCollate;
  [MarshalAs(UnmanagedType.ByValTStr, SizeConst=32)] public string dmFormName;
  public short dmLogPixels;
  public int dmBitsPerPel, dmPelsWidth, dmPelsHeight, dmDisplayFlags, dmDisplayFrequency;
  public int dmICMMethod, dmICMIntent, dmMediaType, dmDitherType, dmReserved1, dmReserved2, dmPanningWidth, dmPanningHeight;
}
public class DgLaunch {
  [DllImport("user32.dll", CharSet=CharSet.Unicode)] static extern bool EnumDisplaySettingsW(string d, int m, ref DEVMODE_L dm);
  [DllImport("user32.dll", CharSet=CharSet.Unicode)] static extern int ChangeDisplaySettingsW(ref DEVMODE_L dm, int f);
  [DllImport("kernel32.dll")] static extern IntPtr GetConsoleWindow();
  [DllImport("user32.dll")] static extern bool ShowWindow(IntPtr h, int c);
  public static int SetMode(int w, int h) {
    for (int i = 0; ; i++) {
      var dm = new DEVMODE_L(); dm.dmSize = (short)Marshal.SizeOf(typeof(DEVMODE_L));
      if (!EnumDisplaySettingsW(null, i, ref dm)) break;
      if (dm.dmPelsWidth == w && dm.dmPelsHeight == h && dm.dmBitsPerPel == 32) {
        dm.dmFields = 0x80000 | 0x100000 | 0x40000 | 0x1000000;
        return ChangeDisplaySettingsW(ref dm, 0);
      }
    }
    return -99;
  }
  public static void Restore() {
    var dm = new DEVMODE_L(); dm.dmSize = (short)Marshal.SizeOf(typeof(DEVMODE_L));
    ChangeDisplaySettingsW(ref dm, 0);
  }
  // 读取当前模式
  public static int[] Current() {
    var dm = new DEVMODE_L(); dm.dmSize = (short)Marshal.SizeOf(typeof(DEVMODE_L));
    EnumDisplaySettingsW(null, -1, ref dm);
    return new int[] { dm.dmPelsWidth, dm.dmPelsHeight, dm.dmDisplayFrequency };
  }
  // 精确恢复到指定模式
  public static int RestoreTo(int w, int h, int hz) {
    for (int i = 0; ; i++) {
      var dm = new DEVMODE_L(); dm.dmSize = (short)Marshal.SizeOf(typeof(DEVMODE_L));
      if (!EnumDisplaySettingsW(null, i, ref dm)) break;
      if (dm.dmPelsWidth == w && dm.dmPelsHeight == h && dm.dmBitsPerPel == 32) {
        dm.dmFields = 0x80000 | 0x100000 | 0x40000 | 0x1000000;
        return ChangeDisplaySettingsW(ref dm, 0);
      }
    }
    var d2 = new DEVMODE_L(); d2.dmSize = (short)Marshal.SizeOf(typeof(DEVMODE_L));
    return ChangeDisplaySettingsW(ref d2, 0);
  }
  public static void HideConsole() { ShowWindow(GetConsoleWindow(), 6); }
}
'@

$tpl = @'
Version = 0x287

[General]
OutputAPI = d3d11_fl11_0
FullScreenMode = false
ScalingMode = unspecified
KeepWindowAspectRatio = true
CaptureMouse = true
CenterAppWindow = false
DisableScreenSaver = true

[GeneralExt]
DeframerSize = 0
ImageScaleFactor = __ISF__
CursorScaleFactor = __ISF__
Resampling = bilinear
PresentationModel = auto
FreeMouse = true

[DirectX]
VideoCard = internal3D
VRAM = 256
dgVoodooWatermark = false
AppControlledScreenMode = true
Resolution = __RES__

[DirectXExt]
DeferredScreenModeSwitch = false
DefaultEnumeratedResolutions = classics
ExtraEnumeratedResolutions = __RES__
EnumeratedResolutionBitdepths = all
'@

$text = $tpl.Replace('__ISF__', "$($m.isf)").Replace('__RES__', $m.res)
[System.IO.File]::WriteAllText($conf, $text, [System.Text.Encoding]::ASCII)

$before = [DgLaunch]::Current()

try {
    $rc = [DgLaunch]::SetMode($m.w, $m.h)
    if ($rc -ne 0) { Write-Host "切换分辨率失败（码 $rc），继续用当前分辨率启动。" }
    Start-Sleep -Milliseconds 1500

    $p = Start-Process -FilePath $exe -WorkingDirectory $gameDir -PassThru
    Start-Sleep -Seconds 2
    [DgLaunch]::HideConsole()

    while (-not $p.HasExited) { Start-Sleep -Milliseconds 800 }
}
finally {
    Start-Sleep -Milliseconds 1200
    [DgLaunch]::RestoreTo($before[0], $before[1], $before[2]) | Out-Null
}
