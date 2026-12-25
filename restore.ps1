# restore.ps1 v2 —— 分层校验与还原
#
# 用法：
#   .\restore.ps1                     # 默认：校验三层（原件 / 兼容层 / 存档），只报告不改动
#   .\restore.ps1 -Apply 原件          # 只把原件层退回绿色包原值（兼容层与存档不动）
#   .\restore.ps1 -Apply 兼容层        # 只把兼容层退回 兼容层源\ 与 dgVoodoo2 原包
#   .\restore.ps1 -BackupSaves        # 备份全部存档到 存档备份\<时间戳>\
#
# 为什么不沿用"从原件整目录覆盖"：
#   一旦改过 dgVoodoo.conf 之类兼容层文件，整目录覆盖会把它一起冲掉，环境又坏。
#   而且覆盖前不备份，你根本看不到自己被冲掉的是哪个字节——D1 微改动实验正需要看这个。
#
# 铁律：存档永不自动还原。

[CmdletBinding()]
param(
    [ValidateSet('原件', '兼容层')][string]$Apply,
    [switch]$BackupSaves
)

$ErrorActionPreference = 'Stop'

$Repo         = $PSScriptRoot
$Pristine     = 'D:\Games\SGQYZ2'                                   # 原绿色包（只读）
$Working      = 'D:\Games\SG2'                                      # 工作副本
$CompatSrc    = Join-Path $Repo '兼容层源'                            # 兼容层文本文件的正本
$ToolDDraw    = Join-Path $Repo 'tools\dgVoodoo2\MS\x86\DDraw.dll'    # 兼容层二进制正本
$RecycleRoot  = Join-Path $Repo '_回收'                              # 被覆盖的旧文件都留在这里
$SaveBackup   = Join-Path $Repo '存档备份'
$Stamp        = Get-Date -Format 'yyyyMMdd-HHmmss'

if (-not (Test-Path -LiteralPath $Working)) { throw "工作副本不存在：$Working" }

# ---------------- 基础函数 ----------------

function Get-LatestManifest {
    param([string]$Layer)
    $f = Get-ChildItem -LiteralPath $Repo -Filter "基线_${Layer}_*.csv" |
        Sort-Object Name -Descending | Select-Object -First 1
    if (-not $f) { throw "找不到 基线_${Layer}_*.csv，先跑一次 基线快照.ps1" }
    return $f.FullName
}

function Get-LayerRows {
    param([string]$Layer)
    Import-Csv -LiteralPath (Get-LatestManifest $Layer)
}

function Get-FileState {
    param([string]$Root, $Row)
    $full = Join-Path $Root $Row.相对路径
    if (-not (Test-Path -LiteralPath $full)) { return '缺失' }
    $h = (Get-FileHash -LiteralPath $full -Algorithm SHA256).Hash
    if ($h -eq $Row.SHA256) { return '一致' }
    return '已改动'
}

function Save-Aside {
    # 覆盖前把现有文件按原相对路径留到 _回收\<时间戳>\，保留原字节供事后比对
    param([string]$Rel)
    $src = Join-Path $Working $Rel
    if (-not (Test-Path -LiteralPath $src)) { return }
    $dst = Join-Path (Join-Path $RecycleRoot $Stamp) $Rel
    $dir = Split-Path -Parent $dst
    if (-not (Test-Path -LiteralPath $dir)) { New-Item -ItemType Directory -Path $dir -Force | Out-Null }
    Copy-Item -LiteralPath $src -Destination $dst -Force
}

function Write-LayerTable {
    param([string]$Layer)
    $rows = Get-LayerRows $Layer
    $out = foreach ($r in $rows) {
        [pscustomobject]@{
            文件 = $r.相对路径
            归属 = $r.归属
            状态 = Get-FileState -Root $Working -Row $r
            还原 = $r.还原策略
        }
    }
    Write-Host "`n【$Layer 层】$($out.Count) 项" -ForegroundColor Cyan
    $out | Format-Table -AutoSize | Out-String -Width 200 | Write-Host
    return $out
}

# ---------------- 校验 ----------------

Write-LayerTable '原件'   | Out-Null
Write-LayerTable '兼容层' | Out-Null
Write-LayerTable '存档'   | Out-Null

# 查漏：副本里所有文件都应落在三层之内
$known = @()
foreach ($layer in '原件', '兼容层', '存档') { $known += (Get-LayerRows $layer).相对路径 }
$all = Get-ChildItem -LiteralPath $Working -Recurse -File -Force |
    ForEach-Object { $_.FullName.Substring($Working.Length).TrimStart('\') }
$orphan = @($all | Where-Object { $known -notcontains $_ })

if ($orphan.Count -eq 0) {
    Write-Host "`n✓ 覆盖完整：$($all.Count) 个文件 = 原件 $((Get-LayerRows '原件').Count) + 兼容层 $((Get-LayerRows '兼容层').Count) + 存档 $((Get-LayerRows '存档').Count)，无未归类文件" -ForegroundColor Green
}
else {
    Write-Host "`n⚠ 有 $($orphan.Count) 个文件不在任何一层里（新增文件需登记到基线）：" -ForegroundColor Yellow
    $orphan | ForEach-Object { Write-Host "    $_" }
}

# ---------------- 存档备份 ----------------

if ($BackupSaves) {
    $saveDir = Join-Path $Working 'SAVES'
    if (Test-Path -LiteralPath $saveDir) {
        $dst = Join-Path $SaveBackup $Stamp
        New-Item -ItemType Directory -Path $dst -Force | Out-Null
        $rows = foreach ($f in (Get-ChildItem -LiteralPath $saveDir -File)) {
            Copy-Item -LiteralPath $f.FullName -Destination (Join-Path $dst $f.Name) -Force
            [pscustomobject]@{
                文件     = $f.Name
                字节     = $f.Length
                修改时间 = $f.LastWriteTime.ToString('yyyy-MM-dd HH:mm:ss')
                SHA256   = (Get-FileHash -LiteralPath $f.FullName -Algorithm SHA256).Hash
            }
        }
        $rows | Export-Csv -LiteralPath (Join-Path $dst '存档备份清单.csv') -NoTypeInformation -Encoding utf8BOM
        Write-Host "`n✓ 存档已备份 $($rows.Count) 份 → 存档备份\$Stamp\" -ForegroundColor Green
        $rows | Format-Table 文件, 字节, SHA256 -AutoSize | Out-String -Width 200 | Write-Host
    }
    else { Write-Host "`n（无 SAVES 目录，跳过存档备份）" -ForegroundColor Yellow }
}

# ---------------- 还原 ----------------

if ($Apply -eq '原件') {
    Write-Host "`n== 还原原件层（兼容层、存档不动）==" -ForegroundColor Cyan
    $todo = @(Get-LayerRows '原件' | Where-Object { (Get-FileState -Root $Working -Row $_) -ne '一致' })
    if ($todo.Count -eq 0) { Write-Host "  本来就全是原值，无需还原" }
    foreach ($r in $todo) {
        $src = Join-Path $Pristine $r.相对路径
        if (-not (Test-Path -LiteralPath $src)) { Write-Host "  ✗ 原件缺失：$($r.相对路径)" -ForegroundColor Red; continue }
        Save-Aside $r.相对路径
        Copy-Item -LiteralPath $src -Destination (Join-Path $Working $r.相对路径) -Force
        Write-Host "  ↺ 已还原：$($r.相对路径)"
    }
    if ($todo.Count -gt 0) { Write-Host "  被覆盖的旧字节已留底：_回收\$Stamp\" -ForegroundColor DarkGray }
}

if ($Apply -eq '兼容层') {
    Write-Host "`n== 还原兼容层（原件、存档不动）==" -ForegroundColor Cyan
    $todo = @(Get-LayerRows '兼容层' | Where-Object {
            $_.归属 -notmatch '运行时日志' -and (Get-FileState -Root $Working -Row $_) -ne '一致'
        })
    if ($todo.Count -eq 0) { Write-Host "  本来就全是原值，无需还原" }
    foreach ($r in $todo) {
        $name = $r.相对路径
        $src = switch ($name) {
            'DDraw.dll' { $ToolDDraw }
            default { Join-Path $CompatSrc $name }
        }
        if (-not (Test-Path -LiteralPath $src)) { Write-Host "  ✗ 正本缺失，跳过：$name（找不到 $src）" -ForegroundColor Red; continue }
        # 正本必须先自证：哈希对不上就不能覆盖，否则等于把环境悄悄换成未知版本
        $srcHash = (Get-FileHash -LiteralPath $src -Algorithm SHA256).Hash
        if ($srcHash -ne $r.SHA256) {
            Write-Host "  ✗ 正本哈希与基线不符，拒绝覆盖：$name" -ForegroundColor Red
            Write-Host "     基线 $($r.SHA256)" -ForegroundColor DarkGray
            Write-Host "     正本 $srcHash" -ForegroundColor DarkGray
            continue
        }
        Save-Aside $name
        Copy-Item -LiteralPath $src -Destination (Join-Path $Working $name) -Force
        Write-Host "  ↺ 已还原：$name"
    }
    if ($todo.Count -gt 0) { Write-Host "  被覆盖的旧字节已留底：_回收\$Stamp\" -ForegroundColor DarkGray }
}

# ---------------- 复检 ----------------

$bad = @()
foreach ($layer in '原件', '兼容层', '存档') {
    foreach ($r in (Get-LayerRows $layer)) {
        $s = Get-FileState -Root $Working -Row $r
        if ($s -ne '一致') { $bad += [pscustomobject]@{ 层级 = $layer; 文件 = $r.相对路径; 状态 = $s } }
    }
}

if ($bad.Count -eq 0) {
    Write-Host "`n✓ 三层全部与基线一致" -ForegroundColor Green
    exit 0
}

Write-Host "`n✗ $($bad.Count) 项与基线不一致：" -ForegroundColor Red
$bad | Format-Table -AutoSize | Out-String -Width 200 | Write-Host
if (-not $Apply) {
    Write-Host "  还原原件层： .\restore.ps1 -Apply 原件" -ForegroundColor Yellow
    Write-Host "  还原兼容层： .\restore.ps1 -Apply 兼容层" -ForegroundColor Yellow
}
exit 1
