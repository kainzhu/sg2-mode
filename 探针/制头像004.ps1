# 制头像004.ps1 —— 生成探针 004 的两张测试头像，并可部署到游戏目录（只增文件，不覆盖原版）
#
# 依据 侦察\SHP格式.md：100×120、16 位色、516 B 头 + 120 行 × 206 B
#   行内：u16 起点(0) + u16 终点(100) + 100×u16 像素 + u16 0xFFFF
#
# 注意：本脚本刻意不用"函数返回 byte[]"——PowerShell 会把数组展开成 Object[]，
#       后续写入会落到副本上（v1 踩过，导致整张图全 0）。全部改成顶层内联操作。
#
# 用法：
#   .\制头像004.ps1            # 只生成到 探针\头像004\
#   .\制头像004.ps1 -Deploy    # 同时复制到 D:\Games\SG2\SHAPE\FACE\

[CmdletBinding()]
param(
    [string]$Src = (Join-Path $PSScriptRoot '..\侦察\解包_贴图\SHAPE_FACE_FACE001.SHP'),
    [string]$OutDir = (Join-Path $PSScriptRoot '头像004'),
    [string]$GameDir = 'D:\Games\SG2',
    [switch]$Deploy
)

$ErrorActionPreference = 'Stop'
New-Item -ItemType Directory -Path $OutDir -Force | Out-Null

$W = 100
$H = 120
$ROWLEN = 206
$HEADER = 516
$TOTAL = $HEADER + $ROWLEN * $H   # 25,236

# ---------- 甲：FACE001 左上角涂红 ----------
[byte[]]$face1 = [IO.File]::ReadAllBytes((Resolve-Path -LiteralPath $Src).Path)
if ($face1.Length -ne $TOTAL) { throw "源文件长度异常：$($face1.Length)，预期 $TOTAL" }

$red = [uint16]0xF800
$corner = 30
for ($r = 0; $r -lt $corner; $r++) {
    $o = $HEADER + $r * $ROWLEN + 4
    for ($x = 0; $x -lt $corner; $x++) {
        $b = [BitConverter]::GetBytes($red)
        $face1[$o + $x * 2] = $b[0]
        $face1[$o + $x * 2 + 1] = $b[1]
    }
}
$face001 = Join-Path $OutDir 'FACE001.SHP'
[IO.File]::WriteAllBytes($face001, $face1)

# ---------- 乙：FACE401 全新编号，品红底 + 白框 ----------
[byte[]]$face401buf = [byte[]]::new($TOTAL)
$magic = [Text.Encoding]::ASCII.GetBytes('TLHS')
[Array]::Copy($magic, 0, $face401buf, 0, 4)
[Array]::Copy([BitConverter]::GetBytes([uint32]2), 0, $face401buf, 8, 4)
[Array]::Copy([BitConverter]::GetBytes([uint16]0xFFFF), 0, $face401buf, 16, 2)
[Array]::Copy([BitConverter]::GetBytes([uint32]$W), 0, $face401buf, 20, 4)
[Array]::Copy([BitConverter]::GetBytes([uint32]$H), 0, $face401buf, 24, 4)
for ($r = 0; $r -lt $H; $r++) {
    [Array]::Copy([BitConverter]::GetBytes([uint32]($HEADER + $r * $ROWLEN)), 0, $face401buf, 36 + $r * 4, 4)
}

$magenta = [uint16]0xF81F
$white = [uint16]0xFFFF
for ($r = 0; $r -lt $H; $r++) {
    $o = $HEADER + $r * $ROWLEN
    # 起点 0 / 终点 100
    $face401buf[$o] = 0; $face401buf[$o + 1] = 0
    $face401buf[$o + 2] = [byte]$W; $face401buf[$o + 3] = 0
    $borderRow = ($r -lt 6 -or $r -ge ($H - 6))
    for ($x = 0; $x -lt $W; $x++) {
        $isWhite = $borderRow -or ($x -lt 6) -or ($x -ge ($W - 6))
        $v = if ($isWhite) { $white } else { $magenta }
        $b = [BitConverter]::GetBytes($v)
        $face401buf[$o + 4 + $x * 2] = $b[0]
        $face401buf[$o + 4 + $x * 2 + 1] = $b[1]
    }
    $face401buf[$o + 204] = 0xFF
    $face401buf[$o + 205] = 0xFF
}
$face401 = Join-Path $OutDir 'FACE401.SHP'
[IO.File]::WriteAllBytes($face401, $face401buf)

# ---------- 自检：读回文件，逐项核 ----------
"自检："
foreach ($f in @($face001, $face401)) {
    [byte[]]$b = [IO.File]::ReadAllBytes($f)
    $lenOk = ($b.Length -eq $TOTAL)
    $magicOk = ([Text.Encoding]::ASCII.GetString($b, 0, 4) -eq 'TLHS')
    $wOk = ([BitConverter]::ToUInt32($b, 20) -eq $W)
    $hOk = ([BitConverter]::ToUInt32($b, 24) -eq $H)
    $ptrOk = $true
    for ($r = 0; $r -lt $H; $r++) {
        if ([BitConverter]::ToUInt32($b, 36 + $r * 4) -ne ($HEADER + $r * $ROWLEN)) { $ptrOk = $false; break }
    }
    $termOk = $true
    for ($r = 0; $r -lt $H; $r++) {
        if ([BitConverter]::ToUInt16($b, $HEADER + $r * $ROWLEN + 204) -ne 0xFFFF) { $termOk = $false; break }
    }
    $px00 = [BitConverter]::ToUInt16($b, $HEADER + 4)
    $pxMid = [BitConverter]::ToUInt16($b, $HEADER + 60 * $ROWLEN + 4 + 50 * 2)
    "  {0,-12} {1,6}B 头={2} 长={3} 宽高={4}/{5} 行指针={6} 行尾={7} 像素[0,0]=0x{8:X4} 像素[60,50]=0x{9:X4}" -f `
        (Split-Path $f -Leaf), $b.Length, $magicOk, $lenOk, $wOk, $hOk, $ptrOk, $termOk, $px00, $pxMid
}

if ($Deploy) {
    $dst = Join-Path $GameDir 'SHAPE\FACE'
    New-Item -ItemType Directory -Path $dst -Force | Out-Null
    Copy-Item -LiteralPath $face001 -Destination (Join-Path $dst 'FACE001.SHP') -Force
    Copy-Item -LiteralPath $face401 -Destination (Join-Path $dst 'FACE401.SHP') -Force
    ""
    "已部署 2 张头像 → $dst"
    Get-ChildItem -LiteralPath $dst | Select-Object Name, Length, @{n = 'SHA256'; e = { (Get-FileHash -LiteralPath $_.FullName -Algorithm SHA256).Hash.Substring(0, 12) } } | Format-Table -AutoSize | Out-String
}
