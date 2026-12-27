import struct, csv
d15=open(r"D:\SPACE-LIFE\家庭收藏\下学记\自制三国群英传2Mod\侦察\解包\SANGO.15","rb").read()
d20=open(r"D:\SPACE-LIFE\家庭收藏\下学记\自制三国群英传2Mod\侦察\解包\SANGO.20","rb").read()
TRAILS=list(range(0x40,0x7F))+list(range(0xA1,0xFF))
def rank_of(code):
    lead=code>>8; t=code&0xFF
    n=0; k=0
    for L in range(0xA1,0xFA):
        cnt=len(TRAILS)
        if L==0xC6: cnt=63            # 0xC6 只到 0x7E
        if L in (0xC7,0xC8): cnt=0    # 保留区
        if L<lead: n+=cnt; continue
        if L==lead:
            # 该行内不超过 t 的有效码个数
            inner=0
            for tt in TRAILS:
                if tt>t: break
                if L==0xC6 and tt>0x7E: break
                inner+=1
            if inner==0: return None
            return n+inner-1
        break
    return None
def g15(i):
    off=i*30
    return [[(struct.unpack_from(">H",d15,off+r*2)[0]>>(15-c))&1 for c in range(16)] for r in range(15)]
def blank15(i):
    return not any(any(r) for r in g15(i)) if i is not None and i<13866 else True
def art(rows,pad=0):
    return [("".join("#" if b else "." for b in r)).ljust(pad) for r in rows]
# 用原版 400 人姓名验证映射
rows=list(csv.DictReader(open(r"D:\SPACE-LIFE\家庭收藏\下学记\自制三国群英传2Mod\设计\武将.csv",encoding="utf-8-sig")))
orig=set(c for r in rows if int(r["SEQUENCE"])<=400 for c in r["NAME"].strip())
new =sorted(set(c for r in rows if int(r["SEQUENCE"])>400 for c in r["NAME"].strip()))
def check(ch):
    i=rank_of(ch.encode("big5")[0]<<8|ch.encode("big5")[1])
    return i, blank15(i)
ok=miss=0; missed=[]
for ch in sorted(orig):
    i,b=check(ch)
    if b: miss+=1; missed.append((ch,i))
    else: ok+=1
print("原版姓名用字 %d 个：命中字模 %d，空/越界 %d" % (len(orig),ok,miss))
print("  例外:", " ".join("%s(%s)"%(c,i) for c,i in missed[:20]))
print()
newmiss=[]
for ch in new:
    i,b=check(ch)
    if b: newmiss.append((ch,i))
print("新人姓名用字 %d 个，缺字 %d 个：%s" % (len(new),len(newmiss)," ".join(c for c,_ in newmiss)))
# .20 结构抽样
i=rank_of(0xA4A4); off=i*60
print("\nSANGO.20 同样序号(%d)按 60B/20行x3列解读："%i)
for r in range(20):
    b3=d20[off+r*3:off+r*3+3]
    bits="".join(format(x,"08b") for x in b3)
    print("   "+bits.replace("0",".").replace("1","#"))
