import hashlib,os
P=r"D:\SPACE-LIFE\家庭收藏\下学记\自制三国群英传2Mod"
pak=open(r"D:\Games\SG2\Sango2.PAK","rb"); pak.seek(504175); region=pak.read(832020); pak.close()
patch=open(os.path.join(P,r"设计\字库\SANGO.20"),"rb").read()
print("PAK区段与补丁文件一致:", region==patch)
print("SHA256:", hashlib.sha256(region).hexdigest()[:16])
orig=open(os.path.join(P,r"备份\字库补丁前_SANGO20.pak区段.bin"),"rb").read()
print("与备份(原厂)不同字节数:", sum(1 for a,b in zip(orig,region) if a!=b))
