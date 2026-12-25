# pak侦察.ps1 —— 只读解析 Sango2.PAK 的文件索引
#
# 已知结构（实测推导，见 侦察\PAK结构.md）：
#   头 24 字节： 'PAKS' + u32 记录数 + u32 索引起始偏移 + u32 未知 + u32 保留
#   索引区：定长记录 64 字节 —— u32 文件大小 / u32 数据偏移 / 16 字节保留 / 40 字节 ASCII 文件名
#   数据区：从 0x18 起，紧接头部，按索引里的偏移直接取
#
# 本脚本做三件事：验证记录步长自洽、导出全量索引 CSV、统计扩展名分布
# 只读，不写游戏目录

[CmdletBinding()]
param(
    [string]$Pak = 'D:\Games\SG2\Sango2.PAK',
    [string]$OutCsv = (Join-Path $PSScriptRoot 'PAK索引.csv')
)

$ErrorActionPreference = 'Stop'
$len = (Get-Item -LiteralPath $Pak).Length
$fs = [IO.File]::OpenRead($Pak)
$rd = New-Object IO.BinaryReader($fs)

$magic = [Text.Encoding]::ASCII.GetString($rd.ReadBytes(4))
$count = $rd.ReadUInt32()
$indexOff = $rd.ReadUInt32()
$unknown = $rd.ReadUInt32()
$reserved = $rd.ReadUInt32()
$headerSize = 24

Write-Host "===== PAK 头部 =====" -ForegroundColor Cyan
Write-Host ("魔数        : {0}" -f $magic)
Write-Host ("声明记录数  : {0:N0}" -f $count)
Write-Host ("索引起始    : 0x{0:X} ({0:N0})" -f $indexOff)
Write-Host ("未知字段    : 0x{0:X} ({0:N0})" -f $unknown)
Write-Host ("保留字段    : 0x{0:X}" -f $reserved)
Write-Host ("数据区起点  : 0x{0:X}（头之后立即开始）" -f $headerSize)
Write-Host ("索引区长度  : {0:N0} 字节，除以 64 = {1:N2}" -f ($len - $indexOff), (($len - $indexOff) / 64))

# ---- 走索引 ----
$fs.Seek($indexOff, 'Begin') | Out-Null
$rows = New-Object System.Collections.Generic.List[object]
$pos = $indexOff
$bad = 0
while ($pos + 64 -le $len) {
    $size = $rd.ReadUInt32()
    $off = $rd.ReadUInt32()
    $null = $rd.ReadBytes(16)              # 保留
    $nameBytes = $rd.ReadBytes(40)
    $name = [Text.Encoding]::ASCII.GetString($nameBytes).TrimEnd([char]0).Trim()
    $pos += 64

    # 合法性：名字必须可打印、扩展名像样、范围落在数据区
    $nameOk = ($name -match '^[\x20-\x7E]{1,40}$')
    $rangeOk = ($off -ge $headerSize) -and (($off + $size) -le $indexOff + 64)
    if (-not ($nameOk -and $rangeOk)) { $bad++; if ($bad -le 3) { Write-Warning ("可疑记录 @0x{0:X}: size={1} off=0x{2:X} name='{3}'" -f ($pos-64), $size, $off, $name) } }

    $rows.Add([pscustomobject]@{
            序号     = $rows.Count
            文件名   = $name
            扩展名   = ([IO.Path]::GetExtension($name).TrimStart('.').ToUpper())
            大小     = $size
            偏移     = $off
            偏移HEX  = ('0x{0:X}' -f $off)
        })
}
$rd.Dispose(); $fs.Close()

Write-Host "`n===== 实测记录数 =====" -ForegroundColor Cyan
Write-Host ("解析出 {0:N0} 条记录（头里声明 {1:N0}），可疑 {2} 条" -f $rows.Count, $count, $bad)
Write-Host ("记录总长 = 64 × {0:N0} = {1:N0} 字节，索引区实际 {2:N0} 字节，差 {3} 字节" -f `
        $rows.Count, ($rows.Count * 64), ($len - $indexOff), (($len - $indexOff) - $rows.Count * 64))

# 自洽性：按偏移排序后，相邻文件应首尾相接
$sorted = $rows | Sort-Object 偏移
$gap = 0; $overlap = 0; $prevEnd = $headerSize
foreach ($r in $sorted) {
    if ($r.偏移 -gt $prevEnd) { $gap++ }
    elseif ($r.偏移 -lt $prevEnd) { $overlap++ }
    $prevEnd = $r.偏移 + $r.大小
}
Write-Host "`n===== 数据区自洽性 =====" -ForegroundColor Cyan
Write-Host ("按偏移排序后：有间隙 {0} 处，重叠 {1} 处，末尾收在 0x{2:X}（索引起点 0x{3:X}）" -f $gap, $overlap, $prevEnd, $indexOff)

Write-Host "`n===== 扩展名分布（Top 20）=====" -ForegroundColor Cyan
$rows | Group-Object 扩展名 | Sort-Object Count -Descending | Select-Object -First 20 |
    Format-Table Name, Count, @{n = '总字节'; e = { ($_.Group | Measure-Object 大小 -Sum).Sum } } -AutoSize |
    Out-String -Width 120 | Write-Host

Write-Host "===== INI 类文件（配置/数据表最可能在的地方）=====" -ForegroundColor Cyan
$rows | Where-Object { $_.扩展名 -eq 'INI' } | Format-Table 文件名, 大小, 偏移HEX -AutoSize | Out-String -Width 120 | Write-Host

Write-Host "===== 最大的 15 个文件 =====" -ForegroundColor Cyan
$rows | Sort-Object 大小 -Descending | Select-Object -First 15 |
    Format-Table 文件名, 大小, 偏移HEX -AutoSize | Out-String -Width 120 | Write-Host

$rows | Export-Csv -LiteralPath $OutCsv -NoTypeInformation -Encoding utf8BOM
Write-Host "`n索引已导出：$OutCsv"
