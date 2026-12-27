import struct, os, shutil, hashlib
P=r"D:\SPACE-LIFE\家庭收藏\下学记\自制三国群英传2Mod"
PAK=r"D:\Games\SG2\Sango2.PAK"
f=open(PAK,"rb"); head=f.read(24)
assert head[:4]==b"PAKS"
n,idxoff=struct.unpack_from("<I",head,4)[0], struct.unpack_from("<I",head,8)[0]
print("索引记录数 %d 索引起点 %d" % (n, idxoff))
f.seek(idxoff); idx=f.read(n*64)
target=None
for i in range(n):
    off=i*64
    size,doff=struct.unpack_from("<II",idx,off)
    name=idx[off+0x18:off+0x40].split(b"\x00")[0].decode("ascii","ignore")
    if name.upper() in ("SANGO.20","SANGO.15","SANGO.IDX"):
        print("  %-10s size=%d offset=%d" % (name,size,doff))
        if name.upper()=="SANGO.20": target=(name,size,doff)
name,size,doff=target
orig=open(os.path.join(P,r"侦察\解包\SANGO.20"),"rb").read()
patched=open(os.path.join(P,r"设计\字库\SANGO.20"),"rb").read()
f.seek(doff); cur=f.read(size)
print("PAK 内该文件大小 = %d，与解包原件一致: %s" % (size, cur==orig))
bak=os.path.join(P,r"备份\字库补丁前_SANGO20.pak区段.bin")
os.makedirs(os.path.dirname(bak), exist_ok=True)
open(bak,"wb").write(cur)
print("已备份原始区段:", bak, len(cur), "字节")
f.close()
with open(PAK,"r+b") as g:
    g.seek(doff); g.write(patched); g.flush(); os.fsync(g.fileno())
with open(PAK,"rb") as g:
    g.seek(doff); back=g.read(size)
print("写回校验与补丁文件一致:", back==patched)
print("补丁文件 SHA256:", hashlib.sha256(patched).hexdigest()[:16])
print("PAK 文件总大小:", os.path.getsize(PAK))
