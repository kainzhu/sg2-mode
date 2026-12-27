import struct, csv
P=r"D:\SPACE-LIFE\家庭收藏\下学记\自制三国群英传2Mod"
d20=open(P+r"\侦察\解包\SANGO.20","rb").read()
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
def g20(i):
    off=i*60; out=[]
    for r in range(20):
        bits=""
        for k in range(3):
            bits+=format(d20[off+r*3+k],"08b")
        out.append([1 if b=="1" else 0 for b in bits])
    return out
def art20(i):
    return ["".join("#" if b else "." for b in r) for r in g20(i)]
def ink20(i): return sum(sum(r) for r in g20(i)) if i is not None and i<13866 else -1
for ch in ["姬","王","元","宓","甄"]:
    c=ch.encode("big5"); i=rank_of(c[0]<<8|c[1])
    print("【%s】0x%04X 序号%d 墨点%d"%(ch,c[0]<<8|c[1],i,ink20(i)))
    for r in art20(i): print("   "+r)
    print()
