# 生成探针005.ps1 —— 头像路线测试，把两个信号压到同一屏
#
# 与 004 的区别：004 的甲信号要另找"丁奉"看，005 直接把 FACE001 挂到 測試二 身上，
# 这样 許昌 在野名单里三个人就是三个信号，一屏看完，不用跑两个界面。
#
#   測試一  FACE\FACE401  品红底白框  → 外部新增编号能不能加载
#   測試二  FACE\FACE001  红角（丁奉原脸被改）→ 外部文件能否覆盖 PAK 里已有的编号
#   測試三  FACE\FACE004  原样       → 对照组，证明其余武将没被牵连
#
# 用法：
#   .\生成探针005.ps1            # 只生成 探针\TIMES1_005.INI
#   .\生成探针005.ps1 -Deploy    # 同时覆盖 D:\Games\SG2\TIMES1.INI

[CmdletBinding()]
param(
    [string]$Src = (Join-Path $PSScriptRoot 'TIMES1_003.INI'),
    [string]$OutProbe = (Join-Path $PSScriptRoot 'TIMES1_005.INI'),
    [string]$GameDir = 'D:\Games\SG2',
    [switch]$Deploy
)

$ErrorActionPreference = 'Stop'
[Text.Encoding]::RegisterProvider([Text.CodePagesEncodingProvider]::Instance)
$big5 = [Text.Encoding]::GetEncoding(950)

$edits = @(
    [pscustomobject]@{ Name = '測試一'; Face = 'FACE\FACE401'; Why = '外部新增编号' }
    [pscustomobject]@{ Name = '測試二'; Face = 'FACE\FACE001'; Why = '外部覆盖原编号' }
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
    "  {0,-8} FACE: {1} → {2}   （{3}）" -f $e.Name, $old, $e.Face, $e.Why
}

if ($text.Length -ne $before) { throw "长度变了：$before → $($text.Length)，应保持一致" }

$outBytes = $big5.GetBytes($text)
if ($big5.GetString($outBytes) -ne $text) { throw "Big5 往返校验失败，拒绝写出" }

$lf = ([regex]::Matches($text, "`n")).Count
$crlf = ([regex]::Matches($text, "`r`n")).Count
if ($lf -ne $crlf) { throw "行尾混合：LF=$lf CRLF=$crlf，拒绝写出" }

$tailPad = [regex]::Match($text, '(\x20+)$').Groups[1].Length
if ($tailPad -lt 1000) { throw "末尾填充异常：$tailPad B" }

[IO.File]::WriteAllBytes($OutProbe, $outBytes)
"探针005 已生成 : $OutProbe"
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
    foreach ($f in 'FACE001.SHP', 'FACE401.SHP') {
        $p = Join-Path $GameDir "SHAPE\FACE\$f"
        if (Test-Path -LiteralPath $p) {
            "  头像 {0} : {1:N0} B  SHA256 {2}" -f $f, (Get-Item -LiteralPath $p).Length,
                (Get-FileHash -LiteralPath $p -Algorithm SHA256).Hash.Substring(0, 12)
        } else { "  头像 {0} : 缺失！先跑 制头像004.ps1 -Deploy" -f $f }
    }
}
