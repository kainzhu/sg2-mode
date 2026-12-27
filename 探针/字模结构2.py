import struct
d=open(r"D:\SPACE-LIFE\家庭收藏\下学记\自制三国群英传2Mod\侦察\解包\SANGO.15","rb").read()
print("文件",len(d))
# 找最长的连续 0xFF
best=(0,0); run=0; start=0
for i,b in enumerate(d):
    if b==0xFF:
        if run==0: start=i
        run+=1
        if run>best[0]: best=(run,start)
    else: run=0
print("最长 0xFF 连续段: 长度 %d 起点 %d 终点 %d" % (best[0], best[1], best[1]+best[0]))
# 各段统计：按 30 字节为一行打印前 8 个"字模"
print("\n前 6 个 30 字节块:")
for k in range(6):
    off=k*30
    print(" -- 块%d (off %d)" % (k,off))
    for r in range(15):
        w=struct.unpack_from(">H",d,off+r*2)[0]
        print("   "+"".join("#" if (w>>(15-c))&1 else "." for c in range(16)))
print("\n末 60 字节:", d[-60:].hex())
print("文件前 32 字节:", d[:32].hex())
