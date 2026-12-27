import struct
d=open(r"D:\SPACE-LIFE\家庭收藏\下学记\自制三国群英传2Mod\侦察\解包\SANGO.15","rb").read()
def rows(i):
    off=i*30
    return [[(struct.unpack_from(">H",d,off+r*2)[0]>>(15-c))&1 for c in range(16)] for r in range(15)]
def art(i):
    rr=rows(i); out=[]
    for y in range(15): out.append("".join("#" if b else "." for b in rr[y]))
    return out
def show(idxs):
    arts=[art(i) for i in idxs]
    hdr=" ".join(" %-16d"%i for i in idxs)
    print(hdr)
    for y in range(15):
        print(" ".join(arts[k][y] for k in range(len(idxs))))
# 假设 字模序号 = Big5 有效码的序号(0基)，验证 中(0xA4A4) 王(0xA4FD) 元(0xA4B8)
def rank(code):
    lead=code>>8; trail=code&0xFF
    trails=[t for t in list(range(0x40,0x7F))+list(range(0xA1,0xFF))]
    if lead<0xA1 or lead>0xF9 and lead!=0xF9: pass
    n=0
    for L in range(0xA1,lead):
        n+=len([t for t in trails if not (L==0xC6 and t>0x7E) and not (L in (0xC7,0xC8))]) 
    n+=sum(1 for t in trails if t<=trail)
    return n-1
for ch,code in [("中",0xA4A4),("元",0xA4B8),("王",0xA4FD)]:
    r=rank(code); print(ch,"码0x%04X 推算序号 %d" % (code,r))
show([rank(0xA4A4),rank(0xA4B8),rank(0xA4FD)])
