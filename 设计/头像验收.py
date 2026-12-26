# -*- coding: utf-8 -*-
"""头像验收：把已部署的 FACE401..460.SHP 解码成一张总览图，并做相似度自检。"""
import csv, os, sys, itertools
sys.path.insert(0, "侦察")
from shp_tool import decode
from PIL import Image, ImageDraw, ImageFont

FACE_DIR = r"D:\Games\SG2\SHAPE\FACE"
OUT_DIR = os.path.join("设计", "头像", "验收图")
os.makedirs(OUT_DIR, exist_ok=True)

rows = list(csv.DictReader(open(r"设计\武将.csv", encoding="utf-8-sig")))
rows.sort(key=lambda r: int(r["SEQUENCE"]))
print("CSV 人数:", len(rows))

SCALE = 2
TW, TH, LAB = 100 * SCALE, 120 * SCALE, 18
COLS, ROWS = 10, 6
font = ImageFont.truetype(r"C:\Windows\Fonts\msyh.ttc", 15)
sheet = Image.new("RGB", (COLS * TW, ROWS * (TH + LAB)), (24, 24, 28))
draw = ImageDraw.Draw(sheet)

imgs, names, missing = [], [], []
for i, r in enumerate(rows):
    seq, name = int(r["SEQUENCE"]), r["NAME"]
    p = os.path.join(FACE_DIR, "FACE%d.SHP" % seq)
    if not os.path.exists(p):
        missing.append(seq); continue
    img, _ = decode(p)
    img = img.resize((TW, TH), Image.LANCZOS)
    cx, cy = (i % COLS) * TW, (i // COLS) * (TH + LAB)
    sheet.paste(img, (cx, cy))
    draw.text((cx + 3, cy + TH + 1), "%d %s" % (seq, name), font=font, fill=(235, 235, 235))
    imgs.append(img.convert("L").resize((20, 24)))
    names.append((seq, name))

out = os.path.join(OUT_DIR, "头像总览_FACE401-460.png")
sheet.save(out)
print("缺文件:", missing, "总览图:", out, sheet.size)

# 相似度自检：2 倍边长的最近邻明显偏近即视为“撞脸”风险
vecs = []
for im in imgs:
    px = list(im.getdata()); m = sum(px) / len(px)
    v = [x - m for x in px]
    n = sum(x * x for x in v) ** 0.5 or 1
    vecs.append([x / n for x in v])
pairs = []
for a, b in itertools.combinations(range(len(vecs)), 2):
    s = sum(x * y for x, y in zip(vecs[a], vecs[b]))
    pairs.append((s, names[a], names[b]))
pairs.sort(reverse=True)
print("最相似 8 对:")
for s, na, nb in pairs[:8]:
    print("  %.4f  %s(%d) ~ %s(%d)" % (s, na[1], na[0], nb[1], nb[0]))
import statistics
print("相似度均值: %.4f  标准差: %.4f" % (statistics.mean(p[0] for p in pairs), statistics.pstdev(p[0] for p in pairs)))
