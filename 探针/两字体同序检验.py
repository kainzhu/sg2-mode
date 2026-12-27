import struct
P=r"D:\SPACE-LIFE\家庭收藏\下学记\自制三国群英传2Mod"
d15=open(P+r"\侦察\解包\SANGO.15","rb").read()
d20=open(P+r"\侦察\解包\SANGO.20","rb").read()
def g15(i):
    off=i*30
    return [[(d15[off+r*2]>>(15-c))&1 for c in range(16)] for r in range(15)]
def g20(i):
    off=i*60
    return [[1 if b=="1" else 0 for b in "".join(format(d20[off+r*3+k],"08b") for k in range(3))] for r in range(20)]
def ink(g): return sum(sum(r) for r in g)
def score(a,b):
    bb=[[b[min(19,int(y*20/15))][min(23,int(x*24/16))] for x in range(16)] for y in range(15)]
    inter=sum(1 for y in range(15) for x in range(16) if a[y][x] and bb[y][x])
    uni=sum(1 for y in range(15) for x in range(16) if a[y][x] or bb[y][x])
    return (inter/uni if uni else 0)
noff=[]; good=0; bad=0
for r in range(1,13867):
    a=g15(r); b=g20(r)
    if ink(a)==0 or ink(b)==0: continue
    s=score(a,b)
    if s>=0.45: good+=1
    else:
        bad+=1; noff.append((s,r))
print("同序号比对：一致 %d，不一致 %d" % (good,bad))
noff.sort()
print("最不一致前 10:", ["r=%d s=%.2f"%(r,s) for s,r in noff[:10]])
# 一致性检验：对几个不一致的 r，在邻域里找最佳匹配
print("\n邻域搜索（看是否整体错位）：")
for s,r in noff[:6]:
    best=max(((score(g15(r+k),g20(r)),r+k) for k in range(-6,7)))
    print("   r=%d 原分%.2f -> 最佳 r=%d 分%.2f" % (r,s,best[1],best[0]))
