import struct
from PIL import Image, ImageDraw, ImageFont
P=r"D:\SPACE-LIFE\家庭收藏\下学记\自制三国群英传2Mod"
d15=open(P+r"\侦察\解包\SANGO.15","rb").read()
TRAILS=list(range(0x40,0x7F))+list(range(0xA1,0xFF))
def rank_of(code):
    lead=code>>8; t=code&0xFF; n=0
    for L in range(0xA1,0xFA):
        cnt=len(TRAILS)
        if L==0xC6: cnt=63
        if L in (0xC7,0xC8): cnt=0
        if L<lead: n+=cnt; continue
        if L==lead:
            inner=0
            for tt in TRAILS:
                if (L==0xC6 and tt>0x7E) or tt>t: break
                inner+=1
            return n+inner-1 if inner else None
        break
    return None
def lib15(i):
    off=i*30
    return [[(struct.unpack_from(">H",d15,off+r*2)[0]>>(15-c))&1 for c in range(16)] for r in range(15)]
def render(ch, fontpath, px, W=16, H=15, dx=0, dy=0, thr=110):
    f=ImageFont.truetype(fontpath, px)
    img=Image.new("L",(48,48),0); dr=ImageDraw.Draw(img)
    dr.text((16,8), ch, fill=255, font=f)
    bbox=img.getbbox()
    if not bbox: return [[0]*W for _ in range(H)]
    crop=img.crop(bbox)
    sw,sh=crop.size
    # 等比缩放至 高 H，宽不超过 W
    scale=min(H/sh, W/sw)
    nw,nh=max(1,int(round(sw*scale))), max(1,int(round(sh*scale)))
    crop=crop.resize((nw,nh), Image.LANCZOS)
    out=[[1 if crop.getpixel((x,y))>thr else 0 for x in range(nw)] for y in range(nh)]
    canvas=[[0]*W for _ in range(H)]
    ox=max(0,(W-nw)//2)+dx; oy=max(0,(H-nh)//2)+dy
    for y in range(nh):
        for x in range(nw):
            Y,X=y+oy,x+ox
            if 0<=Y<H and 0<=X<W: canvas[Y][X]=out[y][x]
    return canvas
def iou(a,b):
    inter=sum(1 for y in range(15) for x in range(16) if a[y][x] and b[y][x])
    uni=sum(1 for y in range(15) for x in range(16) if a[y][x] or b[y][x])
    return inter/uni if uni else 0
fonts={"simsun":r"C:\Windows\Fonts\simsun.ttc","msjh":r"C:\Windows\Fonts\msjh.ttc","mingliub":r"C:\Windows\Fonts\mingliub.ttc","simhei":r"C:\Windows\Fonts\simhei.ttf"}
tests=["王","中","元","甄","張","曹"]
for name,fp in fonts.items():
    tot=[]
    for ch in tests:
        i=rank_of(ch.encode("big5")[0]<<8|ch.encode("big5")[1]); L=lib15(i)
        best=max((iou(render(ch,fp,px),L),px) for px in (14,15,16,17,18))
        tot.append(best[0])
    print("%-8s 平均IoU %.3f  明细 %s" % (name, sum(tot)/len(tot), " ".join("%.2f"%t for t in tot)))
# 用最佳字体逐字对比
fp=fonts["simsun"]
print("\n【对照：左=字库原件 右=simsun 渲染】")
for ch,px in [("王",15),("中",15),("甄",15)]:
    i=rank_of(ch.encode("big5")[0]<<8|ch.encode("big5")[1])
    a=lib15(i); b=render(ch,fp,px)
    print("  %s  IoU=%.2f" % (ch,iou(a,b)))
    for y in range(15):
        print("   "+"".join("#" if v else "." for v in a[y])+"   "+"".join("#" if v else "." for v in b[y]))
