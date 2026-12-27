# 还原字库补丁：删掉外部 SANGO.20，游戏回落到 PAK 内原厂字库
$game = "D:\Games\SG2"
Write-Host "============================================"
Write-Host " 三国群英传2 MOD - 字库补丁还原"
Write-Host "============================================"
if (Get-Process -Name Sango2 -ErrorAction SilentlyContinue) { Write-Host "[错误] 游戏正在运行，请先完全退出"; Read-Host "按回车关闭" | Out-Null; exit 1 }
foreach ($p in @((Join-Path $game "SANGO.20"), (Join-Path $game "FONTS\SANGO.20"))) {
    if (Test-Path -LiteralPath $p) { Remove-Item -LiteralPath $p -Force; Write-Host "[删除] $p" }
}
Write-Host "[完成] 已还原，游戏使用 PAK 内原厂字库。"
Read-Host "按回车关闭" | Out-Null
