import struct
P=r"D:\SPACE-LIFE\家庭收藏\下学记\自制三国群英传2Mod"
a=open(P+r"\侦察\解包\SANGO.20","rb").read()
b=open(P+r"\设计\字库\SANGO.20","rb").read()
print("长度", len(a), len(b))
diff=[i for i in range(len(a)) if a[i]!=b[i]]
print("不同字节数", len(diff), "范围", (min(diff),max(diff)) if diff else None)
# 差异是否恰好落在这 10 个字模的 60 字节区间内
ranks=[6366,6794,8601,7420,5552,5425,5457,5468,6614,5486]
segs=set()
for r in ranks:
    for i in range(r*60,(r+1)*60): segs.add(i)
print("差异全部落在补字区间内:", all(d in segs for d in diff))
def art(dat,i):
    off=i*60; out=[]
    for r in range(20):
        bits="".join(format(dat[off+r*3+k],"08b") for k in range(3))
        out.append(bits.replace("0",".").replace("1","#"))
    return out
print("\n原档 626（王）:")
for l in art(a,626): print("  "+l)
print("\n补字后 626:")
for l in art(b,626): print("  "+l)
