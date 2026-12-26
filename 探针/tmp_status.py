import csv
data = open(r"D:\Games\SG2\SAVES\SANGO10.SAV","rb").read()
REC=287; NAME_OFF=222
rows=[r for r in csv.DictReader(open(r"设计\武将.csv",encoding="utf-8-sig"))]
rows.sort(key=lambda r:int(r["SEQUENCE"]))
recs={}
for r in rows:
    b=r["NAME"].strip().encode("cp950"); i=data.find(b)
    while i>=0:
        if i%REC==NAME_OFF: recs[r["NAME"].strip()]=i-NAME_OFF; break
        i=data.find(b,i+1)
present=[r for r in rows if r["POS5"].strip()!="未"]
absent=[r for r in rows if r["POS5"].strip()=="未"]
print("登场",len(present),"未",len(absent))
cands=[]
for f in range(REC):
    vp={data[recs[r["NAME"].strip()]+f] for r in present}
    va={data[recs[r["NAME"].strip()]+f] for r in absent}
    if not (vp & va):
        cands.append((f, sorted(vp), sorted(va)))
print("可分离字段:", len(cands))
for f,vp,va in cands: print("  offset",f,"登场值",vp,"未登场值",va)
# 再看几个近邻字节，确认语义
for f in [c[0] for c in cands][:4]:
    print("offset",f,"每记录附近8字节示例(登场/未):")
    for r in (present[0], absent[0]):
        o=recs[r["NAME"].strip()]
        print("   ",r["NAME"], data[o+f-2:o+f+3].hex(), "值", data[o+f])
