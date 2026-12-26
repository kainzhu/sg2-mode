# 生成探针004.ps1 —— 头像路线测试（在 003 底座上只改两个 FACE 字段）
#
# 三个信号：
#   甲  外部 SHAPE\FACE\FACE001.SHP 涂红角 → 丁奉头像变红 = 贴图也"外部优先"
#       （由 制头像004.ps1 -Deploy 负责落地，本脚本不动 001 号武将）
#   乙  測試一 FACE: FACE\FACE004 → FACE\FACE401
#       出现品红白框图 = 新编号头像可加载
#   丙  測試二 FACE: FACE\FACE004 → FACE\FACE999
#       崩 = 每个号必须有图；黑框/空白 = 可容忍
#
# 用法：
#   .\生成探针004.ps1            # 只生成 探针\TIMES1_004.INI
#   .\生成探针004.ps1 -Deploy    # 同时覆盖 D:\Games\SG2\TIMES1.INI

[CmdletBinding()]
param(
    [string]$Src = (Join-Path $PSScriptRoot 'TIMES1_003.INI'),
    [string]$OutProbe = (Join-Path $PSScriptRoot 'TIMES1_004.INI'),
    [string]$GameDir = 'D:\Games\SG2',
    [switch]$Deploy
)

$ErrorActionPreference = 'Stop'
[Text.Encoding]::RegisterProvider([Text.CodePagesEncodingProvider]::Instance)
$big5 = [Text.Encoding]::GetEncoding(950)

$edits = @(
    [pscustomobject]@{ Name = '測試一'; Face = 'FACE\FACE401' }
    [pscustomobject]@{ Name = '測試二'; Face = 'FACE\FACE999' }
)

$bytes = [IO.File]::ReadAllBytes($Src)
$text = $big5.GetString($bytes)
$before = $text.Length

foreach ($e in $edits) {
    $pat = "(?s)\[GENERAL\]\r\n(SEQUENCE=\d+\r\nNAME=$($e.Name)\r\n.*?)(?=\r\n\[GENERAL\])"
    $m = [regex]::Match($text, $pat)
    if (-not $m.Success) { throw "未定位到 $($e.Name) 段" }
    $block = $m.Groups[1].Value
    $old = [regex]::Match($block, '(?m)^FACE=([^\r\n]*)').Groups[1].Value
    $newBlock = $block -replace '(?m)^FACE=[^\r\n]*', "FACE=$($e.Face)"
    if ($newBlock -eq $block) { throw "$($e.Name) 的 FACE 行未改动" }
    $text = $text.Substring(0, $m.Groups[1].Index) + $newBlock + $text.Substring($m.Groups[1].Index + $block.Length)
    "  {0,-8} FACE: {1} → {2}" -f $e.Name, $old, $e.Face
}

if ($text.Length -ne $before) { throw "长度变了：$before → $($text.Length)，应保持一致" }

$outBytes = $big5.GetBytes($text)
if ($big5.GetString($outBytes) -ne $text) { throw "Big5 往返校验失败，拒绝写出" }

$lf = ([regex]::Matches($text, "`n")).Count
$crlf = ([regex]::Matches($text, "`r`n")).Count
if ($lf -ne $crlf) { throw "行尾混合：LF=$lf CRLF=$crlf，拒绝写出" }

# 末尾填充必须还在
$tailPad = [regex]::Match($text, '(\x20+)$').Groups[1].Length
if ($tailPad -lt 1000) { throw "末尾填充异常：$tailPad B" }

[IO.File]::WriteAllBytes($OutProbe, $outBytes)
"探针004 已生成 : $OutProbe"
"  大小       : {0:N0} B（与底座同长）" -f $outBytes.Length
"  GENERAL 段 : {0}" -f ([regex]::Matches($text, '\[GENERAL\]\r\n')).Count
"  行尾校验   : LF=$lf CRLF=$crlf（一致）"
"  末尾填充   : {0:N0} B（保留）" -f $tailPad

if ($Deploy) {
    $target = Join-Path $GameDir 'TIMES1.INI'
    Copy-Item -LiteralPath $OutProbe -Destination $target -Force
    ""
    "已部署 : $target"
    "  SHA256 : {0}" -f (Get-FileHash -LiteralPath $target -Algorithm SHA256).Hash
}
