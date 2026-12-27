# -*- coding: utf-8 -*-
"""B4 头像风格一致性：抽 20 张原版头像与 20 张新头像拼对比图，并给出色板/笔触指标。

原版头像从 `Sango2.PAK` 里按 PAK 索引取 `SHAPE\\FACE\\FACE0xx.SHP`，用 `侦察\\shp_tool.decode` 解码；
新头像直接读已部署的 `D:\\Games\\SG2\\SHAPE\\FACE\\FACE4xx.SHP`（与项目内 SHP 同源）。
输出：`设计\\验收图\\头像风格对比.png` + `设计\\头像风格对比.md`
"""
from __future__ import annotations

import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "侦察"))
from shp_tool import decode  # noqa: E402

from PIL import Image, ImageDraw, ImageFont, ImageFilter  # noqa: E402

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
PAK = Path(r"D:\Games\SG2\Sango2.PAK")
CACHE = HERE / "头像" / "原版参考"
NEW_DIR = Path(r"D:\Games\SG2\SHAPE\FACE")
OUT_PNG = HERE / "验收图" / "头像风格对比.png"
OUT_MD = HERE / "头像风格对比.md"

# 原版抽样：每 20 号取一张，覆盖 001～381
ORIG = [1 + 20 * i for i in range(20)]
# 新头像抽样：覆盖 401 首号、460 末号，男女文武混合
NEW = [401, 402, 403, 405, 407, 409, 411, 413, 415, 417,
       420, 422, 424, 426, 428, 431, 444, 448, 452, 460]


def pak_index(pak: Path) -> dict[str, tuple[int, int]]:
    with pak.open("rb") as f:
        head = f.read(24)
        if head[:4] != b"PAKS":
            raise ValueError("不是 PAK")
        count, idx_off = struct.unpack_from("<II", head, 4)
        f.seek(idx_off)
        raw = f.read(count * 64)
    out = {}
    for i in range(count):
        rec = raw[i * 64:(i + 1) * 64]
        size, off = struct.unpack_from("<II", rec, 0)
        name = rec[0x18:0x18 + 40].split(b"\x00")[0].decode("latin1")
        out[name.upper()] = (off, size)
    return out


def extract(pak: Path, index: dict, name: str, dest: Path) -> Path:
    if dest.exists() and dest.stat().st_size > 0:
        return dest
    key = name.upper()
    if key not in index:
        raise KeyError(f"PAK 内没有 {name}")
    off, size = index[key]
    dest.parent.mkdir(parents=True, exist_ok=True)
    with pak.open("rb") as f:
        f.seek(off)
        dest.write_bytes(f.read(size))
    return dest


def metrics(img: Image.Image) -> dict:
    rgb = img.convert("RGB")
    small = rgb.resize((40, 48))
    px = list(small.getdata())
    n = len(px)
    r = sum(p[0] for p in px) / n
    g = sum(p[1] for p in px) / n
    b = sum(p[2] for p in px) / n
    mx = [max(p) for p in px]
    mn = [min(p) for p in px]
    val = sum(mx) / n
    sat = sum((m - q) / m * 255 if m else 0 for m, q in zip(mx, mn)) / n
    gray = rgb.convert("L")
    edges = gray.filter(ImageFilter.FIND_EDGES)
    ep = list(edges.getdata())
    edge = sum(ep) / len(ep)
    colors = len(set(px))
    return {"r": r, "g": g, "b": b, "val": val, "sat": sat, "edge": edge, "colors": colors}


def main() -> None:
    idx = pak_index(PAK)
    font = ImageFont.truetype(r"C:\Windows\Fonts\msyh.ttc", 14)
    small_font = ImageFont.truetype(r"C:\Windows\Fonts\msyh.ttc", 11)

    SCALE = 1.6
    TW, TH = int(100 * SCALE), int(120 * SCALE)
    LAB = 16
    tiles_orig, tiles_new = [], []
    for seq in ORIG:
        p = extract(PAK, idx, rf"SHAPE\FACE\FACE{seq:03d}.SHP", CACHE / f"FACE{seq:03d}.SHP")
        img, _ = decode(str(p))
        tiles_orig.append((f"原{seq:03d}", img))
    for seq in NEW:
        p = NEW_DIR / f"FACE{seq}.SHP"
        img, _ = decode(str(p))
        tiles_new.append((f"新{seq}", img))

    sheet = Image.new("RGB", (len(tiles_orig) * TW, 2 * (TH + LAB) + 26), (26, 26, 30))
    dr = ImageDraw.Draw(sheet)
    dr.text((6, 4), "上排：原版 20 张（FACE001,021,…,381）　下排：新增 20 张（401–460 抽样）",
            font=font, fill=(240, 240, 240))
    for row, tiles in enumerate((tiles_orig, tiles_new)):
        for i, (label, img) in enumerate(tiles):
            x = i * TW
            y = 22 + row * (TH + LAB)
            sheet.paste(img.convert("RGB").resize((TW, TH), Image.LANCZOS), (x, y))
            dr.text((x + 2, y + TH + 1), label, font=small_font, fill=(225, 225, 225))
    OUT_PNG.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(OUT_PNG)

    mo = [metrics(img) for _, img in tiles_orig]
    mn = [metrics(img) for _, img in tiles_new]

    def avg(ms, k):
        return sum(m[k] for m in ms) / len(ms)

    keys = [("val", "平均明度"), ("sat", "平均饱和度"), ("edge", "边缘强度（笔触锐度）"),
            ("colors", "40×48 缩放后色数"), ("r", "R 均值"), ("g", "G 均值"), ("b", "B 均值")]
    lines = ["# B4 头像风格一致性对照\n",
             f"样本：原版 20 张（每 20 号抽 1，{ORIG[0]:03d}–{ORIG[-1]:03d}）；新增 20 张（覆盖 401/460 及男女文武）。",
             "指标在 40×48 缩略图上统计，边缘强度用 3×3 拉普拉斯类滤波后的平均灰度，用来间接衡量笔触锐度。\n",
             "| 指标 | 原版均值 | 新人均值 | 差异 | 判读 |",
             "|---|---|---|---|---|"]
    for k, name in keys:
        a, b = avg(mo, k), avg(mn, k)
        d = b - a
        pct = d / a * 100 if a else 0
        verdict = "接近" if abs(pct) <= 12 else ("新人偏高" if d > 0 else "新人偏低")
        lines.append("| %s | %.1f | %.1f | %+.1f（%+.0f%%） | %s |" % (name, a, b, d, pct, verdict))
    lo = min(m["val"] for m in mo), max(m["val"] for m in mo)
    ln = min(m["val"] for m in mn), max(m["val"] for m in mn)
    lines += ["", f"明度区间：原版 {lo[0]:.0f}–{lo[1]:.0f}，新人 {ln[0]:.0f}–{ln[1]:.0f}。", ""]
    OUT_MD.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"写出 {OUT_PNG}")
    print(f"写出 {OUT_MD}")
    for line in lines[-12:]:
        print(line)


if __name__ == "__main__":
    main()
