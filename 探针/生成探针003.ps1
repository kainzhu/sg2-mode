# 生成探针003.ps1 —— 决定性的容量测试：编号超过声明值 512，还能不能加武将
#
# 静态分析结论（见 侦察\PE_扩容上限.md）：
#   * INI 里的 TotalGeneral=512 读完即弃，全代码只有写入点一处引用
#   * 武将数据在"定长节点池 + 链表"里，池容量 1024 个，每节点 247 字节
#   → 理论上编号可以远大于 512
#
# 但可能存在别的按 SEQUENCE 索引的定长数组（存档、名册、部队编成），
# 所以用一组"跨过 512"的编号实测：
#   測試一 = 401、測試二 = 402、測試三 = 403      （512 以内，应该都行）
#   測試四 = 600、測試五 = 700                    （远超 512，关键变量）
#
# 判读：
#   五个全出现          → 512 彻底不作数，容量看节点池 1024，可加 624 个
#   只有前三出现        → 另有按 SEQUENCE 索引的 512 上限，需要继续找
#   全部不出现          → 装载方式被别的条件挡住了（例如编号连续性）

[CmdletBinding()]
param(
    [string]$Src = (Join-Path $PSScriptRoot '..\侦察\解包\TIMES1.INI'),
    [string]$OutProbe = (Join-Path $PSScriptRoot 'TIMES1_003.INI'),
    [string]$GameDir = 'D:\Games\SG2',
    [string]$AnchorName = '于禁',
    [string]$HomeCity = '許昌'
)

$ErrorActionPreference = 'Stop'
[Text.Encoding]::RegisterProvider([Text.CodePagesEncodingProvider]::Instance)
$big5 = [Text.Encoding]::GetEncoding(950)

# 编号 → 名字（全部 Big5 可编码）
# 注意：不要用 [ordered]@{401=...} —— OrderedDictionary 会把整数键当作位置索引，取值会得到空
$newGuys = @(
    [pscustomobject]@{ Seq = 401; Name = '測試一' }
    [pscustomobject]@{ Seq = 402; Name = '測試二' }
    [pscustomobject]@{ Seq = 403; Name = '測試三' }
    [pscustomobject]@{ Seq = 600; Name = '測試四' }
    [pscustomobject]@{ Seq = 700; Name = '測試五' }
)

$bytes = [IO.File]::ReadAllBytes($Src)
$text = $big5.GetString($bytes)

foreach ($g in $newGuys) {
    if (([regex]::Matches($text, "SEQUENCE=$($g.Seq)`r")).Count -ne 0) { throw "源文件已存在 SEQUENCE=$($g.Seq)" }
}

# 取锚点武将段作模板
$m = [regex]::Match($text, "(?s)\[GENERAL\]\r\n(SEQUENCE=\d+\r\nNAME=$AnchorName\r\n.*?)(?=\r\n\[GENERAL\])")
if (-not $m.Success) { throw "未定位到 $AnchorName 段" }
$tpl = $m.Groups[1].Value

$blocks = foreach ($g in $newGuys) {
    $b = $tpl -replace '(?m)^SEQUENCE=\d+', "SEQUENCE=$($g.Seq)"
    $b = $b -replace '(?m)^NAME=[^\r\n]*', "NAME=$($g.Name)"
    $b = $b -replace '(?m)^STR=\d+', 'STR=99'
    $b = $b -replace '(?m)^INT=\d+', 'INT=99'
    $b = $b -replace '(?m)^POS=[^\r\n]*', ('POS=' + (@($HomeCity) * 5 -join ' '))
    $b = $b -replace '(?m)^CITY=[^\r\n]*', "CITY=$HomeCity"
    $b = $b -replace '(?m)^Status=[^\r\n]*', 'Status=野'
    "`r`n[GENERAL]`r`n" + $b.TrimEnd()
}

# 锚点武将改名，作为"文件确实被读"的对照
$renamed = $tpl -replace '(?m)^NAME=[^\r\n]*', 'NAME=測試甲'
$text = $text.Substring(0, $m.Groups[1].Index) + $renamed + $text.Substring($m.Groups[1].Index + $m.Groups[1].Length)
$insertAt = $m.Groups[1].Index + $renamed.Length

# 全部插在锚点段之后（序列中部），绝不能放在末尾填充区之后
$text = $text.Insert($insertAt, ($blocks -join ''))

$outBytes = $big5.GetBytes($text)
if ($big5.GetString($outBytes) -ne $text) { throw "Big5 往返校验失败，拒绝写出" }
[IO.File]::WriteAllBytes($OutProbe, $outBytes)

$lf = ([regex]::Matches($text, "`n")).Count
$crlf = ([regex]::Matches($text, "`r`n")).Count
if ($lf -ne $crlf) { throw "行尾混合：LF=$lf CRLF=$crlf，拒绝写出" }

"探针003 已生成 : $OutProbe"
"  大小       : {0:N0} B（{1:+#;-#;0}）" -f $outBytes.Length, ($outBytes.Length - $bytes.Length)
"  GENERAL 段 : {0}（原件 401）" -f ([regex]::Matches($text, '\[GENERAL\]\r\n')).Count
"  新增武将   : " + (($newGuys | ForEach-Object { "$($_.Name)($($_.Seq))" }) -join '、')
"  对照       : $AnchorName → 測試甲"
"  插入位置   : 锚点段之后（序列中部）"
"  行尾校验   : LF=$lf CRLF=$crlf（一致）"

$target = Join-Path $GameDir 'TIMES1.INI'
Copy-Item -LiteralPath $OutProbe -Destination $target -Force
""
"已部署 : $target"
"  SHA256 : {0}" -f (Get-FileHash -LiteralPath $target -Algorithm SHA256).Hash
