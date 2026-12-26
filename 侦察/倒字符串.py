"""只读：把 exe 指定 VA 区间里的 ASCII 字符串倒出来，用于识别 INI 键名与格式串。
用法：python 倒字符串.py 0x48C340 0x48C620
"""
import sys, struct

EXE = r"D:\Games\SGQYZ2\Sango2.exe"
IMAGE_BASE = 0x400000

def load_sections(buf):
    pe = struct.unpack_from("<I", buf, 0x3C)[0]
    nsec = struct.unpack_from("<H", buf, pe + 6)[0]
    opt = struct.unpack_from("<H", buf, pe + 20)[0]
    sec_tab = pe + 24 + opt
    secs = []
    for i in range(nsec):
        o = sec_tab + i * 40
        secs.append(dict(name=buf[o:o + 8].rstrip(b"\0").decode("ascii", "replace"),
                         va=struct.unpack_from("<I", buf, o + 12)[0],
                         vs=struct.unpack_from("<I", buf, o + 8)[0],
                         raw=struct.unpack_from("<I", buf, o + 16)[0],
                         rp=struct.unpack_from("<I", buf, o + 20)[0]))
    return secs

def va_to_off(secs, va):
    for s in secs:
        base = IMAGE_BASE + s["va"]
        if base <= va < base + max(s["vs"], s["raw"]):
            return s["rp"] + (va - base)
    return None

buf = open(EXE, "rb").read()
secs = load_sections(buf)
lo = int(sys.argv[1], 16)
hi = int(sys.argv[2], 16)
o1, o2 = va_to_off(secs, lo), va_to_off(secs, hi)
chunk = buf[o1:o2]
cur = b""
cur_start = 0
for i, ch in enumerate(chunk):
    if 0x20 <= ch < 0x7F:
        if not cur:
            cur_start = i
        cur += bytes([ch])
    else:
        if len(cur) >= 3:
            print(f"0x{lo + cur_start:06X}: {cur.decode('ascii')}")
        cur = b""
if len(cur) >= 3:
    print(f"0x{lo + cur_start:06X}: {cur.decode('ascii')}")
