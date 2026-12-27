# 还原 PAK 内字库：把原厂备份区段写回 SANGO.15 / SANGO.20 位置
$pak = "D:\Games\SG2\Sango2.PAK"
$root = Split-Path (Split-Path $PSScriptRoot -Parent) -Parent
$items = @(
    @{ Name = "SANGO.15"; Off = 88165;  Size = 416010 },
    @{ Name = "SANGO.20"; Off = 504175; Size = 832020 }
)
Write-Host "============================================"
Write-Host " 三国群英传2 MOD - 还原 PAK 内字库"
Write-Host "============================================"
if (Get-Process -Name Sango2 -ErrorAction SilentlyContinue) { Write-Host "[错误] 游戏正在运行，请先完全退出"; Read-Host "按回车关闭" | Out-Null; exit 1 }
$bakDirNew = Join-Path $root "备份\字库补丁前_v2"
$bakOld20 = Join-Path $root "备份\字库补丁前_SANGO20.pak区段.bin"
$fs = [IO.File]::Open($pak, [IO.FileMode]::Open, [IO.FileAccess]::Write)
try {
    foreach ($it in $items) {
        $cand1 = Join-Path $bakDirNew ($it.Name + ".pak区段.bin")
        $cand2 = $bakOld20
        $src = $null
        if (Test-Path -LiteralPath $cand1) { $src = $cand1 }
        elseif ($it.Name -eq "SANGO.20" -and (Test-Path -LiteralPath $cand2)) { $src = $cand2 }
        if (-not $src) { Write-Host ("[跳过] 找不到 {0} 的原厂区段备份" -f $it.Name); continue }
        $bytes = [IO.File]::ReadAllBytes($src)
        if ($bytes.Length -ne $it.Size) { Write-Host ("[错误] {0} 备份大小不符: {1}" -f $it.Name, $bytes.Length); continue }
        $fs.Position = $it.Off
        $fs.Write($bytes, 0, $bytes.Length)
        $fs.Flush()
        Write-Host ("[完成] {0} 已写回原厂区段 {1} 字节（来源 {2}）" -f $it.Name, $bytes.Length, (Split-Path $src -Leaf))
    }
} finally { $fs.Close() }
Write-Host "        验证：运行 检查字库补丁.cmd，应显示为差异。"
Read-Host "按回车关闭" | Out-Null
