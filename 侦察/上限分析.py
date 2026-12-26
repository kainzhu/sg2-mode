"""只读反汇编辅助：在 Sango2.exe 的 .text 里按地址窗口反汇编，用于寻找武将数组的容量与装载循环上限。
不修改任何字节，只解析与打印。
用法：
  python 上限分析.py 0x40695B 80
  python 上限分析.py 0x42D1AD 120
需先设置 PYTHONPATH 指向 ..\\侦察\\py_lib（capstone 装在那里）
"""
import sys, struct
from capstone import Cs, CS_ARCH_X86, CS_MODE_32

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
        name = buf[o:o + 8].rstrip(b"\0").decode("ascii", "replace")
        vs, va, rs, rp = struct.unpack_from("<IIII", buf, o + 8)
        secs.append(dict(name=name, va=va, vs=vs, raw=rs, rp=rp))
    return secs

def va_to_off(secs, va):
    for s in secs:
        base = IMAGE_BASE + s["va"]
        if base <= va < base + max(s["vs"], s["raw"]):
            return s["rp"] + (va - base)
    return None

def main():
    va = int(sys.argv[1], 16) if len(sys.argv) > 1 else 0x40695B
    count = int(sys.argv[2]) if len(sys.argv) > 2 else 80
    back = int(sys.argv[3], 16) if len(sys.argv) > 3 and sys.argv[3] != "func" else 0

    buf = open(EXE, "rb").read()
    secs = load_sections(buf)
    if sys.argv[3:4] == ["func"]:
        # 向前找最近的函数开头（55 8B EC = push ebp; mov ebp, esp）
        o = va_to_off(secs, va)
        start_off = None
        for k in range(o, max(o - 0x4000, 0), -1):
            if buf[k] == 0x55 and buf[k + 1] == 0x8B and buf[k + 2] == 0xEC:
                start_off = k
                break
        if start_off is not None:
            text = next(s for s in secs if s["name"] == ".text")
            start = IMAGE_BASE + text["va"] + (start_off - text["rp"])
            off = start_off
            print(f"[函数入口 0x{start:X}]")
        else:
            start, off = va, o
    else:
        start = va - back
        off = va_to_off(secs, start)
    if off is None:
        print("地址不在任何节内")
        return

    text = next(s for s in secs if s["name"] == ".text")
    text_lo, text_hi = IMAGE_BASE + text["va"], IMAGE_BASE + text["va"] + text["vs"]
    data_sec = next(s for s in secs if s["name"] == ".data")
    data_lo, data_hi = IMAGE_BASE + data_sec["va"], IMAGE_BASE + data_sec["va"] + data_sec["vs"]

    md = Cs(CS_ARCH_X86, CS_MODE_32)
    md.detail = True

    print(f"窗口 0x{start:X} 起 {count} 条  (.text 0x{text_lo:X}-0x{text_hi:X}, .data 0x{data_lo:X}-0x{data_hi:X})")
    print("-" * 78)
    shown = 0
    for ins in md.disasm(buf[off:off + count * 8], start):
        note = ""
        if ins.address == va:
            note = "   <== 引用 INI 键名的位置"
        ops = f"{ins.mnemonic} {ins.op_str}"
        # 标注立即数里的可疑容量值
        for tok in ins.op_str.replace(",", " ").split():
            if tok.startswith("0x"):
                try:
                    v = int(tok, 16)
                except ValueError:
                    continue
                if v in (0x190, 0x1C0, 0x200, 0x1F4):
                    note += f"   [常量 {v} = {v}，可能是武将数上限]"
        # 标注访问 .data 的偏移
        if "0x48" in ins.op_str or "0x49" in ins.op_str or "0x4a" in ins.op_str or "0x4b" in ins.op_str or "0x4c" in ins.op_str or "0x4d" in ins.op_str:
            note += "   [触及 .data]"
        print(f"0x{ins.address:X}: {ops:<42}{note}")
        shown += 1
        if shown >= count:
            break

if __name__ == "__main__":
    main()
