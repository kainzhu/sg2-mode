import struct
P=r"D:\SPACE-LIFE\家庭收藏\下学记\自制三国群英传2Mod"
d15=open(P+r"\侦察\解包\SANGO.15","rb").read()
d20=open(P+r"\侦察\解包\SANGO.20","rb").read()
def g15(i):
    if i<0 or i>13866: return [[0]*16 for _ in range(15)]
    off=i*30
    return [[(struct.unpack_from(">H",d15,off+r*2)[0]>>(15-c))&1 for c in range(16)] for r in range(15)]
def g20(i):
    off=i*60
    return [[1 if b=="1" else 0 for b in "".join(format(d20[off+r*3+k],"08b") for k in range(3))] for r in range(20)]
def ink(g): return sum(sum(r) for r in g)
def sc(a,b):
    bb=[[b[min(19,int(y*20/15))][min(23,int(x*24/16))] for x in range(16)] for y in range(15)]
    inter=sum(1 for y in range(15) for x in range(16) if a[y][x] and bb[y][x])
    uni=sum(1 for y in range(15) for x in range(16) if a[y][x] or bb[y][x])
    return inter/uni if uni else 0
diffs=[]
for r in range(5,13860,60):
    b=g20(r)
    if ink(b)==0: continue
    best=max(((sc(g15(r+k),b),k) for k in range(-40,41)))
    diffs.append(best[1])
from collections import Counter
print("抽样 %d 个序号，最佳偏移分布：%s" % (len(diffs), Counter(diffs).most_common(8)))
print("偏移为0的比例：%.0f%%" % (100*sum(1 for d in diffs if d==0)/len(diffs)))
