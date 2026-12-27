# -*- coding: utf-8 -*-
"""C3 菜单改造（阶段一）：给城市指令菜单加第 7 项「在野武將」。

改法（只动 Sango2.exe，PAK/TIMES/存档不碰）：
  1. 文件末尾追加新 PE 段 .mod（0x1000 B）：7 项菜单记录副本 + 第 7 项的 handler 代码 + 标签字符串。
  2. .data 改两个 dword：0x487570（项数 6→7）、0x487574（项数组指针 → 新数组）。
  3. PE 头：NumberOfSections 5→6、SizeOfImage 扩到 0x4E0000。

用法：
    python 设计\菜单改造.py --apply      # 打补丁（自动备份）
    python 设计\菜单改造.py --revert     # 按记录的原字节回滚
    python 设计\菜单改造.py --check      # 只读检查当前 exe 是否已是补丁态
"""
import argparse
import hashlib
import json
import shutil
import struct
import sys
from datetime import datetime
from pathlib import Path

EXE = Path(r"D:\Games\SG2\Sango2.exe")
BACKUP_ROOT = Path(r"D:\SPACE-LIFE\家庭收藏\下学记\自制三国群英传2Mod\_回收")
STATE = Path(r"D:\SPACE-LIFE\家庭收藏\下学记\自制三国群英传2Mod\侦察\菜单\patch_state.json")

# 原始数据段结构（见 侦察\菜单\菜单结构.md）
MENU_REC = 0x487558          # 城市菜单窗口记录的 +0x18（几何锚点，项记录 +0x34 一致指向它）
ITEMS_COUNT = 0x487570       # +0x30 项数
ITEMS_PTR = 0x487574         # +0x34 项数组指针（= 首项记录 + 0x18）
ITEM0 = 0x4873F0             # 首项记录
ITEM_SIZE = 0x38
N_OLD = 6

# 新增项几何：7 项全部塞进 0x70×0xcf 的面板内（行距 0x16，末项底 0xC8 < 0xCF）
ITEM_X = 0x10
ITEM_Y0 = 0x30
ITEM_DY = 0x16
ITEM_W = 0x50
ITEM_H = 0x14

SEC_NAME = b".mod"
SEC_SIZE = 0x1000
ITEM_TABLE_OFF = 0x100       # 7 项记录在新段内的偏移
CODE_OFF = 0x300
LABEL_OFF = 0x500

TEXT_LO, TEXT_HI = 0x401000, 0x47D400


# ---------------------------------------------------------------- PE 基础
class Pe:
    def __init__(self, raw):
        self.raw = bytearray(raw)
        pe = struct.unpack_from("<I", self.raw, 0x3C)[0]
        self.pe_off = pe
        optsz = struct.unpack_from("<H", self.raw, pe + 20)[0]
        self.image_base = struct.unpack_from("<I", self.raw, pe + 24 + 28)[0]
        self.sizeofimage_off = pe + 24 + 56
        self.sec_table = pe + 24 + optsz
        self.nsec = struct.unpack_from("<H", self.raw, pe + 6)[0]
        self.file_align = struct.unpack_from("<I", self.raw, pe + 24 + 36)[0]
        self.sec_align = struct.unpack_from("<I", self.raw, pe + 24 + 32)[0]
        self.sizeofheaders = struct.unpack_from("<I", self.raw, pe + 24 + 60)[0]
        self.secs = []
        for i in range(self.nsec):
            o = self.sec_table + i * 40
            name = bytes(self.raw[o:o + 8]).rstrip(b"\0").decode(errors="replace")
            vsize, va, rsize, rptr = struct.unpack_from("<IIII", self.raw, o + 8)
            self.secs.append(dict(name=name, hdr=o, va=self.image_base + va,
                                  vsize=vsize, rsize=rsize, rptr=rptr))

    def va2off(self, va):
        for s in self.secs:
            if s["va"] <= va < s["va"] + s["rsize"]:
                return s["rptr"] + (va - s["va"])
        return None

    def r32(self, va):
        return struct.unpack_from("<I", self.raw, self.va2off(va))[0]

    def w32(self, va, v):
        struct.pack_into("<I", self.raw, self.va2off(va), v)


def align(v, a):
    return (v + a - 1) // a * a


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


# ---------------------------------------------------------------- 极小汇编器
class Asm:
    """只覆盖本补丁用到的指令；标签用 rel32 跳转，避免手算偏移出错。"""

    def __init__(self, base):
        self.base = base
        self.buf = bytearray()
        self.labels = {}
        self.fixups = []      # (pos, label, kind)

    def here(self):
        return self.base + len(self.buf)

    def label(self, name):
        self.labels[name] = len(self.buf)

    def _rel32_call(self, target_va):
        pos = len(self.buf)
        self.buf += b"\xE8\x00\x00\x00\x00"
        self.fixups.append((pos + 1, target_va, "abs"))   # 绝对目标

    def _rel32_jmp(self, name, cc=None):
        pos = len(self.buf)
        if cc is None:
            self.buf += b"\xE9\x00\x00\x00\x00"
        else:
            self.buf += b"\x0F" + bytes([0x80 + cc]) + b"\x00\x00\x00\x00"
            pos += 1
            self.fixups.append((pos + 1, name, "rel"))
            return
        self.fixups.append((pos + 1, name, "rel"))

    def push_imm32(self, v):
        self.buf += b"\x68" + struct.pack("<I", v)

    def bytes(self, *bs):
        self.buf += bytes(bs)

    def finalize(self):
        for pos, tgt, kind in self.fixups:
            if kind == "abs":
                disp = tgt - (self.base + pos + 4)
            else:
                disp = self.base + self.labels[tgt] - (self.base + pos + 4)
            struct.pack_into("<i", self.buf, pos, disp)
        return bytes(self.buf)


def build_code(sec_base, label_va, accept_va=0x489038):
    """第 7 项 handler：(obj, event) —— 2=画标签, 4=响一声, 其余走通用处理。"""
    code_va = sec_base + CODE_OFF
    a = Asm(code_va)
    a.bytes(0x55)                    # push ebp
    a.bytes(0x8B, 0xEC)              # mov ebp,esp
    a.bytes(0x83, 0xEC, 0x08)        # sub esp,8
    a.bytes(0x8B, 0x45, 0x0C)        # mov eax,[ebp+0xc]
    a.bytes(0x83, 0xF8, 0x02)        # cmp eax,2
    a._rel32_jmp("draw", 0x4)        # je draw
    a.bytes(0x83, 0xF8, 0x04)        # cmp eax,4
    a._rel32_jmp("click", 0x4)       # je click
    a.bytes(0x8B, 0x45, 0x0C, 0x50)  # mov eax,[ebp+0xc]; push eax
    a.bytes(0x8B, 0x45, 0x08, 0x50)  # mov eax,[ebp+8];   push eax
    a._rel32_call(0x41D160)          # 通用项处理
    a.bytes(0x83, 0xC4, 0x08)        # add esp,8
    a._rel32_jmp("end")
    a.label("draw")
    a.push_imm32(0x8082)
    a.push_imm32(0xF904)
    a.push_imm32(0x8410)
    a.push_imm32(0xFFFF)
    a.push_imm32(label_va)
    a.bytes(0x8B, 0x45, 0x08, 0x50)  # mov eax,[ebp+8]; push eax
    a._rel32_call(0x41DEF3)          # 画菜单项
    a.bytes(0x83, 0xC4, 0x18)        # add esp,0x18
    a._rel32_jmp("end")
    a.label("click")
    a.push_imm32(0xFF)
    a.push_imm32(accept_va)          # 复用现成 "ACCEPT"
    a._rel32_call(0x4697B0)          # 音效
    a.bytes(0x83, 0xC4, 0x08)
    a.label("end")
    a.bytes(0x8B, 0xE5, 0x5D, 0xC3)  # mov esp,ebp; pop ebp; ret
    return a.finalize(), code_va


def build_section(pe, sec_va):
    sec = bytearray(SEC_SIZE)
    handler_va = sec_va + CODE_OFF
    label_va = sec_va + LABEL_OFF

    # 7 项记录：前 6 项复制原记录（只改 y），第 7 项是我们的
    for i in range(N_OLD):
        src = pe.va2off(ITEM0 + i * ITEM_SIZE)
        rec = bytes(pe.raw[src:src + ITEM_SIZE])
        rec = bytearray(rec)
        struct.pack_into("<I", rec, 0x1C, ITEM_Y0 + ITEM_DY * i)
        sec[ITEM_TABLE_OFF + i * ITEM_SIZE: ITEM_TABLE_OFF + (i + 1) * ITEM_SIZE] = rec
    rec = bytearray(ITEM_SIZE)
    struct.pack_into("<IIII", rec, 0x18, ITEM_X, ITEM_Y0 + ITEM_DY * N_OLD, ITEM_W, ITEM_H)
    struct.pack_into("<II", rec, 0x30, handler_va, MENU_REC)
    o = ITEM_TABLE_OFF + N_OLD * ITEM_SIZE
    sec[o:o + ITEM_SIZE] = rec

    code, code_va = build_code(sec_va, label_va)
    sec[CODE_OFF:CODE_OFF + len(code)] = code

    label = "在野武將".encode("big5") + b"\0"
    sec[LABEL_OFF:LABEL_OFF + len(label)] = label
    return bytes(sec), handler_va, label_va, code_va


def apply_patch(dry=False):
    original = EXE.read_bytes()
    pe = Pe(original)
    if pe.nsec != 5:
        print(f"段数异常：{pe.nsec}（期望 5），可能已打过补丁或版本不符")
        return 1

    last = pe.secs[-1]
    sec_va = align(last["va"] + last["vsize"], pe.sec_align)
    if sec_va < 0x4D8000:            # .rsrc 结束于 0x4D72EC
        sec_va = 0x4D8000
    sec_raw = align(len(original), pe.file_align)
    section, handler_va, label_va, code_va = build_section(pe, sec_va)

    raw = bytearray(original)
    # 段头
    hdr_off = pe.sec_table + pe.nsec * 40
    if hdr_off + 40 > pe.sizeofheaders:
        print("PE 头空间不足，无法追加段头")
        return 1
    struct.pack_into("<8sIIIIIIHHI", raw, hdr_off, SEC_NAME, SEC_SIZE, sec_va - pe.image_base,
                     SEC_SIZE, sec_raw, 0, 0, 0, 0, 0xE0000020)
    struct.pack_into("<H", raw, pe.pe_off + 6, pe.nsec + 1)
    struct.pack_into("<I", raw, pe.sizeofimage_off, align(sec_va + SEC_SIZE - pe.image_base, pe.sec_align))

    if len(raw) < sec_raw + SEC_SIZE:
        raw += b"\x00" * (sec_raw + SEC_SIZE - len(raw))

    patched = Pe(bytes(raw))
    # .data 两处 dword
    orig_vals = {"items_count": patched.r32(ITEMS_COUNT), "items_ptr": patched.r32(ITEMS_PTR)}
    patched.w32(ITEMS_COUNT, N_OLD + 1)
    patched.w32(ITEMS_PTR, sec_va + ITEM_TABLE_OFF + 0x18)

    out = bytes(patched.raw[:sec_raw]) + section + bytes(patched.raw[sec_raw + SEC_SIZE:])
    out = bytearray(out)
    # 段表与头在 raw 里已改过；section 内容写进去
    out[sec_raw:sec_raw + SEC_SIZE] = section

    # 记录回滚信息
    state = {
        "time": datetime.now().strftime("%Y%m%d_%H%M%S"),
        "exe": str(EXE),
        "sha_before": hashlib.sha256(original).hexdigest(),
        "size_before": len(original),
        "sec_va": sec_va,
        "sec_raw": sec_raw,
        "hdr_off": hdr_off,
        "items_count_off": patched.va2off(ITEMS_COUNT),
        "items_count_val": orig_vals["items_count"],
        "items_ptr_off": patched.va2off(ITEMS_PTR),
        "items_ptr_val": orig_vals["items_ptr"],
        "sizeofimage_off": pe.sizeofimage_off,
        "sizeofimage_val": struct.unpack_from("<I", original, pe.sizeofimage_off)[0],
        "nsec_off": pe.pe_off + 6,
        "nsec_val": 5,
        "handler_va": handler_va,
        "label_va": label_va,
    }
    print(f"新段 VA={sec_va:#x} RawPtr={sec_raw:#x} handler={handler_va:#x} label={label_va:#x}")
    print(f"项数 {orig_vals['items_count']}→7，项数组 {orig_vals['items_ptr']:#x}→{sec_va + ITEM_TABLE_OFF + 0x18:#x}")
    if dry:
        print("dry-run，未写文件")
        return 0

    backup = BACKUP_ROOT / f"菜单改造前_{state['time']}"
    backup.mkdir(parents=True, exist_ok=True)
    shutil.copy2(EXE, backup / "Sango2.exe")
    print(f"备份 → {backup / 'Sango2.exe'}")

    EXE.write_bytes(bytes(out))
    STATE.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"已写入 {EXE}  {len(out):,} B")
    print(f"SHA256 {state['sha_before'][:16]} → {sha(EXE)[:16]}")
    return 0


def revert():
    if not STATE.exists():
        print("没有 patch_state.json，无法回滚")
        return 1
    st = json.loads(STATE.read_text(encoding="utf-8"))
    raw = bytearray(EXE.read_bytes())
    struct.pack_into("<I", raw, st["items_count_off"], st["items_count_val"])
    struct.pack_into("<I", raw, st["items_ptr_off"], st["items_ptr_val"])
    struct.pack_into("<I", raw, st["sizeofimage_off"], st["sizeofimage_val"])
    struct.pack_into("<H", raw, st["nsec_off"], st["nsec_val"])
    raw = raw[: st["size_before"]]
    EXE.write_bytes(bytes(raw))
    print(f"已回滚 → {len(raw):,} B  SHA256 {sha(EXE)[:16]}")
    if sha(EXE) == st["sha_before"]:
        print("与打补丁前 SHA256 完全一致 ✓")
    return 0


def check():
    pe = Pe(EXE.read_bytes())
    print(f"段数 {pe.nsec}")
    for s in pe.secs:
        print(f"  {s['name']:8s} VA={s['va']:#010x} VSize={s['vsize']:#x} Raw={s['rptr']:#x} RawSize={s['rsize']:#x}")
    if pe.va2off(ITEMS_COUNT):
        print(f"项数 = {pe.r32(ITEMS_COUNT)}  项数组 = {pe.r32(ITEMS_PTR):#x}")
    print(f"SizeOfImage = {struct.unpack_from('<I', pe.raw, pe.sizeofimage_off)[0]:#x}")
    return 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--revert", action="store_true")
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    if args.apply:
        sys.exit(apply_patch())
    if args.dry_run:
        sys.exit(apply_patch(dry=True))
    if args.revert:
        sys.exit(revert())
    sys.exit(check())
