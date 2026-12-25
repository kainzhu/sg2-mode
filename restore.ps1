# restore.ps1 —— 一键还原工作副本到基线
# 用法：
#   pwsh -File .\restore.ps1              # 只校验，报告哪些文件被改过
#   pwsh -File .\restore.ps1 -Apply       # 从原件 SGQYZ2 覆盖回去，再校验
#
# 原件（只读，永不修改）： D:\Games\SGQYZ2
# 工作副本（随便折腾）：    D:\Games\SG2
# 基线基准：                .\基线清单_20261224.csv

[CmdletBinding()]
param(
    [switch]$Apply
)

$ErrorActionPreference = 'Stop'
$Pristine = 'D:\Games\SGQYZ2'
$Working  = 'D:\Games\SG2'
$Manifest = Join-Path $PSScriptRoot '基线清单_20261224.csv'

foreach ($p in @($Pristine, $Working)) {
    if (-not (Test-Path -LiteralPath $p)) { throw "路径不存在：$p" }
}
if (-not (Test-Path -LiteralPath $Manifest)) { throw "基线清单不存在：$Manifest" }

function Test-Baseline {
    param([string]$Root)

    $base = Import-Csv -LiteralPath $Manifest
    $result = foreach ($row in $base) {
        $full = Join-Path $Root $row.相对路径
        if (-not (Test-Path -LiteralPath $full)) {
            [pscustomobject]@{ 文件 = $row.相对路径; 状态 = '缺失'; 期望 = $row.SHA256; 实际 = '' }
            continue
        }
        $actual = (Get-FileHash -LiteralPath $full -Algorithm SHA256).Hash
        [pscustomobject]@{
            文件 = $row.相对路径
            状态 = if ($actual -eq $row.SHA256) { '一致' } else { '已改动' }
            期望 = $row.SHA256
            实际 = $actual
        }
    }

    # 基线之外、副本里多出来的文件（存档、log、临时文件都会落在这里）
    $known = $base.相对路径
    $extra = Get-ChildItem -LiteralPath $Root -Recurse -File -Force |
        ForEach-Object { $_.FullName.Substring($Root.Length).TrimStart('\') } |
        Where-Object { $known -notcontains $_ }

    return [pscustomobject]@{ 明细 = $result; 多余 = $extra }
}

if ($Apply) {
    Write-Host "== 从原件覆盖回工作副本 ==" -ForegroundColor Cyan
    robocopy $Pristine $Working /E /NFL /NDL /NJH /NJS /NP | Out-Null
    if ($LASTEXITCODE -ge 8) { throw "robocopy 失败，退出码 $LASTEXITCODE" }
}

$check = Test-Baseline -Root $Working
$check.明细 | Format-Table 文件, 状态 -AutoSize

$bad = @($check.明细 | Where-Object { $_.状态 -ne '一致' })
if ($bad.Count -eq 0) {
    Write-Host "✓ 全部 $(@($check.明细).Count) 个文件与基线一致" -ForegroundColor Green
} else {
    Write-Host "✗ $($bad.Count) 个文件与基线不一致" -ForegroundColor Red
    $bad | Format-List 文件, 期望, 实际
    if (-not $Apply) { Write-Host "需要还原就加 -Apply 参数再跑一次。" -ForegroundColor Yellow }
}

if ($check.多余.Count -gt 0) {
    Write-Host "副本里还有基线之外的 $(@($check.多余).Count) 个文件（存档/日志等，还原不会删它们）：" -ForegroundColor Yellow
    $check.多余 | ForEach-Object { Write-Host "  $_" }
}
