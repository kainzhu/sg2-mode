# 生成探针.ps1 —— 造一份带两个信号的 TIMES1.INI，放到游戏目录验证外部优先级与空位可用性
#
# 信号 A：把 [GENERAL] 里 SEQUENCE=004 的「于禁」改名「測試甲」（于禁 黄巾之乱 在 許昌 在野）
#         → 若游戏里看到新名字，证明“外部 INI 优先于 PAK”成立
# 信号 B：在文件末尾追加一段 [GENERAL]，SEQUENCE=401（512 个位里第一个空号），同样放在 許昌 在野
#         → 若game里多出「測試乙」，证明空位可直接启用，不必动 exe
#
# 三种结果各自对应不同结论（见 探针\探针说明.md）
# 回滚：删掉 D:\Games\SG2\TIMES1.INI 即可，PAK 原件从未被改动

[CmdletBinding()]
param(
    [string]$Src = (Join-Path $PSScriptRoot '..\侦察\解包\TIMES1.INI'),
    [string]$OutProbe = (Join-Path $PSScriptRoot 'TIMES1.INI'),
    [string]$GameDir = 'D:\Games\SG2',
    [string]$TargetName = '于禁',
    [string]$RenameTo = '測試甲',
    [string]$NewName = '測試乙',
    [int]$NewSeq = 401,
    [string]$HomeCity = '許昌'
)

$ErrorActionPreference = 'Stop'
[Text.Encoding]::RegisterProvider([Text.CodePagesEncodingProvider]::Instance)
$big5 = [Text.Encoding]::GetEncoding(950)

$bytes = [IO.File]::ReadAllBytes($Src)
$text = $big5.GetString($bytes)

if (([regex]::Matches($text, "NAME=$TargetName")).Count -ne 1) { throw "「$TargetName」出现次数不为 1，源文件与预期不符" }
if (([regex]::Matches($text, "SEQUENCE=$NewSeq")).Count -ne 0) { throw "源文件里已存在 SEQUENCE=$NewSeq，空号假设不成立" }

# 取目标武将整段作为新武将模板
$ms = [regex]::Matches($text, '(?s)\[GENERAL\](.*?)(?=\r\n\[|\z)')
$tpl = $null
foreach ($m in $ms) { if ($m.Groups[1].Value -match "NAME=$TargetName") { $tpl = $m.Groups[1].Value; break } }
if (-not $tpl) { throw "未找到 $TargetName 所在段" }

# 信号 A：改现役武将名
$text = $text -replace "NAME=$TargetName", "NAME=$RenameTo"

# 信号 B：克隆模板成空号新武将，放在同一座城的在野名单
$newBlock = $tpl -replace '(?m)^SEQUENCE=\d+', "SEQUENCE=$NewSeq"
$newBlock = $newBlock -replace "(?m)^NAME=.+$", "NAME=$NewName"
$newBlock = $newBlock -replace '(?m)^STR=\d+', 'STR=99'
$newBlock = $newBlock -replace '(?m)^INT=\d+', 'INT=99'
$newBlock = $newBlock -replace '(?m)^POS=(.+)$', ('POS=' + (@($HomeCity) * 5 -join ' '))
$newBlock = $newBlock -replace '(?m)^CITY=.+$', "CITY=$HomeCity"
$newBlock = $newBlock -replace '(?m)^Status=.+$', 'Status=野'
$newBlock = $newBlock.TrimEnd()

# 末尾有约 2KB 空格填充，插入新段时必须保留它，避免引入无关差异
$padStart = $text.Length
while ($padStart -gt 0 -and [char]::IsWhiteSpace($text[$padStart - 1])) { $padStart-- }
$padding = $text.Substring($padStart)
$text = $text.Substring(0, $padStart) + "`r`n" + '[GENERAL]' + "`r`n" + $newBlock + "`r`n" + $padding

# 用 Big5 写回并做往返校验：解回来必须与写入前一致，否则有字被替换成 '?'
$outBytes = $big5.GetBytes($text)
if ($big5.GetString($outBytes) -ne $text) {
    throw "Big5 往返校验失败：文本含 Big5 无法表示的字符，拒绝写出"
}

[IO.File]::WriteAllBytes($OutProbe, $outBytes)

"探针文件已生成 : $OutProbe"
"  原始大小     : {0:N0} B" -f $bytes.Length
"  探针大小     : {0:N0} B（{1:+#;-#;0}）" -f $outBytes.Length, ($outBytes.Length - $bytes.Length)
"  末尾填充     : {0:N0} B（原样保留）" -f $padding.Length
"  往返校验     : 通过（Big5 无字符丢失）"

# 部署到游戏目录
$target = Join-Path $GameDir 'TIMES1.INI'
if (Test-Path -LiteralPath $target) {
    Copy-Item -LiteralPath $target -Destination ($target + '.bak') -Force
    "已把上一版备份为 : $target.bak"
}
Copy-Item -LiteralPath $OutProbe -Destination $target -Force

""
"已部署 : $target"
"  大小   : {0:N0} B" -f (Get-Item -LiteralPath $target).Length
"  SHA256 : {0}" -f (Get-FileHash -LiteralPath $target -Algorithm SHA256).Hash
""
"验证方法：启动游戏 → 新开一局「黃巾之亂」→ 查看 許昌 城的在野武将"
"  「$RenameTo」（原 $TargetName）出现 → 信号 A 成立：外部 INI 优先于 PAK"
"  「$NewName」（SEQUENCE=$NewSeq）出现 → 信号 B 成立：空位可直接启用"
"回滚：删除 $target 即可，PAK 原件未被改动"
