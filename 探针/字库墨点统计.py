import struct, csv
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
def g15(i):
    off=i*30
    return [[(struct.unpack_from(">H",d15,off+r*2)[0]>>(15-c))&1 for c in range(16)] for r in range(15)]
def ink(i):
    g=g15(i); return sum(sum(r) for r in g)
rows=list(csv.DictReader(open(P+r"\设计\武将.csv",encoding="utf-8-sig")))
new=sorted(set(c for r in rows if int(r["SEQUENCE"])>400 for c in r["NAME"].strip()))
print("%-3s %-6s %-5s %s"%("字","Big5","序号","墨点数"))
stat=[]
for ch in new:
    b=ch.encode("big5"); i=rank_of(b[0]<<8|b[1]); k=ink(i) if i is not None and i<13866 else -1
    stat.append((k,ch,i)); 
stat.sort()
for k,ch,i in stat[:18]: print("%-3s 0x%04X %-5s %d"%(ch, ord(ch) if False else (ch.encode("big5")[0]<<8|ch.encode("big5")[1]), i, k))
print("...")
for k,ch,i in stat[-6:]: print("%-3s 0x%04X %-5s %d"%(ch, (ch.encode("big5")[0]<<8|ch.encode("big5")[1]), i, k))
print("\n【姬】序号", rank_of(0xAE56))
for r in g15(rank_of(0xAE56)): print("   "+"".join("#" if b else "." for b in r))
print("【宓】序号", rank_of(0xBDE5))
for r in g15(rank_of(0xBDE5)): print("   "+"".join("#" if b else "." for b in r))
