# 检查字库补丁是否在位：比对 PAK 内 SANGO.15 / SANGO.20 区段与补丁文件哈希
$pak = "D:\Games\SG2\Sango2.PAK"
$items = @(
    @{ Name = "SANGO.15"; Off = 88165;  Size = 416010 },
    @{ Name = "SANGO.20"; Off = 504175; Size = 832020 }
)
Write-Host "============================================"
Write-Host " 三国群英传2 MOD - 字库补丁状态检查"
Write-Host "============================================"
if (-not (Test-Path -LiteralPath $pak)) { Write-Host "[错误] 找不到 Sango2.PAK"; Read-Host "按回车关闭" | Out-Null; exit 1 }
try {
    $fs = [IO.File]::OpenRead($pak)
} catch {
    Write-Host "[错误] PAK 正被游戏占用，请先完全退出游戏再检查。"
    Read-Host "按回车关闭" | Out-Null
    exit 2
}
$sha = [Security.Cryptography.SHA256]::Create()
$allOk = $true
try {
    foreach ($it in $items) {
        $patch = Join-Path $PSScriptRoot $it.Name
        if (-not (Test-Path -LiteralPath $patch)) { Write-Host ("[错误] 缺少补丁文件 {0}" -f $it.Name); $allOk = $false; continue }
        $ph = (Get-FileHash -LiteralPath $patch -Algorithm SHA256).Hash
        $buf = New-Object byte[] $it.Size
        $fs.Position = $it.Off
        $read = $fs.Read($buf, 0, $it.Size)
        $gh = ([BitConverter]::ToString($sha.ComputeHash($buf)) -replace "-", "")
        Write-Host ("--- {0}  偏移 {1}  读取字节 {2}" -f $it.Name, $it.Off, $read)
        Write-Host ("    补丁文件 SHA256 : {0}" -f $ph)
        Write-Host ("    PAK 区段 SHA256 : {0}" -f $gh)
        if ($ph -eq $gh) { Write-Host "    [OK] 已在位" } else { Write-Host "    [差异] 不在位"; $allOk = $false }
    }
} finally { $fs.Close() }
Write-Host "============================================"
if ($allOk) { Write-Host "[OK] 两份字库均为补字版本。" } else { Write-Host "[差异] 存在不在位的字库，请重跑 设计\字库补字.py --apply。" }
Read-Host "按回车关闭" | Out-Null
