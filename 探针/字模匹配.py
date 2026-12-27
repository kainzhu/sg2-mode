# -*- coding: utf-8 -*-
import struct
from PIL import Image, ImageDraw, ImageFont
p = r"D:\SPACE-LIFE\家庭收藏\下学记\自制三国群英传2Mod\侦察\解包\SANGO.15"
d = open(p,"rb").read()
print("文件", len(d), "字节 -> 13,866 字模 x30 =", 13866*30, "余", len(d)-13866*30)
GLY=13866; SZ=30
def slot(i):
    off=i*SZ
    rows=[]
    for r in range(15):
        w=struct.unpack_from(">H", d, off+r*2)[0]
        rows.append([(w>>(15-c))&1 for c in range(16)])
    return rows
def art(rows):
    return "\n".join("".join("#" if b else "." for b in r) for r in rows)
blank=[i for i in range(GLY) if not any(any(r) for r in slot(i))]
print("全零字模数:", len(blank), "/", GLY)
# 渲染候选字
def render(ch, size=16):
    font=ImageFont.truetype(r"C:\Windows\Fonts\msjh.ttc", size)
    img=Image.new("L",(32,32),0); ImageDraw.Draw(img).text((4,2), ch, fill=255, font=font)
    bbox=img.getbbox()
    img=img.crop(bbox).resize((16,15))
    return [[1 if img.getpixel((x,y))>110 else 0 for x in range(16)] for y in range(15)]
def iou(a,b):
    inter=sum(1 for y in range(15) for x in range(16) if a[y][x] and b[y][x])
    uni=sum(1 for y in range(15) for x in range(16) if a[y][x] or b[y][x])
    return inter/uni if uni else 0
tests="王元中曹大甄姬琰嵇邴僕跋丸唐信宇秀樓頓滕濮鮑匡琪福微賀齊詩邊柔既阜柔"
res={}
for ch in tests:
    tpl=render(ch)
    best=max(((iou(tpl,slot(i)),i) for i in range(GLY)))
    res[ch]=best
for ch in tests:
    s,i=res[ch]
    print("%-2s bestIoU=%.3f slot=%d 全零=%s" % (ch, s, i, not any(any(r) for r in slot(i))))
print("\n【王 的匹配字模】")
print(art(slot(res['王'][1])))
print("\n【姬 的匹配字模】")
print(art(slot(res['姬'][1])))
