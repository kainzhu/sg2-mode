import struct
P=r"D:\SPACE-LIFE\家庭收藏\下学记\自制三国群英传2Mod"
d15=open(P+r"\侦察\解包\SANGO.15","rb").read()
d20=open(P+r"\侦察\解包\SANGO.20","rb").read()
def g15(i):
    off=i*30
    return [[(struct.unpack_from(">H",d15,off+r*2)[0]>>(15-c))&1 for c in range(16)] for r in range(15)]
def g20(i):
    off=i*60
    return [[1 if b=="1" else 0 for b in "".join(format(d20[off+r*3+k],"08b") for k in range(3))] for r in range(20)]
def ink(g): return sum(sum(r) for r in g)
def score(a,b):
    bb=[[b[min(19,int(y*20/15))][min(23,int(x*24/16))] for x in range(16)] for y in range(15)]
    inter=sum(1 for y in range(15) for x in range(16) if a[y][x] and bb[y][x])
    uni=sum(1 for y in range(15) for x in range(16) if a[y][x] or bb[y][x])
    return (inter/uni if uni else 0)
good=0; bad=[]
for r in range(1,13867):
    a=g15(r); b=g20(r)
    if ink(a)==0 or ink(b)==0: continue
    s=score(a,b)
    if s>=0.45: good+=1
    else: bad.append((s,r))
print("同序号：一致 %d，不一致 %d" % (good,len(bad)))
bad.sort(); print("最差 8:", ["r=%d s=%.2f"%(r,s) for s,r in bad[:8]])
for s,r in bad[:4]:
    best=max(((score(g15(r+k),g20(r)),r+k) for k in range(-8,9)))
    print("   r=%d 原%.2f -> 最佳 r=%d %.2f" % (r,s,best[1],best[0]))
print("\n中(537) 王(626) 在 .15 的字模：")
for name,r in [("中",537),("王",626)]:
    print(" -- %s r=%d"%(name,r))
    for row in g15(r): print("    "+"".join("#" if v else "." for v in row))
