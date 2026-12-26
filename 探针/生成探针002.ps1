# 生成探针002.ps1 —— 001 只证明了"外部优先"，没证明"空位可用"。002 用来定位失败原因
#
# 001 的结果：改名的于禁变成了「測試甲」（外部 INI 被读），但末尾追加的第 402 段「測試乙」没出现
# 002 的三个信号（一次启动全部可见，都在 許昌 在野名单）：
#   甲：于禁(004) → 測試甲      对照，001 已证明会成立
#   丙：龔景(400) → 測試丙      最后一个原有段，挪到许昌，验证"文件尾部区域确实被解析"（预期成立）
#   乙：SEQUENCE=401 的新段      关键变量：改成插在文件中部（于禁之后），不再贴着末尾空格填充
#
# 结果判读：
#   乙出现        → 001 失败是"贴着末尾填充"这个位置问题，扩容路线可行
#   乙不出现      → 与位置无关，是装载数量上限（很可能 exe 里写死的 400），要去反汇编找常量
#
# 注意：龔景同时是 [KING] 里的北海君主名，所以所有修改都只在 [GENERAL] 段内定向进行，不能全局替换

[CmdletBinding()]
param(
    [string]$Src = (Join-Path $PSScriptRoot '..\侦察\解包\TIMES1.INI'),
    [string]$OutProbe = (Join-Path $PSScriptRoot 'TIMES1_002.INI'),
    [string]$GameDir = 'D:\Games\SG2'
)

$ErrorActionPreference = 'Stop'
[Text.Encoding]::RegisterProvider([Text.CodePagesEncodingProvider]::Instance)
$big5 = [Text.Encoding]::GetEncoding(950)

$bytes = [IO.File]::ReadAllBytes($Src)
$text = $big5.GetString($bytes)

if (([regex]::Matches($text, 'SEQUENCE=401')).Count -ne 0) { throw "源文件已存在 SEQUENCE=401，空号假设不成立" }

# --- 1. 先处理文件尾部：龔景(400) 改名 測試丙 并挪到许昌 ---
$last = [regex]::Match($text, '(?s)\[GENERAL\]\r\n(SEQUENCE=400\r\nNAME=龔景\r\n.*?)(?=\r\n +$)')
if (-not $last.Success) { throw "未定位到龔景(400)段" }
$p = $last.Groups[1].Value
$p = $p -replace '(?m)^NAME=[^\r\n]*', 'NAME=測試丙'
$p = $p -replace '(?m)^POS=[^\r\n]*', 'POS=許昌 許昌 許昌 許昌 許昌'
$p = $p -replace '(?m)^CITY=[^\r\n]*', 'CITY=許昌'
$p = $p -replace '(?m)^Status=[^\r\n]*', 'Status=野'
$text = $text.Substring(0, $last.Groups[1].Index) + $p + $text.Substring($last.Groups[1].Index + $last.Groups[1].Length)

# --- 2. 取于禁(004)段作模板，先克隆出 401 号新段 ---
$m = [regex]::Match($text, '(?s)\[GENERAL\]\r\n(SEQUENCE=004\r\nNAME=于禁\r\n.*?)(?=\r\n\[GENERAL\])')
if (-not $m.Success) { throw "未定位到于禁(004)段" }
$block = $m.Groups[1].Value
$block = $block -replace '(?m)^SEQUENCE=\d+', 'SEQUENCE=401'
$block = $block -replace '(?m)^NAME=[^\r\n]*', 'NAME=測試乙'
$block = $block -replace '(?m)^STR=\d+', 'STR=99'
$block = $block -replace '(?m)^INT=\d+', 'INT=99'
$block = $block -replace '(?m)^POS=[^\r\n]*', 'POS=許昌 許昌 許昌 許昌 許昌'
$block = $block -replace '(?m)^CITY=[^\r\n]*', 'CITY=許昌'
$block = $block -replace '(?m)^Status=[^\r\n]*', 'Status=野'

# --- 3. 于禁改名 測試甲（仅段内），并记录插入点 ---
$m2 = [regex]::Match($text, '(?s)\[GENERAL\]\r\n(SEQUENCE=004\r\nNAME=于禁\r\n.*?)(?=\r\n\[GENERAL\])')
if (-not $m2.Success) { throw "未定位到于禁段（改名阶段）" }
$ding = $m2.Groups[1].Value -replace '(?m)^NAME=[^\r\n]*', 'NAME=測試甲'
$text = $text.Substring(0, $m2.Groups[1].Index) + $ding + $text.Substring($m2.Groups[1].Index + $m2.Groups[1].Length)
$insertAt = $m2.Groups[1].Index + $ding.Length

# --- 4. 严格照原文件段间格式，在中部插入新段 ---
$text = $text.Insert($insertAt, "`r`n[GENERAL]`r`n" + $block)

$outBytes = $big5.GetBytes($text)
if ($big5.GetString($outBytes) -ne $text) { throw "Big5 往返校验失败，拒绝写出" }
[IO.File]::WriteAllBytes($OutProbe, $outBytes)

$cnt = ([regex]::Matches($text, '(?m)^\[GENERAL\]$')).Count
"探针002 已生成 : $OutProbe"
"  大小       : {0:N0} B（{1:+#;-#;0}）" -f $outBytes.Length, ($outBytes.Length - $bytes.Length)
"  GENERAL 段 : $cnt（原件 401，预期 402）"
"  插入位置   : 于禁(004) 段之后、兀突骨(005) 段之前 —— 文件中部"
"  改名       : 于禁→測試甲；龔景(400)→測試丙（并挪到許昌）"

$target = Join-Path $GameDir 'TIMES1.INI'
Copy-Item -LiteralPath $OutProbe -Destination $target -Force
""
"已部署 : $target"
"  SHA256 : {0}" -f (Get-FileHash -LiteralPath $target -Algorithm SHA256).Hash
