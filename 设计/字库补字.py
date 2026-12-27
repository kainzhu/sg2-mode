# -*- coding: utf-8 -*-
"""
三国群英传2 字库补字（v2 修正版）

关键结论（2026-12-27 实测破解）：
  SANGO.15 / SANGO.20 两份位图字库都按 Big5 码序线性排列，只是起始字首不同：
      trail 序：ord157(t) = t-0x40 (0x40..0x7E) ；63+(t-0xA1) (0xA1..0xFE)   共 157 个
      SANGO.15 槽 = (lead-0x81)*157 + ord157(trail) - 5495     字模 30B（15行×16像素，2B/行，高位在左）
      SANGO.20 槽 = (lead-0xA1)*157 + ord157(trail) - 1        字模 60B（20行×24像素，3B/行，高位在左）
  校验：中 66 / 元 86 / 王 155 / 甄 3550 在 .15 上逐像素吻合；.20 上 王 626、中 537、元 557、甄 4021 吻合。

用法：
  python 字库补字.py            # 生成两份补丁字库并输出预览
  python 字库补字.py --apply    # 生成 + 等长替换写进 Sango2.PAK（先自动备份原区段）
"""
import os, sys, json, struct, shutil, hashlib
from PIL import Image, ImageDraw, ImageFont

PROJ = r"D:\SPACE-LIFE\家庭收藏\下学记\自制三国群英传2Mod"
UNPACK = os.path.join(PROJ, "侦察", "解包")
OUT = os.path.join(PROJ, "设计", "字库")
PAK = r"D:\Games\SG2\Sango2.PAK"
FONT_PATH = r"C:\Windows\Fonts\msjh.ttc"
FONT_IDX = 0
THRESHOLD = 120

PAK_OFF = {"SANGO.15": 88165, "SANGO.20": 504175}

# 需要补的字 -> 人物
TARGETS = [
    ("宓", "甄宓454"), ("昶", "王昶402"), ("琰", "蔡琰453、崔琰406"),
    ("祜", "羊祜411"), ("邴", "邴原458"),
    ("籍", "阮籍456"), ("羅", "于扶羅452"), ("贊", "留贊422"),
    ("邊", "邊章451"), ("關", "關統417"),
]


def ord157(t):
    return (t - 0x40) if t <= 0x7E else 63 + (t - 0xA1)


def slot15(ch):
    c = ch.encode("big5")
    return (c[0] - 0x81) * 157 + ord157(c[1]) - 5495


def slot20(ch):
    c = ch.encode("big5")
    return (c[0] - 0xA1) * 157 + ord157(c[1]) - 1


def load(name):
    with open(os.path.join(UNPACK, name), "rb") as f:
        return bytearray(f.read())


def ink(blob, base, size):
    n = 0
    for i in range(base, base + size):
        n += bin(blob[i]).count("1")
    return n


def render(ch, w, h, size, oy):
    """原尺寸渲染（不缩放，避免 1px 细笔画被撕断），居中，垂直偏移 oy"""
    font = ImageFont.truetype(FONT_PATH, size, index=FONT_IDX)
    canvas = Image.new("L", (w * 4, h * 4), 0)
    dr = ImageDraw.Draw(canvas)
    dr.text((w, h), ch, fill=255, font=font)
    bb = canvas.getbbox()
    if bb:
        canvas = canvas.crop(bb)
    g = Image.new("L", (w, h), 0)
    x = (w - canvas.width) // 2
    y = (h - canvas.height) // 2 + oy
    g.paste(canvas, (x, y))
    return g


def pack15(g):
    rows = []
    for y in range(15):
        v = 0
        for x in range(16):
            if g.getpixel((x, y)) >= THRESHOLD:
                v |= 1 << (15 - x)
        rows.append(struct.pack(">H", v))
    return b"".join(rows)


def pack20(g):
    out = b""
    for y in range(20):
        bits = 0
        for x in range(24):
            if g.getpixel((x, y)) >= THRESHOLD:
                bits |= 1 << (23 - x)
        out += struct.pack(">I", bits)[1:]  # 取低 3 字节 = 24 位
    return out


def main():
    apply = "--apply" in sys.argv
    os.makedirs(OUT, exist_ok=True)
    blob15 = load("SANGO.15")
    blob20 = load("SANGO.20")
    assert len(blob15) == 416010 and len(blob20) == 832020

    report = []
    previews15, previews20 = [], []
    for ch, who in TARGETS:
        s15, s20 = slot15(ch), slot20(ch)
        has15 = ink(blob15, s15 * 30, 30) > 0
        has20 = ink(blob20, s20 * 60, 60) > 0
        rec = {"字": ch, "人物": who,
               "槽15": s15, "槽20": s20,
               "原库已有15": has15, "原库已有20": has20}
        if not has15:
            g15 = render(ch, 16, 15, 15, 0)
            blob15[s15 * 30:(s15 + 1) * 30] = pack15(g15)
            rec["补入15"] = True
            previews15.append((ch, g15))
        if not has20:
            g20 = render(ch, 24, 20, 18, 0)
            blob20[s20 * 60:(s20 + 1) * 60] = pack20(g20)
            rec["补入20"] = True
            previews20.append((ch, g20))
        report.append(rec)

    p15 = os.path.join(OUT, "SANGO.15")
    p20 = os.path.join(OUT, "SANGO.20")
    with open(p15, "wb") as f:
        f.write(blob15)
    with open(p20, "wb") as f:
        f.write(blob20)

    # 预览
    def save_sheet(items, cw, chh, scale, path, ncol=5):
        if not items:
            return
        rows = (len(items) + ncol - 1) // ncol
        sheet = Image.new("L", (ncol * (cw * scale + 8), rows * (chh * scale + 20)), 0)
        dr = ImageDraw.Draw(sheet)
        for i, (c, g) in enumerate(items):
            big = g.resize((cw * scale, chh * scale), Image.NEAREST)
            x = (i % ncol) * (cw * scale + 8)
            y = (i // ncol) * (chh * scale + 20)
            sheet.paste(big, (x, y + 14))
            dr.text((x, y), c, fill=200)
        sheet.save(path)

    save_sheet(previews15, 16, 15, 10, os.path.join(OUT, "补字预览_15.png"))
    save_sheet(previews20, 24, 20, 8, os.path.join(OUT, "补字预览_20.png"))

    with open(os.path.join(OUT, "补字清单.json"), "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)

    for r in report:
        print("%s %-14s 槽15=%5d(%s) 槽20=%5d(%s)" % (
            r["字"], r["人物"], r["槽15"], "原有" if r["原库已有15"] else "已补",
            r["槽20"], "原有" if r["原库已有20"] else "已补"))

    if apply:
        bak = os.path.join(PROJ, "备份", "字库补丁前_v2")
        os.makedirs(bak, exist_ok=True)
        with open(PAK, "rb") as f:
            for name, off in PAK_OFF.items():
                f.seek(off)
                data = f.read(416010 if name == "SANGO.15" else 832020)
                bp = os.path.join(bak, name + ".pak区段.bin")
                if not os.path.exists(bp):
                    with open(bp, "wb") as g:
                        g.write(data)
        for name, off in PAK_OFF.items():
            with open(os.path.join(OUT, name), "rb") as g:
                data = g.read()
            with open(PAK, "r+b") as f:
                f.seek(off)
                f.write(data)
            print("写入 %s 于 PAK 偏移 %d，%d 字节，SHA256前16=%s" % (
                name, off, len(data), hashlib.sha256(data).hexdigest()[:16]))
        print("PAK 大小 =", os.path.getsize(PAK))


if __name__ == "__main__":
    main()
