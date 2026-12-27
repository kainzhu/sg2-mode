# -*- coding: utf-8 -*-
"""B3 登场分布摊薄：统计五时代“新人按城”的扎堆情况，并给出摊薄方案。

- 现状来源：`设计\\武将.csv` 的 POS1..POS5（与原版 `TIMES*.INI` 的 POS 同义）
- 参照：原版同名将所在城、以及各城在该时代的**原版在城人数**（越少越空）
- 输出：`设计\\登场分布分析.md`（现状 + 建议 + 移动清单），不改数据
"""
from __future__ import annotations

import csv
import re
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
BASE = ROOT / "侦察" / "解包"
ROSTER = HERE / "武将.csv"
OUT = HERE / "登场分布分析.md"


def parse_era(era: int):
    text = (BASE / f"TIMES{era}.INI").read_bytes().decode("big5")
    gens = []
    for block in re.split(r"(?m)^\[GENERAL\]\r?$", text)[1:]:
        seq = re.search(r"(?m)^SEQUENCE=(\d+)", block)
        if not seq:
            continue
        n = int(seq.group(1))
        if 401 <= n <= 460:
            continue
        city = re.search(r"(?m)^CITY=([^\r\n]*)", block)
        status = re.search(r"(?m)^Status=([^\r\n]*)", block)
        gens.append({
            "seq": n,
            "city": (city.group(1).strip() if city else ""),
            "status": (status.group(1).strip() if status else ""),
        })
    return gens


def main() -> None:
    with ROSTER.open(encoding="utf-8-sig", newline="") as fh:
        roster = list(csv.DictReader(fh))

    lines, add = [], None
    lines = []
    add = lines.append
    add("# B3 登场分布分析（摊薄前）\n")

    for era in range(1, 6):
        gens = parse_era(era)
        orig_per_city = defaultdict(int)
        for g in gens:
            if g["city"] and g["status"] not in ("", "未"):
                orig_per_city[g["city"]] += 1
        new_per_city = defaultdict(list)
        for row in roster:
            city = row[f"POS{era}"]
            if city != "未":
                new_per_city[city].append(row["NAME"])
        total_new = sum(len(v) for v in new_per_city.values())
        add(f"## 时代{era}：新人出场 {total_new} 人，分布在 {len(new_per_city)} 城\n")
        add("| 城 | 新人 | 原版在城 | 合计 | 新人名单 |")
        add("|---|---|---|---|---|")
        for city, names in sorted(new_per_city.items(), key=lambda kv: (-len(kv[1]), kv[0])):
            add("| %s | %d | %d | %d | %s |" % (
                city, len(names), orig_per_city.get(city, 0),
                len(names) + orig_per_city.get(city, 0), "、".join(names)))
        dup = {c: v for c, v in new_per_city.items() if len(v) >= 3}
        if dup:
            add("")
            add("扎堆（≥3 人同城）：" + "；".join(f"{c} {len(v)} 人" for c, v in sorted(dup.items())) + "\n")
        else:
            add("")
        add("")

    OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"写出 {OUT}")


if __name__ == "__main__":
    main()
