import struct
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
def ink15(i):
    if i is None or i>=13866: return -1
    off=i*30; s=0
    for r in range(15):
        s+=bin(struct.unpack_from(">H",d15,off+r*2)[0]).count("1")
    return s
print("按首字节统计字模覆盖（有墨点的字数/该行总码数）：")
for L in range(0xA1,0xFA):
    if L in (0xC7,0xC8): continue
    codes=[t for t in TRAILS if not (L==0xC6 and t>0x7E)]
    n=len(codes); have=0
    for t in codes:
        if ink15(rank_of(L<<8|t))>0: have+=1
    if L%0x04==0 or have==0 or have==n:
        print("  首字节 0x%02X: %3d/%3d  覆盖率 %.0f%%" % (L,have,n,100*have/n))
