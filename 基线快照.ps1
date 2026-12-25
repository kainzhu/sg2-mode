# 基线快照.ps1 —— 把工作副本按「原件层 / 兼容层 / 存档层」三层重新拍一遍
# 用法：
#   pwsh -File .\基线快照.ps1                # 生成三份清单，并校验当前状态
#   pwsh -File .\基线快照.ps1 -Stamp 20261226
#
# 三层为什么要分开：
#   原件层 = 绿色包里的游戏数据。改它 = 改游戏，必须能 100% 退回原值。
#   兼容层 = 我们为了让游戏在 Win11 跑起来加的东西（dgVoodoo2 代理 + 启动器）。
#            游戏数据还原时不能把它一起冲掉，否则环境又坏。
#   存档层 = 玩家进度。永不参与还原；改动前单独备份，v2 扩容要做迁移。
#
# 不变式：SG2 目录下每个文件都必须落进三层之一，漏一个就是基线有洞。

[CmdletBinding()]
param(
    [string]$Stamp = (Get-Date -Format 'yyyyMMdd')
)

$ErrorActionPreference = 'Stop'

$Pristine = 'D:\Games\SGQYZ2'          # 原件（只读）
$Working  = 'D:\Games\SG2'             # 工作副本
$OutDir   = $PSScriptRoot

foreach ($p in @($Pristine, $Working)) {
    if (-not (Test-Path -LiteralPath $p)) { throw "路径不存在：$p" }
}

function Get-Row {
    param([string]$Root, [string]$Rel, [string]$Layer, [string]$Source, [string]$Owner, [string]$Restore, [string]$Note = '')
    $full = Join-Path $Root $Rel
    $i = Get-Item -LiteralPath $full -Force
    [pscustomobject]@{
        层级     = $Layer
        相对路径 = $Rel
        字节     = $i.Length
        修改时间 = $i.LastWriteTime.ToString('yyyy-MM-dd HH:mm:ss')
        SHA256   = (Get-FileHash -LiteralPath $full -Algorithm SHA256).Hash
        来源     = $Source
        归属     = $Owner
        还原策略 = $Restore
        备注     = $Note
    }
}

# ---------- 第一层：原件 ----------
$original = foreach ($f in (Get-ChildItem -LiteralPath $Pristine -Recurse -File | Sort-Object FullName)) {
    $rel = $f.FullName.Substring($Pristine.Length).TrimStart('\')
    Get-Row -Root $Working -Rel $rel -Layer '原件' `
        -Source '原绿色包 SGQYZ2' -Owner '原件-不可改' -Restore '从 SGQYZ2 覆盖'
}

# ---------- 第二层：兼容层 ----------
# 来源与归属写死在这里，新增兼容文件必须同步登记，否则会被查漏报出来
$compatMap = [ordered]@{
    'DDraw.dll'               = @{ Source = 'dgVoodoo2 87.8 MS\x86'; Owner = '兼容层-DirectDraw 代理'; Restore = '从 tools\dgVoodoo2\MS\x86 覆盖'; Note = '哈希与包内 x86 版一致，勿换 x64' }
    'dgVoodoo.conf'           = @{ Source = '自制'; Owner = '兼容层-配置'; Restore = '不自动还原，改动前先备份'; Note = '唯一一处会影响画面的可变配置，改过要登记' }
    'play.ps1'                = @{ Source = '自制'; Owner = '兼容层-启动器'; Restore = '不还原（属工具，纳入 git）'; Note = '三档分辨率切换 + 退出还原' }
    '启动游戏.cmd'            = @{ Source = '自制'; Owner = '兼容层-启动器'; Restore = '不还原（属工具，纳入 git）'; Note = '默认档 1600×1200' }
    '启动游戏-大画面.cmd'     = @{ Source = '自制'; Owner = '兼容层-启动器'; Restore = '不还原（属工具，纳入 git）'; Note = '2048×1536' }
    '启动游戏-铺满屏幕.cmd'   = @{ Source = '自制'; Owner = '兼容层-启动器'; Restore = '不还原（属工具，纳入 git）'; Note = '2880×1800' }
    'debug.log'               = @{ Source = '运行时生成'; Owner = '运行时日志'; Restore = '可随时删除'; Note = 'dgVoodoo 日志，不属基线，留作排障证据' }
}

$compat = foreach ($k in $compatMap.Keys) {
    $m = $compatMap[$k]
    if (-not (Test-Path -LiteralPath (Join-Path $Working $k))) {
        Write-Warning "兼容层文件缺失：$k"
        continue
    }
    Get-Row -Root $Working -Rel $k -Layer '兼容层' -Source $m.Source -Owner $m.Owner -Restore $m.Restore -Note $m.Note
}

# ---------- 第三层：存档 ----------
$saveDir = Join-Path $Working 'SAVES'
$saves = if (Test-Path -LiteralPath $saveDir) {
    foreach ($f in (Get-ChildItem -LiteralPath $saveDir -File | Sort-Object Name)) {
        Get-Row -Root $Working -Rel ("SAVES\" + $f.Name) -Layer '存档' `
            -Source '游戏内存档' -Owner '存档-可写' -Restore '永不自动还原，改动前单独备份' `
            -Note ("玩家进度；v2 扩容前需做迁移评估" )
    }
}

# ---------- 落盘 ----------
$files = @{
    '原件'   = Join-Path $OutDir "基线_原件_$Stamp.csv"
    '兼容层' = Join-Path $OutDir "基线_兼容层_$Stamp.csv"
    '存档'   = Join-Path $OutDir "基线_存档_$Stamp.csv"
}
$original | Export-Csv -LiteralPath $files['原件']   -NoTypeInformation -Encoding utf8BOM
$compat   | Export-Csv -LiteralPath $files['兼容层'] -NoTypeInformation -Encoding utf8BOM
$saves    | Export-Csv -LiteralPath $files['存档']   -NoTypeInformation -Encoding utf8BOM

# ---------- 校验 ----------
Write-Host "`n== 原件层：副本与原件逐项比对 ==" -ForegroundColor Cyan
$bad = 0
foreach ($r in $original) {
    $w = Join-Path $Working $r.相对路径
    $ok = (Test-Path -LiteralPath $w) -and ((Get-FileHash -LiteralPath $w -Algorithm SHA256).Hash -eq $r.SHA256)
    if (-not $ok) { $bad++; Write-Host "  ✗ 不一致：$($r.相对路径)" -ForegroundColor Red }
}
if ($bad -eq 0) { Write-Host "  ✓ $(@($original).Count) 个原件全部一致" -ForegroundColor Green }

# 查漏：SG2 下所有文件都应出现在三层清单里
$known = @($original.相对路径) + @($compat.相对路径) + @($saves.相对路径)
$all = Get-ChildItem -LiteralPath $Working -Recurse -File -Force |
    ForEach-Object { $_.FullName.Substring($Working.Length).TrimStart('\') }
$orphan = @($all | Where-Object { $known -notcontains $_ })

Write-Host "`n== 覆盖检查 ==" -ForegroundColor Cyan
Write-Host ("  副本文件 {0} 个 = 原件 {1} + 兼容层 {2} + 存档 {3}" -f $all.Count, @($original).Count, @($compat).Count, @($saves).Count)
if ($orphan.Count -eq 0) {
    Write-Host "  ✓ 无未归类文件，基线无洞" -ForegroundColor Green
} else {
    Write-Host "  ✗ 有 $($orphan.Count) 个文件不在任何一层里，需登记：" -ForegroundColor Red
    $orphan | ForEach-Object { Write-Host "    $_" }
}

Write-Host "`n清单已生成："
$files.Values | ForEach-Object { Write-Host "  $_" }
