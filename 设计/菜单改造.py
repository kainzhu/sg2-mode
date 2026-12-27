# -*- coding: utf-8 -*-
"""C3 城市菜单加第 7 项「在野武將」（只改 Sango2.exe）。

两阶段：
  --stage 1   只加菜单项，点了响一声（验证 PE 追加段 + 换项数组不崩）
  --stage 2   接上窗口：点开后列出「本时代全地图所有在野武将」（滚轮翻页，点一下关窗）

改法：
  1. 文件末尾追加 PE 段 .mod（0x1000 B）：7 项菜单记录副本、第 7 项 handler、
     全在野枚举器、太守窗口 init 的克隆、新窗口记录与其 3 个控件记录、Big5 标签。
  2. .data 改两个 dword：0x487570（项数 6→7）、0x487574（项数组 → 新段数组）。
  3. PE 头：NumberOfSections 5→6。

用法：
    python 设计\菜单改造.py --apply --stage 2     # 打补丁（自动备份；要求 exe 是原版）
    python 设计\菜单改造.py --revert              # 还原（从备份整份拷回并校验 SHA256）
    python 设计\菜单改造.py --check               # 只读检查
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

# ---- 城市指令菜单（.data）
ITEMS_COUNT = 0x487570        # +0x30 项数
ITEMS_PTR = 0x487574          # +0x34 项数组指针（= 首项记录 +0x18）
ITEM0 = 0x4873F0              # 首项记录
ITEM_SIZE = 0x38
N_OLD = 6
MENU_ANCHOR = 0x487558        # 菜单窗口记录 +0x18，项记录 +0x34 指向它

# 7 项几何：全部塞进 0x70×0xcf 面板（行距 0x16，末项底 0xC8 < 0xCF）
ITEM_X, ITEM_Y0, ITEM_DY, ITEM_W, ITEM_H = 0x10, 0x30, 0x16, 0x50, 0x14

# ---- 太守窗口（可复用的武将列表窗）
TAISHOU_WIN = 0x487838
TAISHOU_ITEMS = (0x487790, 0x4877C8, 0x487800)   # 列表体 / 标题条 / 滚动条，各 0x38 B
TAISHOU_INIT = 0x4151CE
TAISHOU_INIT_LEN = 0x2A0
PATCH_BUILDER = 0x41524B - TAISHOU_INIT   # call 0x405F38（取城内武将）→ 换成取全在野
PATCH_CLICK = 0x415310 - TAISHOU_INIT     # 任命太守分支 → 换成只响一声 + 关窗
TAISHOU_INIT_END = 0x415467

# ---- 引擎函数
F_NEW_LIST = 0x406B62         # 建表（对象 0x2018 B，指针数组 +0x0000，计数 +0x2010）
F_SETCOUNT = 0x406C4B         # (list, count)
F_GENLIST = 0x406ADD          # 全局武将链表头
F_SND = 0x4697B0              # (0xff, 字符串)
F_OPENWIN = 0x41C889          # (窗口记录)
F_LOOP = 0x40E578             # 阻塞事件循环
F_CLOSEWIN = 0x41CAB5         # (obj, 0x400)
F_LEAVELOOP = 0x40E546
F_DRAWITEM = 0x41DEF3         # (obj, str, 0xffff, 0x8410, 0xf904, 0x8082)
F_DEFITEM = 0x41D160          # 菜单项默认处理
S_ACCEPT = 0x489038           # "ACCEPT"

# ---- 新段内布局
SEC_NAME = b".mod"
SEC_SIZE = 0x1000
ITEMS_OFF = 0x100
HANDLER_OFF = 0x300
LABEL_OFF = 0x400
BUILDER_OFF = 0x500
CLOSER_OFF = 0x600
CLONE_OFF = 0x700
WINREC_OFF = 0xA00
WINITEMS_OFF = 0xA80


def align(v, a):
    return (v + a - 1) // a * a


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


# ---------------------------------------------------------------- PE 读写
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

    def blob(self, va, n):
        o = self.va2off(va)
        return bytes(self.raw[o:o + n])


# ---------------------------------------------------------------- 汇编小工具
class Asm:
    """够用就行的 32 位编码器；跳转一律用 rel32，标签在 build() 里回填。"""

    def __init__(self, base):
        self.base = base
        self.buf = bytearray()
        self.labels = {}
        self.fixups = []

    def label(self, name):
        self.labels[name] = len(self.buf)

    def b(self, *bs):
        self.buf += bytes(bs)

    def call(self, va):
        pos = len(self.buf)
        self.buf += b"\xE8\x00\x00\x00\x00"
        self.fixups.append((pos + 1, va, "abs"))

    def jmp(self, name):
        pos = len(self.buf)
        self.buf += b"\xE9\x00\x00\x00\x00"
        self.fixups.append((pos + 1, name, "rel"))

    def jmp_abs(self, va):
        pos = len(self.buf)
        self.buf += b"\xE9\x00\x00\x00\x00"
        self.fixups.append((pos + 1, va, "abs"))

    def jcc(self, cc, name):
        pos = len(self.buf)
        self.buf += b"\x0F" + bytes([0x80 + cc]) + b"\x00\x00\x00\x00"
        self.fixups.append((pos + 2, name, "rel"))

    def push(self, v):
        self.buf += b"\x68" + struct.pack("<I", v)

    def push_local(self, d):
        self.buf += bytes([0xFF, 0x75, d & 0xFF])

    def mov_eax(self, d):
        self.buf += bytes([0x8B, 0x45, d & 0xFF])

    def mov_ecx(self, d):
        self.buf += bytes([0x8B, 0x4D, d & 0xFF])

    def mov_edx(self, d):
        self.buf += bytes([0x8B, 0x55, d & 0xFF])

    def mov_to(self, d):
        self.buf += bytes([0x89, 0x45, d & 0xFF])

    def mov_imm(self, d, v):
        self.buf += bytes([0xC7, 0x45, d & 0xFF]) + struct.pack("<I", v)

    def build(self):
        for pos, tgt, kind in self.fixups:
            if kind == "abs":
                disp = tgt - (self.base + pos + 4)
            else:
                disp = self.base + self.labels[tgt] - (self.base + pos + 4)
            struct.pack_into("<i", self.buf, pos, disp)
        return bytes(self.buf)


def gen_handler(sec_va, label_va, stage, winrec_va):
    """第 7 项 handler(inst, event)：2=画标签，4=点击，其余交通用处理。"""
    a = Asm(sec_va + HANDLER_OFF)
    a.b(0x55, 0x8B, 0xEC, 0x83, 0xEC, 0x08)
    a.mov_eax(0x0C)
    a.b(0x83, 0xF8, 0x02)
    a.jcc(0x4, "draw")
    a.b(0x83, 0xF8, 0x04)
    a.jcc(0x4, "click")
    a.mov_eax(0x0C)
    a.b(0x50)
    a.mov_eax(0x08)
    a.b(0x50)
    a.call(F_DEFITEM)
    a.b(0x83, 0xC4, 0x08)
    a.jmp("end")
    a.label("draw")
    a.push(0x8082)
    a.push(0xF904)
    a.push(0x8410)
    a.push(0xFFFF)
    a.push(label_va)
    a.mov_eax(0x08)
    a.b(0x50)
    a.call(F_DRAWITEM)
    a.b(0x83, 0xC4, 0x18)
    a.jmp("end")
    a.label("click")
    a.push(0xFF)
    a.push(S_ACCEPT)
    a.call(F_SND)
    a.b(0x83, 0xC4, 0x08)
    if stage >= 2:
        a.push(winrec_va)
        a.call(F_OPENWIN)
        a.b(0x83, 0xC4, 0x04)
        a.call(F_LOOP)
    a.label("end")
    a.b(0x8B, 0xE5, 0x5D, 0xC3)
    return a.build()


def gen_builder(sec_va):
    """返回一个装满「全局链表里 status==8（在野）」的数组对象，并写好计数。"""
    a = Asm(sec_va + BUILDER_OFF)
    a.b(0x55, 0x8B, 0xEC, 0x83, 0xEC, 0x0C)
    a.call(F_NEW_LIST)                 # eax = list
    a.mov_to(0xFC)                     # [ebp-4] = list
    a.mov_imm(0xF8, 0)                 # [ebp-8] = n
    a.call(F_GENLIST)                  # eax = g
    a.mov_to(0xF4)                     # [ebp-0xC] = g
    a.label("loop")
    a.mov_eax(0xF4)
    a.b(0x85, 0xC0)                    # test eax,eax
    a.jcc(0x4, "done")
    a.mov_eax(0xF4)
    a.b(0x83, 0xB8, 0x91, 0x00, 0x00, 0x00, 0x08)   # cmp dword [eax+0x91], 8
    a.jcc(0x5, "next")
    a.mov_ecx(0xFC)                    # ecx = list
    a.mov_edx(0xF8)                    # edx = n
    a.mov_eax(0xF4)                    # eax = g
    a.b(0x89, 0x04, 0x91)              # mov [ecx+edx*4], eax
    a.b(0xFF, 0x45, 0xF8)              # inc dword [ebp-8]
    a.label("next")
    a.mov_eax(0xF4)
    a.b(0x8B, 0x80, 0xF3, 0x00, 0x00, 0x00)         # mov eax,[eax+0xf3]
    a.mov_to(0xF4)
    a.jmp("loop")
    a.label("done")
    a.push_local(0xF8)                 # count
    a.push_local(0xFC)                 # list
    a.call(F_SETCOUNT)
    a.b(0x83, 0xC4, 0x08)
    a.mov_eax(0xFC)
    a.b(0x8B, 0xE5, 0x5D, 0xC3)
    return a.build()


def gen_closer(sec_va):
    """克隆窗口的 event 4：响一声 + 关窗（不任命太守）。不建栈帧，直接用调用者的 [ebp+8]。"""
    a = Asm(sec_va + CLOSER_OFF)
    a.push(0xFF)
    a.push(S_ACCEPT)
    a.call(F_SND)
    a.b(0x83, 0xC4, 0x08)
    a.push(0x400)
    a.push_local(0x08)                 # obj
    a.call(F_CLOSEWIN)
    a.b(0x83, 0xC4, 0x08)
    a.call(F_LEAVELOOP)
    a.jmp_abs(TAISHOU_INIT_END)
    return a.build()


def build_section(pe, sec_va, stage):
    sec = bytearray(SEC_SIZE)
    label_va = sec_va + LABEL_OFF
    winrec_va = sec_va + WINREC_OFF
    winitems_va = sec_va + WINITEMS_OFF
    handler_va = sec_va + HANDLER_OFF

    # 1) 7 条菜单项记录（前 6 条照抄，只改 y）
    for i in range(N_OLD):
        rec = bytearray(pe.blob(ITEM0 + i * ITEM_SIZE, ITEM_SIZE))
        struct.pack_into("<I", rec, 0x1C, ITEM_Y0 + ITEM_DY * i)
        o = ITEMS_OFF + i * ITEM_SIZE
        sec[o:o + ITEM_SIZE] = rec
    rec = bytearray(ITEM_SIZE)
    struct.pack_into("<IIII", rec, 0x18, ITEM_X, ITEM_Y0 + ITEM_DY * N_OLD, ITEM_W, ITEM_H)
    struct.pack_into("<II", rec, 0x30, handler_va, MENU_ANCHOR)
    o = ITEMS_OFF + N_OLD * ITEM_SIZE
    sec[o:o + ITEM_SIZE] = rec

    # 2) 第 7 项 handler
    code = gen_handler(sec_va, label_va, stage, winrec_va)
    sec[HANDLER_OFF:HANDLER_OFF + len(code)] = code
    # 3) 标签
    lab = "在野武將".encode("big5") + b"\0"
    sec[LABEL_OFF:LABEL_OFF + len(lab)] = lab

    if stage >= 2:
        # 4) 全在野枚举器
        code = gen_builder(sec_va)
        sec[BUILDER_OFF:BUILDER_OFF + len(code)] = code
        # 5) 关窗用的小段代码
        code = gen_closer(sec_va)
        sec[CLOSER_OFF:CLOSER_OFF + len(code)] = code
        # 6) 克隆太守窗口 init，并改两处 5 字节调用/跳转
        clone = bytearray(pe.blob(TAISHOU_INIT, TAISHOU_INIT_LEN))
        builder_va = sec_va + BUILDER_OFF
        closer_va = sec_va + CLOSER_OFF
        clone_va = sec_va + CLONE_OFF
        # 6a) call 0x405F38 → call builder
        rel = builder_va - (clone_va + PATCH_BUILDER + 5)
        assert clone[PATCH_BUILDER] == 0xE8, hex(clone[PATCH_BUILDER])
        struct.pack_into("<i", clone, PATCH_BUILDER + 1, rel)
        # 6b) push 0xff（任命太守分支开头，正好 5 字节）→ jmp closer
        rel = closer_va - (clone_va + PATCH_CLICK + 5)
        assert clone[PATCH_CLICK] == 0x68 and clone[PATCH_CLICK + 1] == 0xFF
        clone[PATCH_CLICK] = 0xE9
        struct.pack_into("<i", clone, PATCH_CLICK + 1, rel)
        sec[CLONE_OFF:CLONE_OFF + TAISHOU_INIT_LEN] = clone
        # 7) 新窗口记录：init 指克隆、项数组指新控件
        winrec = bytearray(pe.blob(TAISHOU_WIN, 0x60))
        struct.pack_into("<I", winrec, 0x10, clone_va)
        struct.pack_into("<I", winrec, 0x1C, winitems_va)
        sec[WINREC_OFF:WINREC_OFF + 0x60] = winrec
        # 8) 3 个控件记录：父指针改指新窗口
        for i, va in enumerate(TAISHOU_ITEMS):
            it = bytearray(pe.blob(va, 0x38))
            struct.pack_into("<I", it, 0x1C, winrec_va)
            o = WINITEMS_OFF + i * 0x38
            sec[o:o + 0x38] = it
    return bytes(sec), handler_va, label_va


def apply_patch(stage, dry=False):
    original = EXE.read_bytes()
    pe = Pe(original)
    if pe.nsec != 5:
        print(f"段数 {pe.nsec}（期望 5）：exe 已是补丁态或版本不符，先 --revert")
        return 1

    last = pe.secs[-1]
    sec_va = align(last["va"] + last["vsize"], pe.sec_align)
    if sec_va < 0x4D8000:
        sec_va = 0x4D8000
    sec_raw = align(len(original), pe.file_align)
    section, handler_va, label_va = build_section(pe, sec_va, stage)

    raw = bytearray(original)
    hdr_off = pe.sec_table + pe.nsec * 40
    if hdr_off + 40 > pe.sizeofheaders:
        print("PE 头空间不足，无法追加段头")
        return 1
    struct.pack_into("<8sIIIIIIHHI", raw, hdr_off, SEC_NAME, SEC_SIZE, sec_va - pe.image_base,
                     SEC_SIZE, sec_raw, 0, 0, 0, 0, 0xE0000020)
    struct.pack_into("<H", raw, pe.pe_off + 6, pe.nsec + 1)
    new_image = align(sec_va + SEC_SIZE - pe.image_base, pe.sec_align)
    struct.pack_into("<I", raw, pe.sizeofimage_off, new_image)
    if len(raw) < sec_raw + SEC_SIZE:
        raw += b"\x00" * (sec_raw + SEC_SIZE - len(raw))

    patched = Pe(bytes(raw))
    orig_count = patched.r32(ITEMS_COUNT)
    orig_ptr = patched.r32(ITEMS_PTR)
    patched.w32(ITEMS_COUNT, N_OLD + 1)
    patched.w32(ITEMS_PTR, sec_va + ITEMS_OFF + 0x18)

    out = bytearray(patched.raw[:sec_raw]) + section
    if len(patched.raw) > sec_raw + SEC_SIZE:
        out += patched.raw[sec_raw + SEC_SIZE:]

    state = {
        "time": datetime.now().strftime("%Y%m%d_%H%M%S"),
        "stage": stage,
        "exe": str(EXE),
        "sha_before": hashlib.sha256(original).hexdigest(),
        "size_before": len(original),
        "sec_va": sec_va, "sec_raw": sec_raw,
        "handler_va": handler_va, "label_va": label_va,
        "winrec_va": sec_va + WINREC_OFF if stage >= 2 else 0,
    }
    print(f"stage {stage}  新段 VA={sec_va:#x} RawPtr={sec_raw:#x} SizeOfImage={new_image:#x}")
    print(f"handler={handler_va:#x} label={label_va:#x}" +
          (f" window={state['winrec_va']:#x}" if stage >= 2 else ""))
    print(f"项数 {orig_count}→7  项数组 {orig_ptr:#x}→{sec_va + ITEMS_OFF + 0x18:#x}")
    if dry:
        print("dry-run，未写文件")
        return 0

    backup = BACKUP_ROOT / f"菜单改造前_{state['time']}"
    backup.mkdir(parents=True, exist_ok=True)
    shutil.copy2(EXE, backup / "Sango2.exe")
    state["backup"] = str(backup / "Sango2.exe")
    print(f"备份 → {state['backup']}")

    EXE.write_bytes(bytes(out))
    STATE.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"已写入 {EXE}  {len(out):,} B")
    print(f"SHA256 {state['sha_before'][:16]} → {sha(EXE)[:16]}")
    return 0


def revert():
    if not STATE.exists():
        print("没有 patch_state.json，无法还原")
        return 1
    st = json.loads(STATE.read_text(encoding="utf-8"))
    src = Path(st["backup"])
    if not src.exists():
        print(f"备份不存在：{src}")
        return 1
    shutil.copy2(src, EXE)
    got = sha(EXE)
    print(f"已还原 {EXE}  {EXE.stat().st_size:,} B  SHA256 {got[:16]}")
    if got == st["sha_before"]:
        print("与打补丁前完全一致 ✓")
    else:
        print(f"⚠ 与记录不一致，应为 {st['sha_before']}")
        return 2
    return 0


def check():
    pe = Pe(EXE.read_bytes())
    print(f"段数 {pe.nsec}  文件 {len(pe.raw):,} B  SizeOfImage={struct.unpack_from('<I', pe.raw, pe.sizeofimage_off)[0]:#x}")
    for s in pe.secs:
        print(f"  {s['name']:8s} VA={s['va']:#010x} VSize={s['vsize']:#x} "
              f"Raw={s['rptr']:#x}/{s['rsize']:#x}")
    if pe.va2off(ITEMS_COUNT) is not None:
        print(f"项数 = {pe.r32(ITEMS_COUNT)}  项数组 = {pe.r32(ITEMS_PTR):#x}")
    if STATE.exists():
        st = json.loads(STATE.read_text(encoding="utf-8"))
        print(f"state: stage {st['stage']}  {st['time']}")
    return 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--stage", type=int, default=2, choices=(1, 2))
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--revert", action="store_true")
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    if args.apply or args.dry_run:
        sys.exit(apply_patch(args.stage, dry=args.dry_run))
    if args.revert:
        sys.exit(revert())
    sys.exit(check())
