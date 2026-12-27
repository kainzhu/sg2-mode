# -*- coding: utf-8 -*-
"""C1 城池容量只读侦察：反汇编与 TotalCity 相关的代码，并扫描城池结构体尺寸/容量常量。

只读，不改 exe 一个字节。用法：
  python 城池容量探.py 0x42D91C 40
  python 城池容量探.py scan
"""
import re
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "py_lib"))
from capstone import CS_ARCH_X86, CS_MODE_32, Cs  # noqa: E402

EXE = Path(r"D:\Games\SG2\Sango2.exe")
IMAGE_BASE = 0x400000
TOTAL_CITY = 0x4BD278


def sections(buf):
    pe = struct.unpack_from("<I", buf, 0x3C)[0]
    nsec = struct.unpack_from("<H", buf, pe + 6)[0]
    opt = struct.unpack_from("<H", buf, pe + 20)[0]
    tab = pe + 24 + opt
    out = []
    for i in range(nsec):
        o = tab + i * 40
        name = buf[o:o + 8].rstrip(b"\0").decode("ascii", "replace")
        vs, va, rs, rp = struct.unpack_from("<IIII", buf, o + 8)
        out.append(dict(name=name, va=va, vs=vs, raw=rs, rp=rp))
    return out


def va_to_off(secs, va):
    for s in secs:
        base = IMAGE_BASE + s["va"]
        if base <= va < base + max(s["vs"], s["raw"]):
            return s["rp"] + (va - base)
    return None


def disasm_window(buf, secs, va, count):
    off = va_to_off(secs, va)
    md = Cs(CS_ARCH_X86, CS_MODE_32)
    md.detail = True
    print(f"窗口 0x{va:X} 起 {count} 条")
    print("-" * 78)
    n = 0
    for ins in md.disasm(buf[off:off + count * 8], va):
        note = ""
        if "0x4bd278" in ins.op_str.lower() or "[0x4bd278]" in ins.op_str.lower():
            note += "   <== TotalCity"
        for tok in ins.op_str.replace(",", " ").split():
            if tok.startswith("0x"):
                try:
                    v = int(tok, 16)
                except ValueError:
                    continue
                if v in (0x3C, 0x40, 0xB2, 0x42, 0x3D):
                    note += f"   [常量 {v}]"
        print(f"0x{ins.address:X}: {ins.mnemonic} {ins.op_str:<44}{note}")
        n += 1
        if n >= count:
            break


def scan(buf, secs):
    text = next(s for s in secs if s["name"] == ".text")
    lo, hi = text["rp"], text["rp"] + text["raw"]
    base = IMAGE_BASE + text["va"]
    body = buf[lo:hi]

    def hits(pat, label):
        found = [base + m.start() for m in re.finditer(re.escape(bytes.fromhex(pat)), body)]
        print(f"{label}（{pat}）: {len(found)} 处")
        for va in found[:14]:
            print(f"   0x{va:X}")
        return found

    print("=== 城池结构体尺寸 / 容量常量扫描 ===")
    hits("6bc0b2", "imul eax,eax,0xB2 (178 城结构体)")
    hits("69c0b2000000", "imul eax,eax,178")
    hits("3d40000000", "cmp eax,0x40 (64)")
    hits("3d3c000000", "cmp eax,0x3C (60)")
    hits("83f840", "cmp eax,0x40")
    hits("83f83c", "cmp eax,0x3C")
    hits("83fd40", "cmp ebp,0x40")
    hits("83fd3c", "cmp ebp,0x3C")
    hits("83f93c", "cmp ecx,0x3C")
    hits("83fa3c", "cmp edx,0x3C")

    print("\n=== 所有引用 TotalCity(0x4BD278) 的位置 ===")
    found = [base + m.start() for m in re.finditer(re.escape(struct.pack("<I", TOTAL_CITY)), body)]
    for va in found:
        print(f"   0x{va:X}")


def main():
    buf = EXE.read_bytes()
    secs = sections(buf)
    if len(sys.argv) > 1 and sys.argv[1] == "scan":
        scan(buf, secs)
    else:
        va = int(sys.argv[1], 16) if len(sys.argv) > 1 else 0x42D91C
        count = int(sys.argv[2]) if len(sys.argv) > 2 else 40
        disasm_window(buf, secs, va, count)


if __name__ == "__main__":
    main()
