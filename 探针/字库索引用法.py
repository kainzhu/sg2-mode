import struct
P=r"D:\SPACE-LIFE\家庭收藏\下学记\自制三国群英传2Mod"
d=open(P+r"\侦察\解包\SANGO.15","rb").read()
idx=open(P+r"\侦察\解包\SANGO.IDX","rb").read()
U=lambda i: struct.unpack_from("<H",idx,i*2)[0]
vals=[U(i) for i in range(len(idx)//2)]
nz=[v for v in vals if v>0]
print("IDX 条目",len(vals),"非零",len(nz),"最大",max(vals),"最小非零",min(nz))
print("0..13866 是否被覆盖:", len(set(v for v in vals if v<=13866)))
def art(i):
    off=i*30; out=[]
    for r in range(15):
        w=(d[off+r*2]<<8)|d[off+r*2+1]
        out.append("".join("#" if (w>>(15-c))&1 else "." for c in range(16)))
    return out
for ch,rank in [("中",537),("王",626),("元",557)]:
    v=U(rank)
    print("\n%s rank=%d -> IDX=%d" % (ch,rank,v))
    if 0<v<13867:
        for r in art(v): print("   "+r)
