P=r"D:\SPACE-LIFE\家庭收藏\下学记\自制三国群英传2Mod"
d=open(P+r"\侦察\解包\SANGO.15","rb").read()
def a30(i):
    off=i*30; out=[]
    for r in range(15):
        w=(d[off+r*2]<<8)|d[off+r*2+1]
        out.append("".join("#" if (w>>(15-c))&1 else "." for c in range(16)))
    return out
def a15(i):
    off=i*15; out=[]
    for r in range(15):
        b=d[off+r]
        out.append("".join("#" if (b>>(7-c))&1 else "." for c in range(8)))
    return out
for i in [537,626]:
    print("== 30B/16px 解读 序号%d ==" % i)
    for r in a30(i): print("   "+r)
print("== 15B/8px 解读 序号 %d ==" % (537*2))
for k in range(1074,1078):
    print("  -- %d" % k)
    for r in a15(k): print("     "+r)
print("== 15B/8px 解读 序号 %d ==" % (626*2))
for k in range(1251,1255):
    print("  -- %d" % k)
    for r in a15(k): print("     "+r)
