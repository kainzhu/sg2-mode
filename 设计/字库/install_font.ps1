# 安装字库补丁：把补过字的 SANGO.20 放到游戏目录，走"外部文件优先"路径
$ErrorActionPreference = "Stop"
$src = Join-Path $PSScriptRoot "SANGO.20"
$game = "D:\Games\SG2"
Write-Host "============================================"
Write-Host " 三国群英传2 MOD - 字库补丁安装"
Write-Host "============================================"
if (-not (Test-Path -LiteralPath $src)) { Write-Host "[错误] 找不到补丁文件 SANGO.20"; Read-Host "按回车关闭" | Out-Null; exit 1 }
if (-not (Test-Path -LiteralPath (Join-Path $game "Sango2.exe"))) { Write-Host "[错误] 未找到游戏目录 $game"; Read-Host "按回车关闭" | Out-Null; exit 1 }
if (Get-Process -Name Sango2 -ErrorAction SilentlyContinue) { Write-Host "[错误] 游戏正在运行，请先完全退出"; Read-Host "按回车关闭" | Out-Null; exit 1 }
Copy-Item -LiteralPath $src -Destination (Join-Path $game "SANGO.20") -Force
$fonts = Join-Path $game "FONTS"
if (Test-Path -LiteralPath $fonts) { Copy-Item -LiteralPath $src -Destination (Join-Path $fonts "SANGO.20") -Force }
$h1 = (Get-FileHash -LiteralPath $src -Algorithm SHA256).Hash
$h2 = (Get-FileHash -LiteralPath (Join-Path $game "SANGO.20") -Algorithm SHA256).Hash
Write-Host "[完成] 已放置外部字库：$game\SANGO.20"
Write-Host "        哈希核对：$($h1 -eq $h2)"
Write-Host ""
Write-Host "现在启动游戏，看这些名字是否完整："
Write-Host "  甄宓 454 / 蔡琰 453 / 關統 417 / 阮籍 456 / 邊章 451"
Write-Host "  于扶羅 452 / 留贊 422 / 邴原 458 / 羊祜 411 / 王昶 402"
Write-Host ""
Write-Host "若名字仍然空白，说明游戏只读 PAK 内字库，需要改用 PAK 等长替换。"
Read-Host "按回车关闭" | Out-Null
