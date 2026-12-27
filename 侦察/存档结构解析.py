# -*- coding: utf-8 -*-
"""SG2 存档结构解析（侦察用，只读）

用法：
    python 侦察\存档结构解析.py <SANGOxx.SAV> [--pool]

输出：
    1) 名册：武将表槽位、姓名、是否含 401-460 新人
    2) 城表：城序号、城名、君主槽、太守槽
    3) --pool：各城 +64 起的武将 id 串（末端哨兵 0x0CC9021C）

结构结论（依据见 侦察\存档结构.md）：
    城表  起点 54872，步长 178，共 60 条；+16/+20 君主槽，+32 太守槽，+64 起 u32 池
    武将表 起点 94710，步长 287，共 512 槽；姓名 @+222（Big5，8 字节）
"""
import struct
import sys

CITY_BASE = 54872
CITY_STRIDE = 178
POOL_OFF = 64          # 城内池起点（相对城记录起点），池数组自 +68 开始
POOL_SENT = 0x0CC9021C
GEN_BASE = 94710
GEN_STRIDE = 287
GEN_SLOTS = 512
NAME_OFF = 222


def big5(raw):
    try:
        return raw.decode("cp950")
    except UnicodeDecodeError:
        return None


def load(path):
    with open(path, "rb") as f:
        data = f.read()
    slots = {}
    for i in range(GEN_SLOTS):
        off = GEN_BASE + i * GEN_STRIDE + NAME_OFF
        if off + 8 > len(data):
            break
        name = big5(data[off:off + 8].split(b"\x00")[0])
        if name:
            slots.setdefault(name, i)
    cities = []
    for k in range(60):
        off = CITY_BASE + k * CITY_STRIDE
        if off + CITY_STRIDE > len(data):
            break
        name = big5(data[off:off + 8].split(b"\x00")[0]) or "(%d)" % k
        ruler = struct.unpack_from("<I", data, off + 16)[0]
        governor = struct.unpack_from("<I", data, off + 32)[0]
        ids, p = [], off + POOL_OFF + 4
        while p + 4 <= off + CITY_STRIDE:
            v = struct.unpack_from("<I", data, p)[0]
            if v in (POOL_SENT, 0):
                break
            ids.append(v)
            p += 4
        cities.append(dict(idx=k, name=name, ruler=ruler, governor=governor, pool=ids))
    return data, slots, cities


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    path = sys.argv[1]
    data, slots, cities = load(path)
    by_slot = {v: k for k, v in slots.items()}
    print("存档 %s  %d 字节" % (path, len(data)))
    print("武将表：512 槽内解析到姓名 %d 个（%d..%d 为 401-460 新人）"
          % (len(slots), min(v for k, v in slots.items()), max(v for k, v in slots.items())))
    new = [s for s in range(5, 65) if s in by_slot]
    print("新人槽位 5-64：命中 %d/60%s" % (len(new), "" if len(new) == 60 else "  ⚠ 缺失"))
    print("\n城表 %d 座：" % len(cities))
    for c in cities:
        pool = [by_slot.get(i, "?%d" % i) for i in c["pool"]]
        star = sum(1 for i in c["pool"] if 5 <= i <= 64)
        print("  #%-2d %-4s 君主=%-4s 太守=%-4s 池=%d 人（新人 %d）%s"
              % (c["idx"], c["name"], by_slot.get(c["ruler"], c["ruler"]),
                 by_slot.get(c["governor"], c["governor"]), len(pool), star,
                 "" if not sys.argv[2:] else " | " + "、".join(pool)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
