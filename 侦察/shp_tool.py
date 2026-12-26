# -*- coding: utf-8 -*-
"""SHP 头像工具：SHP <-> PNG。

结构（实测，见 SHP格式.md）：
  'TLHS' 魔数(4) | ... | 透明色键 u16 @0x10 | 宽 u16 @0x14 | 高 u16 @0x18
  行指针表 自 36 起，每行一个 u32，指向行数据
  行数据：u16 0 + u16 宽 + 宽个 u16 像素 + u16 0xFFFF

本模块只处理 SHAPE\\FACE 这一种定长裸位图。
"""
import argparse
import struct
import sys
from PIL import Image

HEADER = 516
STRIDE = 206

# 通道序未知（RGB565 or BGR565），由 decode 参数决定，默认为实测结论
CH_ORDER = sys.argv[0] and "rgb"  # 占位，真正默认值在函数签名里


def _rgb565_to_888(v, order="rgb"):
    r5 = (v >> 11) & 0x1F
    g6 = (v >> 5) & 0x3F
    b5 = v & 0x1F
    r = (r5 << 3) | (r5 >> 2)
    g = (g6 << 2) | (g6 >> 4)
    b = (b5 << 3) | (b5 >> 2)
    if order == "rgb":
        return r, g, b
    return b, g, r


def _888_to_565(r, g, b, order="rgb"):
    if order == "bgr":
        r, b = b, r
    return ((r >> 3) << 11) | ((g >> 2) << 5) | (b >> 3)


def read_header(data):
    if len(data) < HEADER or data[:4] != b"TLHS":
        raise ValueError("不是 FACE SHP（魔数不符）")
    key = struct.unpack_from("<H", data, 0x10)[0]
    w = struct.unpack_from("<H", data, 0x14)[0]
    h = struct.unpack_from("<H", data, 0x18)[0]
    ptrs = list(struct.unpack_from("<%dI" % h, data, 36))
    return {"key": key, "w": w, "h": h, "ptrs": ptrs, "size": len(data)}


def decode(path, order="rgb"):
    data = open(path, "rb").read()
    hd = read_header(data)
    w, h, key, ptrs = hd["w"], hd["h"], hd["key"], hd["ptrs"]
    img = Image.new("RGBA", (w, h), (0, 0, 0, 255))
    px = img.load()
    trans = 0
    for y in range(h):
        off = ptrs[y]
        lead, rw = struct.unpack_from("<HH", data, off)
        if lead != 0 or rw != w:
            raise ValueError("第 %d 行头异常: %d/%d" % (y, lead, rw))
        tail = struct.unpack_from("<H", data, off + 4 + w * 2)[0]
        if tail != 0xFFFF:
            raise ValueError("第 %d 行尾异常: 0x%04X" % (y, tail))
        for x in range(w):
            v = struct.unpack_from("<H", data, off + 4 + x * 2)[0]
            if v == key:
                # 实测：原版头像里 0xFFFF 出现在眼睛高光/衣领等纯白处，
                # 游戏照常画成白色，不抠底。故按白色还原，而不是透明。
                trans += 1
                px[x, y] = (255, 255, 255, 255)
            else:
                r, g, b = _rgb565_to_888(v, order)
                px[x, y] = (r, g, b, 255)
    hd["key_px"] = trans
    return img, hd


def encode(png_path, out_path, order="rgb", key=0xFFFF, bg=(0, 0, 0), avoid_key=False):
    img = Image.open(png_path).convert("RGBA")
    if img.size != (100, 120):
        img = img.resize((100, 120), Image.LANCZOS)
    w, h = img.size
    px = img.load()
    rows = []
    for y in range(h):
        vals = []
        for x in range(w):
            r, g, b, a = px[x, y]
            if a < 128:
                vals.append(key)
            else:
                if bg != (0, 0, 0):
                    # alpha 混合到底色
                    k = a / 255.0
                    r = int(r * k + bg[0] * (1 - k))
                    g = int(g * k + bg[1] * (1 - k))
                    b = int(b * k + bg[2] * (1 - k))
                v = _888_to_565(r, g, b, order)
                if avoid_key and v == key:
                    v -= 1
                vals.append(v)
        rows.append(vals)

    header = bytearray(HEADER)
    header[0:4] = b"TLHS"
    struct.pack_into("<H", header, 0x08, 2)  # 实测固定为 2（每像素字节数）
    struct.pack_into("<H", header, 0x10, key)
    struct.pack_into("<H", header, 0x14, w)
    struct.pack_into("<H", header, 0x18, h)
    body = bytearray()
    base = HEADER
    for y in range(h):
        struct.pack_into("<I", header, 36 + y * 4, base + y * STRIDE)
        body += struct.pack("<HH", 0, w)
        body += struct.pack("<%dH" % w, *rows[y])
        body += struct.pack("<H", 0xFFFF)
    assert len(body) == h * STRIDE
    blob = bytes(header) + bytes(body)
    open(out_path, "wb").write(blob)
    return len(blob)


def batch(src_dir, out_dir, start=401, order="rgb", deploy=None, bg=(0, 0, 0)):
    """把目录下所有 PNG（按文件名排序）转成 FACE{start}.SHP 起连号的头像文件。"""
    import os
    import shutil
    names = sorted(n for n in os.listdir(src_dir) if n.lower().endswith(".png"))
    if not names:
        raise SystemExit("目录里没有 PNG：%s" % src_dir)
    os.makedirs(out_dir, exist_ok=True)
    out = []
    for i, n in enumerate(names):
        no = start + i
        dst = os.path.join(out_dir, "FACE%03d.SHP" % no)
        encode(os.path.join(src_dir, n), dst, order=order, bg=bg)
        # 自检
        data = open(dst, "rb").read()
        hd = read_header(data)
        ok = (len(data) == HEADER + hd["h"] * STRIDE and hd["w"] == 100
              and hd["h"] == 120 and hd["ptrs"][0] == HEADER
              and hd["ptrs"][-1] == HEADER + (hd["h"] - 1) * STRIDE)
        out.append((no, n, len(data), ok))
        if deploy:
            os.makedirs(deploy, exist_ok=True)
            shutil.copy2(dst, os.path.join(deploy, os.path.basename(dst)))
    for no, n, size, ok in out:
        print("FACE%03d.SHP <- %-28s %6d B  自检 %s" % (no, n, size, "OK" if ok else "失败"))
    print("共 %d 张，占号 %d~%d%s" % (len(out), start, start + len(out) - 1,
          "，已部署到 %s" % deploy if deploy else ""))
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["decode", "encode", "info", "roundtrip", "batch"])
    ap.add_argument("src")
    ap.add_argument("dst", nargs="?")
    ap.add_argument("--order", default="rgb", choices=["rgb", "bgr"])
    ap.add_argument("--start", type=int, default=401)
    ap.add_argument("--deploy", default=None)
    a = ap.parse_args()
    if a.cmd == "batch":
        batch(a.src, a.dst or a.src, start=a.start, order=a.order, deploy=a.deploy)
    elif a.cmd == "info":
        print(read_header(open(a.src, "rb").read()))
    elif a.cmd == "decode":
        img, hd = decode(a.src, a.order)
        img.save(a.dst)
        print("%s -> %s  透明像素 %d  %s" % (a.src, a.dst, hd["transparent_px"],
              "%dx%d" % (hd["w"], hd["h"])))
    elif a.cmd == "encode":
        n = encode(a.src, a.dst, a.order)
        print("%s -> %s  %d B" % (a.src, a.dst, n))
    elif a.cmd == "roundtrip":
        img, _ = decode(a.src, a.order)
        tmp = a.dst or "roundtrip_tmp.png"
        img.save(tmp)
        out = tmp.replace(".png", "_re.SHP")
        encode(tmp, out, a.order)
        a_bytes = open(a.src, "rb").read()
        b_bytes = open(out, "rb").read()
        same = a_bytes == b_bytes
        diff = sum(1 for i in range(min(len(a_bytes), len(b_bytes))) if a_bytes[i] != b_bytes[i])
        print("原始 %d B / 重建 %d B / 完全一致=%s / 差异字节 %d" % (len(a_bytes), len(b_bytes), same, diff))
