# -*- coding: utf-8 -*-
r"""在野武将一览（离线版）：读存档 + 对应时代 TIMES 文件，导出全部未登用武将。

用法：
    python 侦察\在野武将一览.py <SANGOxx.SAV> <时代1-5> [-o 输出.md]

依据（2026-12-27 实测）：
  存档武将记录定长 287 B；姓名在记录内偏移 222（Big5，8 字节）；
  记录内偏移 167 为 u16 所属势力编号，0xFFFF = 无所属（在野 / 未登用）。
  `设计\生成\TIMES<n>.INI` 给出每人该时代 CITY（Big5），CITY=未 表示该时代未登场。
"""
import sys, os, collections

REC, NAME_OFF, OWNER_OFF = 287, 222, 167
ERA_NAME = {1: "黄巾之乱", 2: "讨伐董卓", 3: "群雄割据", 4: "赤壁之战", 5: "三国鼎立"}


def parse_times(path):
    text = open(path, "rb").read().decode("cp950", "replace")
    info, cur = {}, None
    for line in text.splitlines():
        line = line.strip()
        if line == "[GENERAL]":
            cur = {}
        elif cur is None or "=" not in line:
            continue
        else:
            k, v = [x.strip() for x in line.split("=", 1)]
            if k == "SEQUENCE":
                try:
                    cur["seq"] = int(v)
                except ValueError:
                    cur = None
            elif k == "NAME":
                cur["name"] = v
            elif k == "CITY":
                cur["city"] = v
                if cur.get("seq") is not None and cur.get("name"):
                    info[cur["seq"]] = cur
                cur = None
    return info


def read_save(path):
    data = open(path, "rb").read()
    people = {}
    for k in range((len(data) - NAME_OFF) // REC):
        base = k * REC
        name = data[base + NAME_OFF: base + NAME_OFF + 8].split(b"\x00")[0]
        if len(name) < 2:
            continue
        try:
            s = name.decode("cp950")
        except UnicodeDecodeError:
            continue
        if not s or not all("\u4e00" <= ch <= "\u9fff" for ch in s):
            continue
        people[s] = {"owner": data[base + OWNER_OFF] | (data[base + OWNER_OFF + 1] << 8)}
    return people


def main():
    if len(sys.argv) < 3:
        print(__doc__)
        return 2
    sav, era = sys.argv[1], int(sys.argv[2])
    out = "设计\\在野武将一览.md"
    if "-o" in sys.argv:
        out = sys.argv[sys.argv.index("-o") + 1]

    times = parse_times(r"设计\生成\TIMES%d.INI" % era)
    by_name = {v["name"]: v for v in times.values()}
    people = read_save(sav)
    wild = [n for n, p in people.items() if p["owner"] == 0xFFFF]

    rows = [(n, by_name[n]) for n in wild if n in by_name]
    on_stage = [(n, t) for n, t in rows if t.get("city") and t["city"] != "未"]
    pending = [(n, t) for n, t in rows if not t.get("city") or t["city"] == "未"]
    new_stage = [(n, t) for n, t in on_stage if t["seq"] >= 401]
    new_pend = [(n, t) for n, t in pending if t["seq"] >= 401]

    grp = collections.defaultdict(list)
    for n, t in on_stage:
        grp[t["city"]].append((t["seq"], n))

    L = ["# 在野武将一览（%s）" % ERA_NAME[era], "",
         "来源：`%s` + `设计\\生成\\TIMES%d.INI`；判定依据＝记录内偏移 167 的所属势力为 0xFFFF。" %
         (os.path.basename(sav), era), "",
         "| 项目 | 数量 |", "|---|---|",
         "| 存档识别到武将 | %d |" % len(people),
         "| 无所属（0xFFFF） | %d |" % len(wild),
         "| 本时代在册且在野 | **%d** |" % len(on_stage),
         "| 本时代未登场（TIMES 记 CITY=未） | %d |" % len(pending),
         "| 其中新增 401-460：在野 / 未登场 | **%d / %d** |" % (len(new_stage), len(new_pend)),
         "", "## 在野（按城，★=本次新增）", "",
         "| 城 | 人数 | 武将 |", "|---|---|---|"]
    for city, lst in sorted(grp.items(), key=lambda kv: (-len(kv[1]), kv[0])):
        lst.sort()
        L.append("| %s | %d | %s |" % (city, len(lst),
                 "、".join(("★%s(%d)" % (n, s)) if s >= 401 else ("%s(%d)" % (n, s)) for s, n in lst)))
    L += ["", "## 本时代未登场（不计入在野）", "",
          "、".join("%s(%d)" % (n, t["seq"]) for n, t in sorted(pending, key=lambda x: x[1]["seq"])) or "（无）", ""]
    open(out, "w", encoding="utf-8").write("\n".join(L))

    print("== %s / %s ==" % (os.path.basename(sav), ERA_NAME[era]))
    print("识别武将 %d 人 | 无所属 %d 人 | 本时代在野 %d 人 | 未登场 %d 人" %
          (len(people), len(wild), len(on_stage), len(pending)))
    print("新增 401-460：在野 %d 人 / 未登场 %d 人" % (len(new_stage), len(new_pend)))
    print("按城（在野）:")
    for city, lst in sorted(grp.items(), key=lambda kv: (-len(kv[1]), kv[0]))[:12]:
        print("  %-4s %d 人: %s" % (city, len(lst), "、".join(n for _, n in lst)))
    print("已写出：%s" % out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
