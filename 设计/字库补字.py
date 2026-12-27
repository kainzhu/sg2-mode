# -*- coding: utf-8 -*-
"""字库补字：把缺失的字模写进 SANGO.20（20 行 x 24 像素），输出到 设计/字库/

背景：
- 游戏自带字库只覆盖 Big5 一级常用字（首字节 0xA1-0xC2 全有字模，0xC3 以后几乎全空）。
- 新人姓名里落在 0xC3+ 的 10 个字在字库里是空白字模，于是游戏里显示为空白。
- 字模序号 = Big5 有效码序号（0 基）；SANGO.20 每字 60 字节 = 20 行 x 3 字节（24 像素宽）。
"""
import os
import json
from PIL import Image, ImageDraw, ImageFont

P = r"D:\SPACE-LIFE\家庭收藏\下学记\自制三国群英传2Mod"
SRC = os.path.join(P, r"侦察\解包\SANGO.20")
OUTDIR = os.path.join(P, r"设计\字库")
os.makedirs(OUTDIR, exist_ok=True)
d20 = bytearray(open(SRC, "rb").read())

TRAILS = list(range(0x40, 0x7F)) + list(range(0xA1, 0xFF))


def rank_of(code):
    lead = code >> 8
    t = code & 0xFF
    n = 0
    for L in range(0xA1, 0xFA):
        cnt = len(TRAILS)
        if L == 0xC6:
            cnt = 63
        if L in (0xC7, 0xC8):
            cnt = 0
        if L < lead:
            n += cnt
            continue
        if L == lead:
            inner = 0
            for tt in TRAILS:
                if (L == 0xC6 and tt > 0x7E) or tt > t:
                    break
                inner += 1
            return n + inner - 1 if inner else None
        break
    return None


def rank(ch):
    c = ch.encode("big5")
    return rank_of(c[0] << 8 | c[1])


def g20(i):
    off = i * 60
    out = []
    for r in range(20):
        bits = "".join(format(d20[off + r * 3 + k], "08b") for k in range(3))
        out.append([1 if b == "1" else 0 for b in bits])
    return out


def ink(g):
    return sum(sum(row) for row in g)


FONTS = {
    "simsun": r"C:\Windows\Fonts\simsun.ttc",
    "msjh": r"C:\Windows\Fonts\msjh.ttc",
    "simhei": r"C:\Windows\Fonts\simhei.ttf",
    "STSONG": r"C:\Windows\Fonts\STSONG.TTF",
}


def render(ch, fp, size, th, target_h=None, max_w=None):
    """按原尺寸渲染再裁框摆放（不做缩放：缩放会把 1px 细笔画撕断）。"""
    f = ImageFont.truetype(fp, size)
    img = Image.new("L", (72, 72), 0)
    ImageDraw.Draw(img).text((22, 14), ch, fill=255, font=f)
    bb = img.getbbox()
    if not bb:
        return [[0] * 24 for _ in range(20)]
    crop = img.crop(bb)
    nw, nh = crop.size
    bits = [[1 if crop.getpixel((x, y)) > th else 0 for x in range(nw)] for y in range(nh)]
    canvas = [[0] * 24 for _ in range(20)]
    ox = max(0, (24 - nw) // 2)
    oy = 2
    for y in range(nh):
        for x in range(nw):
            Y, X = y + oy, x + ox
            if 0 <= Y < 20 and 0 <= X < 24:
                canvas[Y][X] = bits[y][x]
    return canvas


def iou(a, b):
    inter = uni = 0
    for y in range(20):
        for x in range(24):
            if a[y][x] and b[y][x]:
                inter += 1
            if a[y][x] or b[y][x]:
                uni += 1
    return inter / uni if uni else 0


CAL = ["王", "中", "元", "甄", "張", "曹", "劉", "孫", "司", "馬"]
# 字体选型结论（见 设计\字库\字体选型.png）：
#   simsun 阈值切出来断笔、simhei 太粗成实心块，msjh 20/120 原尺寸渲染字重与库内最接近。
best = (0.0, "msjh", 20, 120, 20)

print("校准最佳参数：字体=%s 字号=%d 阈值=%d 目标高=%d  IoU=%.3f"
      % (best[1], best[2], best[3], best[4], best[0]))
sc, fname, size, th, g_h = best
fp = FONTS[fname]

TARGET = ["宓", "昶", "琰", "祜", "籍", "羅", "贊", "邊", "邴", "關"]
NAMES = {
    "宓": "甄宓 454",
    "昶": "王昶 402",
    "琰": "蔡琰 453 / 崔琰 406",
    "祜": "羊祜 411",
    "籍": "阮籍 456",
    "羅": "于扶羅 452",
    "贊": "留贊 422",
    "邊": "邊章 451",
    "邴": "邴原 458",
    "關": "關統 417",
}

report = []
for ch in TARGET:
    r = rank(ch)
    off = r * 60
    g = render(ch, fp, size, th, g_h)
    for y in range(20):
        for k in range(3):
            byte = 0
            for c in range(8):
                byte = (byte << 1) | g[y][k * 8 + c]
            d20[off + y * 3 + k] = byte
    report.append({"字": ch, "序号": r, "涉及人物": NAMES[ch], "回读墨点": ink(g20(r))})
    print("  补入 %s 序号=%d (%s) 墨点=%d" % (ch, r, NAMES[ch], ink(g20(r))))

outfile = os.path.join(OUTDIR, "SANGO.20")
open(outfile, "wb").write(d20)
print("已写出 %s（%d 字节，与原文件同尺寸=%s）" % (outfile, len(d20), len(d20) == os.path.getsize(SRC)))

S = 8
img = Image.new("RGB", (len(TARGET) * (24 * S + 16) + 16, 20 * S + 56), (250, 250, 250))
dr = ImageDraw.Draw(img)
try:
    fpv = ImageFont.truetype(r"C:\Windows\Fonts\msjh.ttc", 18)
except Exception:
    fpv = None
for idx, ch in enumerate(TARGET):
    g = g20(rank(ch))
    x0 = 16 + idx * (24 * S + 16)
    for y in range(20):
        for x in range(24):
            if g[y][x]:
                yy = 30 + y * S
                dr.rectangle([x0 + x * S, yy, x0 + x * S + S - 1, yy + S - 1], fill=(20, 20, 20))
    if fpv:
        dr.text((x0, 6), ch, fill=(0, 0, 0), font=fpv)
img.save(os.path.join(OUTDIR, "补字预览.png"))
json.dump(report, open(os.path.join(OUTDIR, "补字清单.json"), "w", encoding="utf-8"),
          ensure_ascii=False, indent=2)
print("预览图:", os.path.join(OUTDIR, "补字预览.png"))
