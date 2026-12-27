import struct
P=r"D:\SPACE-LIFE\家庭收藏\下学记\自制三国群英传2Mod"
d15=open(P+r"\侦察\解包\SANGO.15","rb").read()
d20=open(P+r"\侦察\解包\SANGO.20","rb").read()
idx=open(P+r"\侦察\解包\SANGO.IDX","rb").read()
U=lambda i: struct.unpack_from("<H",idx,i*2)[0]
def g15(i):
    off=i*30
    return [[(d15[off+r*2]>>(15-c))&1 for c in range(16)] for r in range(15)] if 0<i<13867 else [[0]*16 for _ in range(15)]
def g20(i):
    off=i*60; out=[]
    for r in range(20):
        bits="".join(format(d20[off+r*3+k],"08b") for k in range(3))
        out.append([1 if b=="1" else 0 for b in bits])
    return out
def art(g):
    return ["".join("#" if v else "." for v in row) for row in g]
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
def idx_pos(code, base):
    lead=code>>8; t=code&0xFF
    off=(63+(t-0x80)) if t>=0x80 else (t-0x40)
    return (lead-base)*190+off
def score(a,b):
    # a:15x16, b:20x24 -> 由 .20 缩到 16x15 后比对
    bb=[[0]*16 for _ in range(15)]
    for y in range(15):
        for x in range(16):
            bb[y][x]=b[min(19,int(y*20/15))][min(23,int(x*24/16))]
    inter=sum(1 for y in range(15) for x in range(16) if a[y][x] and bb[y][x])
    uni=sum(1 for y in range(15) for x in range(16) if a[y][x] or bb[y][x])
    return inter/uni if uni else 0
for base in (0x80,0x81,0xA0,0xA1):
    tot=0; det=[]
    for ch in ["中","王","元","甄","張","曹"]:
        c=ch.encode("big5"); code=c[0]<<8|c[1]
        r=rank_of(code); j=idx_pos(code,base)
        v=U(j) if 0<=j<19000 else 0
        s=score(g15(v), g20(r)) if v else 0
        tot+=s; det.append("%s:%.2f(v=%d,j=%d)"%(ch,s,v,j))
    print("base 0x%02X 平均 %.3f  %s" % (base,tot/6," ".join(det)))
