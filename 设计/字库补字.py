# -*- coding: utf-8 -*-
"""
三国群英传2 字库补字（v3 定版）

结构（2026-12-27 实测确认，详见 侦察\\字库结构.md）：
  SANGO.INI [FONTS01]: ChineseFont=Sango.20  ChineseIndex=Sango.idx  20x20  60B/字  3B/行
  码位索引  codeIndex = (lead-0x81)*157 + ord157(trail)
      ord157(t) = t-0x40 (0x40..0x7E) ; 63+(t-0xA1) (0xA1..0xFE)
  字模槽位  slot = SANGO.IDX[codeIndex]        ← IDX 是 **小端 u16**，19,000 条
  一份 IDX 同时服务 SANGO.15（16×15，30B/字，2B/行）与 SANGO.20（24×20，60B/字，3B/行），两库槽号一一对应。
  锚点校验：中 0xA4A4→66、王 0xA4FD→155、姬 0xAE56→1592、甄 0xBAC2→3550、羅 0xC3B9→4954、關 0xC3F6→5015。
  → 一級字区（0xA4..0xC8）IDX 为恒等映射（slot = codeIndex-5495），二級字区（0xC9+）为重排，必须查表。

排版惯例（原库统计）：.15 墨迹占 x1..x15、y2..y11；.20 墨迹占 x1..x19、y2/3..y13。

用法：
  python 字库补字.py            # 生成 设计\\字库\\SANGO.15 / SANGO.20 + 预览 + 清单（不改游戏）
  python 字库补字.py --apply    # 再等长替换写进 Sango2.PAK（游戏必须完全退出）
"""
import os, sys, json, struct, hashlib
from PIL import Image, ImageDraw, ImageFont

PROJ = r"D:\SPACE-LIFE\家庭收藏\下学记\自制三国群英传2Mod"
UNPACK = os.path.join(PROJ, "侦察", "解包")
OUT = os.path.join(PROJ, "设计", "字库")
PAK = r"D:\Games\SG2\Sango2.PAK"
FONT_PATH = r"C:\Windows\Fonts\msjh.ttc"
FONT_IDX = 0
THRESHOLD = 120

PAK_OFF = {"SANGO.15": (88165, 416010), "SANGO.20": (504175, 832020)}

# 60 人姓名里需要核实的字（宓 已存在，脚本会自动跳过非空槽）
TARGETS = [
    ("昶", "王昶 402"),
    ("琰", "蔡琰 453、崔琰 406"),
    ("祜", "羊祜 411"),
    ("邴", "邴原 458"),
    ("宓", "甄宓 454"),
]


def ord157(t):
    return (t - 0x40) if t <= 0x7E else 63 + (t - 0xA1)


def code_index(ch):
    c = ch.encode("big5")
    return (c[0] - 0x81) * 157 + ord157(c[1]), c[0] << 8 | c[1]


def load_idx():
    with open(os.path.join(UNPACK, "SANGO.IDX"), "rb") as f:
        raw = f.read()
    return struct.unpack("<%dH" % (len(raw) // 2), raw)


def ink(blob, base, size):
    return sum(bin(x).count("1") for x in blob[base:base + size])


def render(ch, size, box_w, box_h, x0):
    """指定字号渲染，裁到墨迹后水平放到 x0，纵向居中（不缩放，避免细笔画被撕断）"""
    font = ImageFont.truetype(FONT_PATH, size, index=FONT_IDX)
    canvas = Image.new("L", (box_w * 6, box_h * 6), 0)
    ImageDraw.Draw(canvas).text((box_w, box_h), ch, fill=255, font=font)
    bb = canvas.getbbox()
    if bb:
        canvas = canvas.crop(bb)
    canvas = canvas.point(lambda v: 255 if v >= 110 else 0)
    if canvas.width > box_w - x0:
        canvas = canvas.crop((0, 0, box_w - x0, canvas.height))
    g = Image.new("L", (box_w, box_h), 0)
    g.paste(canvas, (x0, max(0, (box_h - canvas.height) // 2)))
    return g


def pack15(g):
    out = b""
    for y in range(15):
        v = 0
        for x in range(16):
            if g.getpixel((x, y)) >= THRESHOLD:
                v |= 1 << (15 - x)
        out += struct.pack(">H", v)
    return out


def pack20(g):
    out = b""
    for y in range(20):
        v = 0
        for x in range(24):
            if g.getpixel((x, y)) >= THRESHOLD:
                v |= 1 << (23 - x)
        out += v.to_bytes(3, "big")
    return out


def main():
    apply = "--apply" in sys.argv
    os.makedirs(OUT, exist_ok=True)
    idx = load_idx()
    with open(os.path.join(UNPACK, "SANGO.15"), "rb") as f:
        blob15 = bytearray(f.read())
    with open(os.path.join(UNPACK, "SANGO.20"), "rb") as f:
        blob20 = bytearray(f.read())
    assert len(blob15) == 416010 and len(blob20) == 832020

    report, pv15, pv20 = [], [], []
    for ch, who in TARGETS:
        j, code = code_index(ch)
        slot = idx[j]
        r = {"字": ch, "人物": who, "Big5": "0x%04X" % code, "codeIndex": j,
             "槽": slot,
             "原库15已有": ink(blob15, slot * 30, 30) > 0,
             "原库20已有": ink(blob20, slot * 60, 60) > 0}
        if not r["原库15已有"]:
            g = render(ch, 13, 16, 15, 1)
            blob15[slot * 30:(slot + 1) * 30] = pack15(g)
            r["补入15"] = True
            pv15.append((ch, g))
        if not r["原库20已有"]:
            g = render(ch, 16, 24, 20, 1)
            blob20[slot * 60:(slot + 1) * 60] = pack20(g)
            r["补入20"] = True
            pv20.append((ch, g))
        report.append(r)

    with open(os.path.join(OUT, "SANGO.15"), "wb") as f:
        f.write(blob15)
    with open(os.path.join(OUT, "SANGO.20"), "wb") as f:
        f.write(blob20)

    def sheet(items, w, h, scale, path):
        if not items:
            return
        im = Image.new("L", (len(items) * (w * scale + 10), h * scale + 22), 0)
        dr = ImageDraw.Draw(im)
        for i, (c, g) in enumerate(items):
            im.paste(g.resize((w * scale, h * scale), Image.NEAREST), (i * (w * scale + 10), 16))
            dr.text((i * (w * scale + 10), 2), c, fill=220)
        im.save(path)

    sheet(pv15, 16, 15, 10, os.path.join(OUT, "补字预览_15.png"))
    sheet(pv20, 24, 20, 8, os.path.join(OUT, "补字预览_20.png"))
    with open(os.path.join(OUT, "补字清单.json"), "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)

    for r in report:
        print("%s %-16s %s codeIndex=%5d 槽%5d  15:%s  20:%s" % (
            r["字"], r["人物"], r["Big5"], r["codeIndex"], r["槽"],
            "已有" if r["原库15已有"] else "已补",
            "已有" if r["原库20已有"] else "已补"))

    if apply:
        bak = os.path.join(PROJ, "备份", "字库补丁前_v2")
        os.makedirs(bak, exist_ok=True)
        with open(PAK, "r+b") as f:
            for name, (off, size) in PAK_OFF.items():
                bp = os.path.join(bak, name + ".pak区段.bin")
                if not os.path.exists(bp):
                    f.seek(off)
                    open(bp, "wb").write(f.read(size))
                new = open(os.path.join(OUT, name), "rb").read()
                f.seek(off)
                f.write(new)
                print("写入 %-9s @%9d  %d 字节  SHA256前16=%s" % (
                    name, off, len(new), hashlib.sha256(new).hexdigest()[:16]))
        print("PAK 大小 =", os.path.getsize(PAK))


if __name__ == "__main__":
    main()
