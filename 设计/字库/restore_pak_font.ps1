# 还原 PAK 内字库：把备份区段写回 SANGO.20 位置
$bak = "D:\SPACE-LIFE\家庭收藏\下学记\自制三国群英传2Mod\备份\字库补丁前_SANGO20.pak区段.bin"
$pak = "D:\Games\SG2\Sango2.PAK"
$off = 504175
Write-Host "============================================"
Write-Host " 三国群英传2 MOD - 还原 PAK 内字库"
Write-Host "============================================"
if (Get-Process -Name Sango2 -ErrorAction SilentlyContinue) { Write-Host "[错误] 游戏正在运行，请先完全退出"; Read-Host "按回车关闭" | Out-Null; exit 1 }
if (-not (Test-Path -LiteralPath $bak)) { Write-Host "[错误] 找不到备份区段: $bak"; Read-Host "按回车关闭" | Out-Null; exit 1 }
$bytes = [IO.File]::ReadAllBytes($bak)
$fs = [IO.File]::Open($pak, [IO.FileMode]::Open, [IO.FileAccess]::Write)
try { $fs.Position = $off; $fs.Write($bytes, 0, $bytes.Length); $fs.Flush() } finally { $fs.Close() }
Write-Host ("[完成] 已写回原厂字库区段 {0} 字节。" -f $bytes.Length)
Write-Host "        验证：运行 检查字库补丁.cmd，应显示为差异。"
Read-Host "按回车关闭" | Out-Null
