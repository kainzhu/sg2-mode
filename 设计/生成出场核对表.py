# -*- coding: utf-8 -*-
"""从 设计\武将.csv 生成五时代「城 → 应出现在野新人」对照表，供游戏内验收用。"""
import csv, collections

rows = list(csv.DictReader(open(r"设计\武将.csv", encoding="utf-8-sig")))
rows.sort(key=lambda r: int(r["SEQUENCE"]))
eras = ["黄巾之乱", "讨伐董卓", "群雄割据", "赤壁之战", "三国鼎立"]
out = ["# 五时代出场核对表（游戏内验收用）", "",
       "来源：`设计\\武将.csv` 的 POS1～POS5；`未` 表示该时代未登场。",
       "60 人统一为**在野**，所以游戏里要看「搜索」或「登用」里的在野名单，不进所属势力武将数。", ""]

for i, era in enumerate(eras, start=1):
    key = "POS%d" % i
    by_city = collections.OrderedDict()
    pending = []
    for r in rows:
        pos = r[key].strip()
        if pos == "未":
            pending.append(r["NAME"].strip()); continue
        by_city.setdefault(pos, []).append(r["NAME"].strip())
    out.append("## %d. %s" % (i, era))
    out.append("")
    out.append("| 城 | 应出现的在野新人 | 人数 |")
    out.append("|---|---|---|")
    for city, names in sorted(by_city.items(), key=lambda kv: (-len(kv[1]), kv[0])):
        out.append("| %s | %s | %d |" % (city, "、".join(names), len(names)))
    out.append("")
    out.append("- 本时代登场合计：**%d 人 / %d 城**；未登场 %d 人（不应在任何城出现）：%s" %
               (sum(len(v) for v in by_city.values()), len(by_city), len(pending), "、".join(pending)))
    out.append("")

open(r"设计\出场核对表.md", "w", encoding="utf-8").write("\n".join(out))
print("已生成 设计\\出场核对表.md")
for i, era in enumerate(eras, start=1):
    key = "POS%d" % i
    c = collections.Counter(r[key].strip() for r in rows if r[key].strip() != "未")
    print("  %s：登场 %d 人 / %d 城，最大城 %s(%d)" % (era, sum(c.values()), len(c), c.most_common(1)[0][0], c.most_common(1)[0][1]))
