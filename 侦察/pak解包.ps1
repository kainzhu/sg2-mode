# pak解包.ps1 —— 从 Sango2.PAK 按文件名取出单个/多个文件（只读 PAK）
#
# 用法：
#   .\pak解包.ps1 -Name TIMES1.INI
#   .\pak解包.ps1 -Name 'TIMES*.INI','SANGO.*'
#   .\pak解包.ps1 -Name 'SCRIPT\*' -OutDir '.\侦察\解包'
#
# 索引格式见 PAK结构.md：尾部定长 64 字节记录（u32 大小 / u32 偏移 / 16 保留 / 40 文件名）

[CmdletBinding()]
param(
    [Parameter(Mandatory)][string[]]$Name,
    [string]$Pak = 'D:\Games\SG2\Sango2.PAK',
    [string]$OutDir = (Join-Path $PSScriptRoot '解包')
)

$ErrorActionPreference = 'Stop'
if (-not (Test-Path -LiteralPath $OutDir)) { New-Item -ItemType Directory -Path $OutDir -Force | Out-Null }

$fs = [IO.File]::OpenRead($Pak)
$br = New-Object IO.BinaryReader($fs)
$null = $br.ReadBytes(4)
$count = $br.ReadUInt32()
$indexOff = $br.ReadUInt32()

# 先把索引读进内存（11,110 条 × 64B ≈ 711KB，很轻）
$fs.Seek($indexOff, 'Begin') | Out-Null
$index = New-Object System.Collections.Generic.List[object]
for ($i = 0; $i -lt $count; $i++) {
    $size = $br.ReadUInt32(); $off = $br.ReadUInt32(); $null = $br.ReadBytes(16)
    $n = [Text.Encoding]::ASCII.GetString($br.ReadBytes(40)).TrimEnd([char]0).Trim()
    $index.Add([pscustomobject]@{ 文件名 = $n; 大小 = $size; 偏移 = $off })
}

$hit = 0
foreach ($pat in $Name) {
    $matches2 = $index | Where-Object { $_.文件名 -like $pat }
    if (-not $matches2) { Write-Warning "未命中：$pat"; continue }
    foreach ($e in $matches2) {
        $target = Join-Path $OutDir ($e.文件名 -replace '\\', '_')
        $fs.Seek($e.偏移, 'Begin') | Out-Null
        $bytes = $br.ReadBytes([int]$e.大小)
        [IO.File]::WriteAllBytes($target, $bytes)
        $hit++
        # 与索引登记的大小自证
        $ok = if ($bytes.Length -eq $e.大小) { 'OK' } else { '长度不符!' }
        Write-Host ("  取出 {0,-32} {1,9:N0} B  @0x{2:X}  {3}" -f $e.文件名, $e.大小, $e.偏移, $ok)
    }
}
$br.Dispose(); $fs.Close()
Write-Host "`n共取出 $hit 个文件 → $OutDir"
