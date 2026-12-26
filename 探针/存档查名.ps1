# 存档查名.ps1 —— 从存档里直接确认武将是否被装载，不用进游戏找
#
# 原理：SANGO0x.SAV 中武将名以 Big5 明文存储（已在旧档验证：于禁位于 0x17750、關羽位于 0x32273）
# 用法：
#   & '.\存档查名.ps1'                     # 扫 SAVES 目录下所有存档
#   & '.\存档查名.ps1' -Slot 03            # 只查第三个槽
#   & '.\存档查名.ps1' -Names '關羽','測試甲'
[CmdletBinding()]
param(
    [string]$SaveDir = 'D:\Games\SG2\SAVES',
    [string]$Slot,
    [string[]]$Names = @('于禁', '關羽', '測試甲', '測試一', '測試二', '測試三', '測試四', '測試五')
)

$ErrorActionPreference = 'Stop'
[Text.Encoding]::RegisterProvider([Text.CodePagesEncodingProvider]::Instance)
$big5 = [Text.Encoding]::GetEncoding(950)

function Find-Big5Name {
    param([byte[]]$Bytes, [string]$Name)
    $pat = $big5.GetBytes($Name)
    $hits = New-Object System.Collections.Generic.List[int]
    for ($i = 0; $i -le $Bytes.Length - $pat.Length; $i++) {
        if ($Bytes[$i] -ne $pat[0]) { continue }
        $ok = $true
        for ($j = 1; $j -lt $pat.Length; $j++) {
            if ($Bytes[$i + $j] -ne $pat[$j]) { $ok = $false; break }
        }
        if ($ok) { $hits.Add($i) }
    }
    return $hits
}

$files = if ($Slot) {
    Get-ChildItem -LiteralPath $SaveDir -Filter "SANGO$Slot.SAV"
} else {
    Get-ChildItem -LiteralPath $SaveDir -Filter 'SANGO*.SAV'
}
if (-not $files) { throw "在 $SaveDir 下没找到存档文件" }

foreach ($f in $files) {
    $b = [IO.File]::ReadAllBytes($f.FullName)
    "===== $($f.Name)  ($($b.Length) B, $($f.LastWriteTime)) ====="
    foreach ($n in $Names) {
        $h = Find-Big5Name -Bytes $b -Name $n
        $off = if ($h.Count) { '偏移 ' + (($h | ForEach-Object { '0x{0:X}' -f $_ }) -join ', ') } else { '' }
        $mark = if ($h.Count) { '在' } else { '无' }
        "  {0,-3} {1,-7} {2}" -f $mark, $n, $off
    }
    ''
}
