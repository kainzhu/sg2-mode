# -*- coding: utf-8 -*-
"""生成 3 张头像样张的 SHP，并拼一张"真实尺寸 + 放大"对比图。

对比图里的新头像一律用 **SHP 解码回读** 的结果，即玩家真正会看到的样子（16 位色损失也在里面）。
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "侦察"))
import shp_tool as T
from PIL import Image, ImageDraw, ImageEnhance, ImageFont

ROOT = os.path.dirname(os.path.abspath(__file__))
PNG = os.path.join(ROOT, "png")
OUT = os.path.join(ROOT, "SHP")
ORIG = os.path.join(ROOT, "..", "..", "侦察", "解包_贴图")
PEOPLE = ["郭淮", "羊祜", "陳到"]
START = 401


def crop_resize(src, dst, w=100, h=120, zoom=0.62, top_ratio=0.02):
    """按原版取景（头顶留一点点、脸占画幅一半以上）裁切，再压到 100×120。

    zoom 越小越贴近脸；原版 FACE 的脸宽约占画幅 55%~60%。
    """
    im = Image.open(src).convert("RGB")
    tw, th = im.width, im.height
    cw = int(tw * zoom)
    ch = int(cw * h / w)
    if ch > th:
        ch = th
        cw = int(ch * w / h)
    left = (tw - cw) // 2
    top = int(th * top_ratio)
    if top + ch > th:
        top = th - ch
    im = im.crop((left, top, left + cw, top + ch))

    # 向 1999 年那批点的"高对比、硬边、暗底"靠一点，缩小后不至于糊成照片
    im = ImageEnhance.Color(im).enhance(1.22)
    im = ImageEnhance.Contrast(im).enhance(1.12)
    im = im.resize((w, h), Image.LANCZOS)
    im = ImageEnhance.Sharpness(im).enhance(1.35)
    im.save(dst)
    return dst


def main():
    os.makedirs(OUT, exist_ok=True)
    made = []
    for i, name in enumerate(PEOPLE):
        small = crop_resize(os.path.join(PNG, name + ".png"),
                           os.path.join(OUT, "%s_100x120.png" % name))
        dst = os.path.join(OUT, "FACE%03d.SHP" % (START + i))
        T.encode(small, dst)
        data = open(dst, "rb").read()
        hd = T.read_header(data)
        assert len(data) == 25236 and hd["w"] == 100 and hd["h"] == 120
        back = os.path.join(OUT, "%s_回读.png" % name)
        img, _ = T.decode(dst)
        img.save(back)
        made.append((name, dst, back))
        print("FACE%03d <- %s  25236 B  OK" % (START + i, name))

    # 对比图
    cells = [("原版·001", os.path.join(ORIG, "SHAPE_FACE_FACE001.SHP")),
             ("原版·400", os.path.join(ORIG, "SHAPE_FACE_FACE400.SHP"))]
    cells += [(n, p) for n, _, p in made]
    CW, GAP, MARGIN = 400, 24, 32
    W = MARGIN * 2 + CW * len(cells) + GAP * (len(cells) - 1)
    H = 860
    canvas = Image.new("RGB", (W, H), (18, 18, 20))
    d = ImageDraw.Draw(canvas)
    font = ImageFont.truetype(r"C:\Windows\Fonts\msyh.ttc", 26)
    fsm = ImageFont.truetype(r"C:\Windows\Fonts\msyh.ttc", 20)

    d.text((MARGIN, 18), "三国群英传2 · 新头像样张（100×120 RGB565）与原版并排", font=font, fill=(230, 230, 230))
    d.text((MARGIN, 52), "下排为 4 倍放大，图源均为 SHP 解码回读——就是游戏里真正显示的样子", font=fsm, fill=(150, 150, 150))

    for idx, (label, path) in enumerate(cells):
        x = MARGIN + idx * (CW + GAP)
        if path.lower().endswith(".shp"):
            img, _ = T.decode(path)
        else:
            img = Image.open(path).convert("RGB")
        big = img.convert("RGB").resize((CW, CW * 6 // 5), Image.NEAREST)
        canvas.paste(big, (x, 300))
        small = img.convert("RGB").resize((100, 120), Image.LANCZOS)
        canvas.paste(small, (x + (CW - 100) // 2, 100))
        d.rectangle([x - 1, 299, x + CW, 300 + CW * 6 // 5], outline=(70, 70, 75))
        tag = "原版" if label.startswith("原版") else "自制"
        d.text((x + 4, 268), tag, font=fsm,
               fill=(120, 170, 120) if tag == "原版" else (230, 180, 90))
        d.text((x + CW // 2 - 40, 300 + CW * 6 // 5 + 10), label, font=font, fill=(210, 210, 210))

    out = os.path.join(ROOT, "样张对比.png")
    canvas.save(out)
    print("对比图 ->", out, canvas.size)


if __name__ == "__main__":
    main()
