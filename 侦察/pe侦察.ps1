# pe侦察.ps1 —— 只读解析 Sango2.exe 的 PE 结构
# 只读：全程 [IO.File]::ReadAllBytes，不写目标目录
# 用法：pwsh -File .\pe侦察.ps1 [-Exe D:\Games\SG2\Sango2.exe]

[CmdletBinding()]
param([string]$Exe = 'D:\Games\SG2\Sango2.exe')

$ErrorActionPreference = 'Stop'
$b = [IO.File]::ReadAllBytes($Exe)

function U16([int]$o) { [BitConverter]::ToUInt16($b, $o) }
function U32([int]$o) { [BitConverter]::ToUInt32($b, $o) }
function AStr([int]$o, [int]$n) {
    $s = [Text.Encoding]::ASCII.GetString($b, $o, $n)
    $z = $s.IndexOf([char]0); if ($z -ge 0) { $s = $s.Substring(0, $z) }
    $s.Trim()
}

if ((U16 0) -ne 0x5A4D) { throw "不是 MZ 文件" }
$pe = U32 0x3C
if ((U32 $pe) -ne 0x00004550) { throw "不是 PE 文件" }

# ---- COFF 头 ----
$coff = $pe + 4
$machine = U16 $coff
$nSec = U16 ($coff + 2)
$ts = U32 ($coff + 4)
$sizeOpt = U16 ($coff + 16)
$chars = U16 ($coff + 18)

$machineName = switch ($machine) {
    0x014c { 'x86 (i386)' }
    0x8664 { 'x64 (AMD64)' }
    0x01c0 { 'ARM' }
    default { ('0x{0:X4}' -f $machine) }
}
$fileChars = @()
if ($chars -band 0x0001) { $fileChars += 'RELOCS_STRIPPED' }
if ($chars -band 0x0002) { $fileChars += 'EXECUTABLE_IMAGE' }
if ($chars -band 0x0100) { $fileChars += '32BIT_MACHINE' }
if ($chars -band 0x0200) { $fileChars += 'DEBUG_STRIPPED' }
if ($chars -band 0x2000) { $fileChars += 'DLL' }

# ---- 可选头 ----
$opt = $coff + 20
$magic = U16 $opt
$entry = U32 ($opt + 16)
$imageBase = U32 ($opt + 28)
$secAlign = U32 ($opt + 32)
$fileAlign = U32 ($opt + 36)
$sizeImage = U32 ($opt + 56)
$sizeHeaders = U32 ($opt + 60)
$subsystem = U16 ($opt + 68)
$dllChars = U16 ($opt + 70)
$subName = switch ($subsystem) { 1 { 'NATIVE' } 2 { 'WINDOWS GUI' } 3 { 'CONSOLE' } default { $subsystem } }

Write-Host "===== 文件 =====" -ForegroundColor Cyan
Write-Host ("路径        : {0}" -f $Exe)
Write-Host ("大小        : {0:N0} 字节" -f $b.Length)
Write-Host ("链接时间    : {0}  (epoch {1})" -f ([DateTimeOffset]::FromUnixTimeSeconds($ts).ToLocalTime().ToString('yyyy-MM-dd HH:mm:ss')), $ts)
Write-Host ("机器        : {0}" -f $machineName)
Write-Host ("可选头 magic: 0x{0:X3}  ({1})" -f $magic, $(if ($magic -eq 0x10b) { 'PE32' } elseif ($magic -eq 0x20b) { 'PE32+' } else { '未知' }))
Write-Host ("子系统      : {0}" -f $subName)
Write-Host ("镜像基址    : 0x{0:X8}" -f $imageBase)
Write-Host ("入口 RVA    : 0x{0:X8}" -f $entry)
Write-Host ("对齐        : 段 0x{0:X} / 文件 0x{1:X}" -f $secAlign, $fileAlign)
Write-Host ("IMAGE 大小  : 0x{0:X}  头大小 0x{1:X}" -f $sizeImage, $sizeHeaders)
Write-Host ("文件标志    : {0}" -f ($fileChars -join ', '))
Write-Host ("DLL 标志    : 0x{0:X4}{1}" -f $dllChars, $(if ($dllChars -band 0x40) { '  (DYNAMIC_BASE/ASLR)' } else { '' }))

# ---- 段表 ----
$secOff = $opt + $sizeOpt
$sections = for ($i = 0; $i -lt $nSec; $i++) {
    $o = $secOff + $i * 40
    $name = AStr $o 8
    $vs = U32 ($o + 8); $va = U32 ($o + 12)
    $rs = U32 ($o + 16); $rp = U32 ($o + 20)
    $sc = U32 ($o + 36)
    # 熵
    $n = [Math]::Min($rs, $b.Length - $rp)
    $ent = 0.0
    if ($n -gt 0) {
        $hist = New-Object 'int[]' 256
        for ($k = $rp; $k -lt $rp + $n; $k++) { $hist[$b[$k]]++ }
        foreach ($c in $hist) { if ($c -gt 0) { $p = $c / $n; $ent -= $p * [Math]::Log($p, 2) } }
    }
    [pscustomobject]@{
        段名     = $name
        虚拟大小 = ('0x{0:X}' -f $vs)
        虚拟地址 = ('0x{0:X8}' -f $va)
        原始大小 = ('0x{0:X}' -f $rs)
        原始偏移 = ('0x{0:X}' -f $rp)
        熵       = [Math]::Round($ent, 2)
        可写     = [bool]($sc -band 0x80000000)
        可执行   = [bool]($sc -band 0x20000000)
        可读     = [bool]($sc -band 0x40000000)
    }
}

Write-Host "`n===== 段表 =====" -ForegroundColor Cyan
$sections | Format-Table -AutoSize | Out-String -Width 200 | Write-Host

# 数据目录（导入/导出/资源等）
$dirBase = $opt + 96
$dirNames = @('Export', 'Import', 'Resource', 'Exception', 'Security', 'Reloc', 'Debug', 'Arch', 'GlobalPtr',
    'TLS', 'LoadConfig', 'BoundImport', 'IAT', 'DelayImport', 'CLR', 'Reserved')
Write-Host "===== 数据目录（非零项）=====" -ForegroundColor Cyan
for ($i = 0; $i -lt 16; $i++) {
    $rva = U32 ($dirBase + $i * 8); $sz2 = U32 ($dirBase + $i * 8 + 4)
    if ($rva -ne 0 -or $sz2 -ne 0) { Write-Host ("  {0,-12} RVA=0x{1:X8} 大小=0x{2:X}" -f $dirNames[$i], $rva, $sz2) }
}

function Rva2Off([int]$rva) {
    foreach ($s in $sections) {
        $va = [Convert]::ToInt32($s.虚拟地址, 16)
        $vs = [Convert]::ToInt32($s.虚拟大小, 16)
        $rs = [Convert]::ToInt32($s.原始大小, 16)
        $rp = [Convert]::ToInt32($s.原始偏移, 16)
        $span = [Math]::Max($vs, $rs)
        if ($rva -ge $va -and $rva -lt ($va + $span)) { return ($rva - $va + $rp) }
    }
    return -1
}

# ---- 导入表 ----
$impRva = U32 ($dirBase + 1 * 8)
Write-Host "`n===== 导入 DLL =====" -ForegroundColor Cyan
if ($impRva -eq 0) { Write-Host "  （无导入表）" }
else {
    $o = Rva2Off $impRva
    $list = @()
    while ($true) {
        $oft = U32 $o; $nameRva = U32 ($o + 12); $ft = U32 ($o + 16)
        if ($oft -eq 0 -and $nameRva -eq 0 -and $ft -eq 0) { break }
        $nOff = Rva2Off $nameRva
        $dll = if ($nOff -ge 0) { AStr $nOff 64 } else { '?' }
        # 数函数个数
        $cnt = 0
        $tOff = if ($oft -ne 0) { Rva2Off $oft } else { Rva2Off $ft }
        if ($tOff -ge 0) {
            while ($true) {
                $v = U32 ($tOff + $cnt * 4)
                if ($v -eq 0) { break }
                $cnt++
                if ($cnt -gt 5000) { break }
            }
        }
        $list += [pscustomobject]@{ DLL = $dll; 函数数 = $cnt }
        $o += 20
        if ($list.Count -gt 60) { break }
    }
    $list | Format-Table -AutoSize | Out-String -Width 120 | Write-Host
}

# ---- 导出表 ----
$expRva = U32 ($dirBase + 0 * 8)
Write-Host "===== 导出表 =====" -ForegroundColor Cyan
if ($expRva -eq 0) { Write-Host "  （无导出，非 DLL）" }
else { Write-Host ("  RVA=0x{0:X}" -f $expRva) }

# ---- 资源段里扫字符串线索 ----
Write-Host "`n===== 段名里是否像加壳 =====" -ForegroundColor Cyan
$suspect = $sections | Where-Object { $_.段名 -match 'UPX|\.aspack|\.adata|\.nsp|PEC|\.pet|MPRESS|\.vmp|\.themida' }
if ($suspect) { $suspect | Format-Table 段名, 熵 -AutoSize | Out-String | Write-Host } else { Write-Host "  段名未见常见壳特征" }
$high = $sections | Where-Object { $_.熵 -gt 7.2 }
if ($high) { Write-Host "  ⚠ 高熵段（可能压缩/加密）："; $high | Format-Table 段名, 熵 -AutoSize | Out-String | Write-Host }
else { Write-Host "  无熵值 > 7.2 的段（无整段压缩迹象）" }
