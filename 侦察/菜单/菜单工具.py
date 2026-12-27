"""Sango2.exe PE 读写小工具（菜单逆向用）。

用法示例：
    python 侦察\菜单\菜单工具.py map            # 打印段表
    python 侦察\菜单\菜单工具.py str 0x48666d  # 打印该地址起的 Big5 字符串
"""
import struct
import sys
from pathlib import Path

EXE = Path(r"D:\Games\SG2\Sango2.exe")


class Pe:
    def __init__(self, path=EXE):
        self.path = Path(path)
        self.raw = bytearray(self.path.read_bytes())
        pe = struct.unpack_from("<I", self.raw, 0x3C)[0]
        self.pe_off = pe
        self.nsec = struct.unpack_from("<H", self.raw, pe + 6)[0]
        optsz = struct.unpack_from("<H", self.raw, pe + 20)[0]
        self.image_base = struct.unpack_from("<I", self.raw, pe + 24 + 28)[0]
        self.sec_table = pe + 24 + optsz
        self.secs = []
        for i in range(self.nsec):
            o = self.sec_table + i * 40
            name = bytes(self.raw[o:o + 8]).rstrip(b"\0").decode(errors="replace")
            vsize, va, rsize, rptr = struct.unpack_from("<IIII", self.raw, o + 8)
            self.secs.append(dict(name=name, va=self.image_base + va, vsize=vsize,
                                  rptr=rptr, rsize=rsize, hdr=o))

    def va2off(self, va):
        for s in self.secs:
            if s["va"] <= va < s["va"] + s["rsize"]:
                return s["rptr"] + (va - s["va"])
        return None

    def off2va(self, off):
        for s in self.secs:
            if s["rptr"] <= off < s["rptr"] + s["rsize"]:
                return s["va"] + (off - s["rptr"])
        return None

    def cstr(self, va, n=40, minlen=2):
        o = self.va2off(va)
        if o is None:
            return None
        s = bytes(self.raw[o:o + n]).split(b"\0")[0]
        if len(s) < minlen:
            return None
        try:
            t = s.decode("big5")
        except Exception:
            return None
        if not all(0x20 <= c < 0x7F or c >= 0x81 for c in s):
            return None
        return t

    def dump_struct(self, va, n, label=""):
        o = self.va2off(va)
        print(f"--- {label} {va:#010x} ({n:#x} B)")
        for i in range(0, n, 4):
            v = struct.unpack_from("<I", self.raw, o + i)[0]
            tag = " <code>" if 0x401000 <= v < 0x47D400 else ""
            s = self.cstr(v, 30)
            if s:
                tag += f'  "{s}"'
            print(f"  +{i:#04x} {v:#010x}{tag}")


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return
    pe = Pe()
    cmd = sys.argv[1]
    if cmd == "map":
        print(f"ImageBase {pe.image_base:#x}  sections {pe.nsec}")
        for s in pe.secs:
            print(f"  {s['name']:8s} VA={s['va']:#010x} VSize={s['vsize']:#08x} Raw={s['rptr']:#08x} RawSize={s['rsize']:#08x}")
    elif cmd == "str":
        va = int(sys.argv[2], 16)
        print(repr(pe.cstr(va, 40, 1)))
    elif cmd == "struct":
        va = int(sys.argv[2], 16)
        n = int(sys.argv[3], 16) if len(sys.argv) > 3 else 0x60
        pe.dump_struct(va, n)
    else:
        print(__doc__)


if __name__ == "__main__":
    main()
