from PIL import Image, ImageDraw, ImageFont
P=r"D:\SPACE-LIFE\家庭收藏\下学记\自制三国群英传2Mod"
a=open(P+r"\侦察\解包\SANGO.20","rb").read()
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
def rk(ch):
    c=ch.encode("big5"); return rank_of(c[0]<<8|c[1])
def g20(dat,i):
    off=i*60
    return [[1 if b=="1" else 0 for b in "".join(format(dat[off+r*3+k],"08b") for k in range(3))] for r in range(20)]
def render(ch,fp,size,th):
    f=ImageFont.truetype(fp,size); img=Image.new("L",(72,72),0)
    ImageDraw.Draw(img).text((22,14),ch,fill=255,font=f)
    bb=img.getbbox()
    if not bb: return [[0]*24 for _ in range(20)]
    crop=img.crop(bb); w,h=crop.size
    cv=[[0]*24 for _ in range(20)]
    ox=max(0,(24-w)//2); oy=2
    for y in range(h):
        for x in range(w):
            if crop.getpixel((x,y))>th and 0<=y+oy<20 and 0<=x+ox<24: cv[y+oy][x+ox]=1
    return cv
cands=[]
for size in (18,19,20,21):
    for th in (80,100,120):
        cands.append(("msjh %d/%d"%(size,th), render("琰",r"C:\Windows\Fonts\msjh.ttc",size,th)))
cands.insert(0,("库:琰(空)", g20(a,rk("琰"))))
cands.append(("库:甄", g20(a,rk("甄"))))
S=13
img=Image.new("RGB",(len(cands)*(24*S+12)+12, 20*S+44),(252,252,252)); dr=ImageDraw.Draw(img)
f=ImageFont.truetype(r"C:\Windows\Fonts\msjh.ttc",13)
for i,(lab,gg) in enumerate(cands):
    x0=12+i*(24*S+12); y0=26
    for y in range(20):
        for x in range(24):
            if gg[y][x]: dr.rectangle([x0+x*S,y0+y*S,x0+x*S+S-1,y0+y*S+S-1],fill=(20,20,20))
    dr.text((x0,4),lab,fill=(180,0,0),font=f)
img.save(P+r"\设计\字库\字体选型.png")
print("ok")
