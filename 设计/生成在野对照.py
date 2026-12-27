# -*- coding: utf-8 -*-
"""从 TIMES1..5 生成按城分组的「在城 / 在野」对照表。

用法：python 设计\生成在野对照.py [输出路径]
依据：TIMESn.INI 各 [GENERAL] 块的 CITY 与 Status 字段（Status=登 为在城，野 为在野，未 为未登场）。
401-460 号新人以 ★ 标注。
"""
import re
import sys
from pathlib import Path

GAME = Path(r"D:\Games\SG2")
ERAS = [(1, "黃巾之亂"), (2, "群雄割據"), (3, "官渡之戰"), (4, "赤壁之戰"), (5, "三國鼎立")]


def parse(path):
    text = path.read_bytes().decode("cp950", "replace")
    out = []
    for blk in text.split("[GENERAL]")[1:]:
        def g(key):
            m = re.search(key + r"=(.*?)\r?\n", blk)
            return m.group(1).strip() if m else ""

        name = g("NAME")
        if not name:
            continue
        seq = int(g("SEQUENCE") or 0)
        out.append(dict(seq=seq, name=name, city=g("CITY"), status=g("Status")))
    return out


def main():
    out_path = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("设计/出场对照_五时代按城.md")
    lines = ["# 五时代按城对照（源：TIMES1..5 的 CITY / Status）", "",
             "`在城` = Status=登（该城所属武将），`在野` = Status=野（该城可登用），★ = 401-460 新人。",
             "空城不列。这是 TIMES 侧应然值，用来和游戏内「部队微兵」「登用」两屏逐城比对。", ""]
    for idx, label in ERAS:
        f = GAME / ("TIMES%d.INI" % idx)
        rows = parse(f)
        cities = {}
        for r in rows:
            if not r["city"] or r["status"] == "未":
                continue
            cities.setdefault(r["city"], {"登": [], "野": []})
            if r["status"] == "登":
                cities[r["city"]]["登"].append(r)
            else:
                cities[r["city"]]["野"].append(r)
        new_total = sum(1 for r in rows if 401 <= r["seq"] <= 460 and r["status"] != "未")
        lines.append("## 时代%d %s" % (idx, label))
        lines.append("")
        lines.append("新人该时代出场 %d 人 / 60。" % new_total)
        lines.append("")
        for city in sorted(cities, key=lambda c: -len(cities[c]["野"])):
            d = cities[city]
            fmt = lambda rs: "、".join(("★" if 401 <= r["seq"] <= 460 else "") + r["name"] for r in rs) or "—"
            star = sum(1 for r in d["野"] if 401 <= r["seq"] <= 460)
            lines.append("### %s（在城 %d / 在野 %d%s）" %
                         (city, len(d["登"]), len(d["野"]), "，含新人 %d" % star if star else ""))
            lines.append("")
            lines.append("- 在城：%s" % fmt(d["登"]))
            lines.append("- 在野：%s" % fmt(d["野"]))
            lines.append("")
    out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("已写出 %s（%d 行）" % (out_path, len(lines)))


if __name__ == "__main__":
    main()
