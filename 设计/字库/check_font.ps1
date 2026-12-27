# 检查字库补丁是否在位：比对 PAK 内 SANGO.20 区段与补丁文件哈希
$patch = Join-Path $PSScriptRoot "SANGO.20"
$pak = "D:\Games\SG2\Sango2.PAK"
$off = 504175; $size = 832020
Write-Host "============================================"
Write-Host " 三国群英传2 MOD - 字库补丁状态检查"
Write-Host "============================================"
if (-not (Test-Path -LiteralPath $patch)) { Write-Host "[错误] 找不到补丁文件 SANGO.20"; Read-Host "按回车关闭" | Out-Null; exit 1 }
$ph = (Get-FileHash -LiteralPath $patch -Algorithm SHA256).Hash
$fs = [IO.File]::OpenRead($pak)
try {
    $buf = New-Object byte[] $size
    $fs.Position = $off
    $read = $fs.Read($buf, 0, $size)
} finally { $fs.Close() }
$sha = [Security.Cryptography.SHA256]::Create()
$gh = ([BitConverter]::ToString($sha.ComputeHash($buf)) -replace "-","")
Write-Host ("PAK 区段读取字节数: {0}" -f $read)
Write-Host ("补丁文件 SHA256 : {0}" -f $ph)
Write-Host ("PAK   区段 SHA256: {0}" -f $gh)
if ($ph -eq $gh) { Write-Host "[OK] PAK 内字库已是补字版本。" } else { Write-Host "[差异] PAK 内字库不是补字版本，请重跑 设计\字库补字.py 后做等长替换。" }
Read-Host "按回车关闭" | Out-Null
