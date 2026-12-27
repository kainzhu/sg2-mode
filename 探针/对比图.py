from PIL import Image, ImageDraw, ImageFont
import struct
P=r"D:\SPACE-LIFE\家庭收藏\下学记\自制三国群英传2Mod"
d=bytearray(open(P+r"\设计\字库\SANGO.20","rb").read())
TRAILS=[t for t in list(range(0x40,0x7F))+list(range(0xA1,0xFF))]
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
def g(i):
    off=i*60; out=[]
    for r in range(20):
        out.append([1 if b=="1" else 0 for b in "".join(format(d[off+r*3+k],"08b") for k in range(3))])
    return out
def rk(ch):
    c=ch.encode("big5"); return rank_of(c[0]<<8|c[1])
rows=[["王","中","元","甄","張","曹","劉","孫"],["宓","昶","琰","祜","籍","羅","贊","邊"],["邴","關","先","羊","阮","崔","留","于"]]
S=7
W=8*(24*S+10)+10; H=len(rows)*(20*S+30)+10
img=Image.new("RGB",(W,H),(252,252,252)); dr=ImageDraw.Draw(img)
f=ImageFont.truetype(r"C:\Windows\Fonts\msjh.ttc",16)
for ri,row in enumerate(rows):
    for ci,ch in enumerate(row):
        x0=10+ci*(24*S+10); y0=10+ri*(20*S+30)
        gg=g(rk(ch))
        for y in range(20):
            for x in range(24):
                if gg[y][x]:
                    dr.rectangle([x0+x*S,y0+22+y*S,x0+x*S+S-1,y0+22+y*S+S-1],fill=(15,15,15))
        dr.text((x0,y0),ch,fill=(200,0,0),font=f)
img.save(P+r"\设计\字库\补字对比.png")
print("已出图")
