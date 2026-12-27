# -*- coding: utf-8 -*-
"""B4 头像统一调色：把新增 60 张头像的明度/色温向原版靠拢，输出可部署副本。

只在副本上作业，不动已部署文件：
  输入 `D:\\Games\\SG2\\SHAPE\\FACE\\FACE4xx.SHP`（= 当前版本）
  输出 `设计\\头像\\调色\\png\\FACE4xx.png` 与 `设计\\头像\\调色\\SHP\\FACE4xx.SHP`

做法（不加任何选区掩膜，避免色斑）：
  1) 用 20 张原版头像统计整体与「暗部（亮度最低 25% 像素）」的平均 RGB；
  2) 每张新头像按 0.7 比例向原版整体均值靠（保留个人肤色差异）；
  3) 暗部提亮：按亮度给权重，越暗抬得越多，同时给暗部加一点蓝，还原原版偏冷的天光；
  4) 整体饱和度按原版人物/整体水平适度回调。
复核指标写回 `设计\\头像风格对比.md`，并出「原版 / 调色前 / 调色后」三排对比图。
"""
from __future__ import annotations

import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "侦察"))
from shp_tool import decode, encode  # noqa: E402

from PIL import Image, ImageDraw, ImageFont  # noqa: E402

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
PAK = Path(r"D:\Games\SG2\Sango2.PAK")
CACHE = HERE / "头像" / "原版参考"
NEW_DIR = Path(r"D:\Games\SG2\SHAPE\FACE")
OUT_DIR = HERE / "头像" / "调色"
SAMPLE = [401, 402, 403, 405, 407, 409, 411, 413, 415, 417,
          420, 422, 424, 426, 428, 431, 444, 448, 452, 460]
W, H = 100, 120
LUM = lambda r, g, b: 0.299 * r + 0.587 * g + 0.114 * b  # noqa: E731


def load(path) -> Image.Image:
    return decode(str(path))[0].convert("RGB")


def stats(img: Image.Image) -> dict:
    px = img.load()
    sr = sg = sb = sl = 0.0
    for y in range(H):
        for x in range(W):
            r, g, b = px[x, y]
            sr += r
            sg += g
            sb += b
            sl += LUM(r, g, b)
    n = W * H
    return {"r": sr / n, "g": sg / n, "b": sb / n, "l": sl / n}


def shadow_stats(img: Image.Image, q: float = 0.25) -> dict:
    """亮度最低 q 比例的像素的均值，作为「背景/暗部」的代理统计。"""
    px = img.load()
    vals = [(LUM(*px[x, y]), px[x, y]) for y in range(H) for x in range(W)]
    vals.sort(key=lambda t: t[0])
    cut = vals[: max(1, int(len(vals) * q))]
    n = len(cut)
    return {"r": sum(v[1][0] for v in cut) / n,
            "g": sum(v[1][1] for v in cut) / n,
            "b": sum(v[1][2] for v in cut) / n,
            "l": sum(v[0] for v in cut) / n}


def sat(img: Image.Image) -> float:
    px = img.load()
    tot = 0.0
    for y in range(H):
        for x in range(W):
            r, g, b = px[x, y]
            mx, mn = max(r, g, b), min(r, g, b)
            if mx:
                tot += (mx - mn) / mx
    return tot / (W * H)


def grade(img: Image.Image, tgt_all, tgt_dark, sat_ratio: float,
          alpha: float = 0.7, cool: float = 0.60) -> Image.Image:
    cur = stats(img)
    k = {c: min(1.9, max(0.6, 1 + alpha * (tgt_all[c] / max(cur[c], 1.0) - 1))) for c in "rgb"}
    lift = tgt_dark["l"] / max(shadow_stats(img)["l"], 1.0) - 1   # 暗部还差多少
    lift = min(1.2, max(-0.2, lift))
    src = img.load()
    out = Image.new("RGB", (W, H))
    dst = out.load()
    for y in range(H):
        for x in range(W):
            r, g, b = src[x, y]
            nr = r * k["r"]
            ng = g * k["g"]
            nb = b * k["b"]
            # 暗部权重：越暗越大（亮度 0 → 1，160 以上 → 0）
            l0 = LUM(nr, ng, nb)
            w = max(0.0, min(1.0, 1 - l0 / 160.0))
            nr *= 1 + lift * w * 0.85
            ng *= 1 + lift * w * 0.85 * (1 - 0.10 * w)
            nb *= 1 + lift * w * (0.85 + cool)      # 暗部偏冷
            l1 = LUM(nr, ng, nb)
            f = sat_ratio ** 0.8
            nr = l1 + (nr - l1) * f
            ng = l1 + (ng - l1) * f
            nb = l1 + (nb - l1) * f
            dst[x, y] = (min(255, max(0, int(nr))), min(255, max(0, int(ng))), min(255, max(0, int(nb))))
    return out


def pak_index(pak: Path):
    with pak.open("rb") as f:
        head = f.read(24)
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


def main() -> None:
    pak_index(PAK)  # 仅确认 PAK 可读；原版样本已缓存在 设计\头像\原版参考
    orig_all, orig_dark, orig_sat = [], [], []
    for i in range(20):
        seq = 1 + 20 * i
        p = CACHE / f"FACE{seq:03d}.SHP"
        if not p.exists():
            raise SystemExit(f"缺少原版样本 {p}，先跑 设计\\头像风格对比.py")
        im = load(p)
        orig_all.append(stats(im))
        orig_dark.append(shadow_stats(im))
        orig_sat.append(sat(im))

    def mean(rows, c):
        return sum(r[c] for r in rows) / len(rows)

    tgt_all = {c: mean(orig_all, c) for c in "rgbl"}
    tgt_dark = {c: mean(orig_dark, c) for c in "rgbl"}
    tgt_sat = sum(orig_sat) / len(orig_sat)

    png_dir = OUT_DIR / "png"
    shp_dir = OUT_DIR / "SHP"
    png_dir.mkdir(parents=True, exist_ok=True)
    shp_dir.mkdir(parents=True, exist_ok=True)

    for seq in range(401, 461):
        im = load(NEW_DIR / f"FACE{seq}.SHP")
        graded = grade(im, tgt_all, tgt_dark, min(1.0, tgt_sat / max(sat(im), 1e-6)))
        p = png_dir / f"FACE{seq}.png"
        graded.save(p)
        encode(str(p), str(shp_dir / f"FACE{seq}.SHP"))

    before = [load(NEW_DIR / f"FACE{seq}.SHP") for seq in SAMPLE]
    after = [Image.open(png_dir / f"FACE{seq}.png").convert("RGB") for seq in SAMPLE]
    orig_imgs = [load(CACHE / f"FACE{1 + 20 * i:03d}.SHP") for i in range(len(SAMPLE))]

    font = ImageFont.truetype(r"C:\Windows\Fonts\msyh.ttc", 14)
    sm = ImageFont.truetype(r"C:\Windows\Fonts\msyh.ttc", 11)
    SC = 1.6
    TW, TH, LAB = int(W * SC), int(H * SC), 16
    sheet = Image.new("RGB", (len(SAMPLE) * TW, 3 * (TH + LAB) + 26), (26, 26, 30))
    dr = ImageDraw.Draw(sheet)
    dr.text((6, 4), "同一批 20 人的三排对照：① 原版参照 ② 调色前（当前部署） ③ 调色后（候选）",
            font=font, fill=(240, 240, 240))
    rows = [(orig_imgs, ["原%03d" % (1 + 20 * i) for i in range(len(SAMPLE))]),
            (before, ["前%d" % s for s in SAMPLE]),
            (after, ["后%d" % s for s in SAMPLE])]
    for row, (imgs, labels) in enumerate(rows):
        for i, im in enumerate(imgs):
            x, y = i * TW, 22 + row * (TH + LAB)
            sheet.paste(im.resize((TW, TH), Image.LANCZOS), (x, y))
            dr.text((x + 2, y + TH + 1), labels[i], font=sm, fill=(225, 225, 225))
    out_png = HERE / "验收图" / "头像调色前后对比.png"
    out_png.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out_png)

    def avg(ims, fn):
        return sum(fn(im) for im in ims) / len(ims)

    lines = ["", "## 调色后复核（同一 20 人样本，与上表同口径；调色参数：整体 0.7 比例对齐 + 暗部提亮 + 饱和度回调）", "",
             "| 指标 | 原版 | 调色前 | 调色后 | 调色后偏差 |", "|---|---|---|---|---|"]
    for key, name in (("l", "平均明度"), ("r", "R 均值"), ("g", "G 均值"), ("b", "B 均值")):
        a = tgt_all[key]
        b0 = avg(before, lambda im: stats(im)[key])
        b1 = avg(after, lambda im: stats(im)[key])
        lines.append("| %s | %.1f | %.1f | %.1f | %+.0f%% |" % (name, a, b0, b1, (b1 - a) / a * 100))
    a = tgt_dark["l"]
    d0 = avg(before, lambda im: shadow_stats(im)["l"])
    d1 = avg(after, lambda im: shadow_stats(im)["l"])
    lines.append("| 暗部（最低 25%% 像素）明度 | %.1f | %.1f | %.1f | %+.0f%% |" % (a, d0, d1, (d1 - a) / a * 100))
    lines.append("| 整体饱和度 | %.3f | %.3f | %.3f | — |" % (tgt_sat, avg(before, sat), avg(after, sat)))
    lines += ["", "候选头像：`设计\\头像\\调色\\SHP\\FACE401..460.SHP`（60 张全部重编码）；"
                  "三排对比图：`设计\\验收图\\头像调色前后对比.png`。", ""]
    md = HERE / "头像风格对比.md"
    body = md.read_text(encoding="utf-8")
    if "## 调色后复核" in body:
        body = body[: body.index("## 调色后复核")].rstrip()
    md.write_text(body.rstrip() + "\n" + "\n".join(lines) + "\n", encoding="utf-8")
    print(f"写出 60 张候选 SHP -> {shp_dir}")
    print(f"写出 {out_png}")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
