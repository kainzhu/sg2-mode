# 生成探针006.ps1 —— 头像路线测试，把两个信号压到同一屏
#
# 与 004 的区别：004 的甲信号要另找"丁奉"看，005 直接把 FACE001 挂到 測試二 身上，
# 这样 許昌 在野名单里三个人就是三个信号，一屏看完，不用跑两个界面。
#
#   張角(SEQUENCE=181)  FACE\FACE401  品红底白框 → 外部新增编号能不能加载
#   孫堅(SEQUENCE=135)  FACE\FACE001  红角丁奉脸 → 外部文件能否覆盖 PAK 已有编号
#   何進(SEQUENCE=065)  不动         → 对照组
#
# 判读位置：主菜单「新游戏」→ 时代「黃巾之亂」→ 「选择君主」界面，
#           光标停在 张角 看左下大头像是否变品红块；移到 孙坚 看是否出现红角。
#
# 用法：
#   .\生成探针006.ps1            # 只生成 探针\TIMES1_005.INI
#   .\生成探针006.ps1 -Deploy    # 同时覆盖 D:\Games\SG2\TIMES1.INI

[CmdletBinding()]
param(
    [string]$Src = (Join-Path $PSScriptRoot 'TIMES1_003.INI'),
    [string]$OutProbe = (Join-Path $PSScriptRoot 'TIMES1_006.INI'),
    [string]$GameDir = 'D:\Games\SG2',
    [switch]$Deploy
)

$ErrorActionPreference = 'Stop'
[Text.Encoding]::RegisterProvider([Text.CodePagesEncodingProvider]::Instance)
$big5 = [Text.Encoding]::GetEncoding(950)

# 006 的思路：直接改「君主」的脸，于是在 选择君主 界面就能看到信号，
# 不用开新局、不用进城找人。
$edits = @(
    [pscustomobject]@{ Name = '張角'; Face = 'FACE\FACE401'; Why = '应显示品红白框' }
    [pscustomobject]@{ Name = '孫堅'; Face = 'FACE\FACE001'; Why = '应显示红角人脸' }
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
"探针006 已生成 : $OutProbe"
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
