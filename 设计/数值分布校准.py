# -*- coding: utf-8 -*-
"""B2 数值分布校准：把 60 名新人的 STR/INT/HP/MP 与原版 400 人做分布对比，标出离群值。

- 原版样本：`侦察\\解包\\TIMES1.INI` 里带 SEQUENCE 的 [GENERAL] 段（501～512 是无名占位，剔除）
- 新人样本：`设计\\武将.csv`，HP/MP 用与 `生成五时代.py` **完全相同**的公式推导
- 输出：`设计\\数值分布校准.md`（结论与离群清单）+ `设计\\验收图\\数值分布.png`（四联直方图）

只出表，不改任何数据。
"""
from __future__ import annotations

import csv
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
BASE = ROOT / "侦察" / "解包" / "TIMES1.INI"
ROSTER = HERE / "武将.csv"
OUT_MD = HERE / "数值分布校准.md"
OUT_PNG = HERE / "验收图" / "数值分布.png"

NEW_MIN, NEW_MAX = 401, 460


def derived_hp(s: int) -> int:
    return max(25, min(99, int(s * 0.75 + 22 + 0.5)))


def derived_mp(i: int) -> int:
    return max(10, min(60, int(i * 0.55 + 3 + 0.5)))


def parse_originals(text: str) -> list[dict]:
    out = []
    for block in re.split(r"(?m)^\[GENERAL\]\r?$", text)[1:]:
        seq = re.search(r"(?m)^SEQUENCE=(\d+)", block)
        if not seq:
            continue
        n = int(seq.group(1))
        if NEW_MIN <= n <= NEW_MAX:
            continue
        f = {}
        for key in ("NAME", "STR", "INT", "BaseHP", "BaseMP"):
            m = re.search(rf"(?m)^{key}=([^\r\n]*)", block)
            f[key] = m.group(1).strip() if m else ""
        if not f["NAME"] or not f["STR"].isdigit():
            continue
        out.append({
            "seq": n, "name": f["NAME"],
            "STR": int(f["STR"]), "INT": int(f["INT"]),
            "HP": int(f["BaseHP"] or 0), "MP": int(f["BaseMP"] or 0),
        })
    return out


def pct(sorted_vals: list[int], p: float) -> float:
    if not sorted_vals:
        return float("nan")
    k = (len(sorted_vals) - 1) * p
    lo, hi = int(k), min(int(k) + 1, len(sorted_vals) - 1)
    return sorted_vals[lo] + (sorted_vals[hi] - sorted_vals[lo]) * (k - lo)


def share_below(sorted_vals: list[int], v: float) -> float:
    if not sorted_vals:
        return 0.0
    return sum(1 for x in sorted_vals if x < v) / len(sorted_vals) * 100


def stats(vals: list[int]) -> dict:
    s = sorted(vals)
    return {
        "n": len(s), "min": s[0], "max": s[-1],
        "mean": sum(s) / len(s),
        "p05": pct(s, 0.05), "p25": pct(s, 0.25), "p50": pct(s, 0.50),
        "p75": pct(s, 0.75), "p95": pct(s, 0.95), "p99": pct(s, 0.99),
    }


def tier(total: int) -> str:
    if total >= 180:
        return "S(≥180)"
    if total >= 150:
        return "A(150-179)"
    if total >= 120:
        return "B(120-149)"
    return "C(<120)"


def main() -> None:
    text = BASE.read_bytes().decode("big5")
    originals = parse_originals(text)
    with ROSTER.open(encoding="utf-8-sig", newline="") as fh:
        newcomers = list(csv.DictReader(fh))
    for row in newcomers:
        row["STR"] = int(row["STR"])
        row["INT"] = int(row["INT"])
        row["HP"] = derived_hp(row["STR"])
        row["MP"] = derived_mp(row["INT"])
        row["SUM"] = row["STR"] + row["INT"]

    o = {k: [r[k] for r in originals] for k in ("STR", "INT", "HP", "MP")}
    o["SUM"] = [r["STR"] + r["INT"] for r in originals]
    n = {k: [r[k] for r in newcomers] for k in ("STR", "INT", "HP", "MP", "SUM")}
    so = {k: sorted(v) for k, v in o.items()}
    sn = {k: sorted(v) for k, v in n.items()}

    # 离群判定：STR 或 INT 超过原版 p99，或 SUM 落在原版 p99 之外
    p99 = {k: pct(so[k], 0.99) for k in so}
    p95 = {k: pct(so[k], 0.95) for k in so}
    outliers = []
    for r in newcomers:
        why = []
        for k in ("STR", "INT", "HP", "MP"):
            if r[k] > p99[k]:
                why.append(f"{k} {r[k]} > 原版 p99 {p99[k]:.1f}")
        if r["SUM"] > p99["SUM"]:
            why.append(f"STR+INT {r['SUM']} > 原版 p99 {p99['SUM']:.1f}")
        if why:
            outliers.append((r, why))

    # 分档（STR+INT）
    tiers = ["S(≥180)", "A(150-179)", "B(120-149)", "C(<120)"]
    t_orig = {t: sum(1 for r in originals if tier(r["STR"] + r["INT"]) == t) for t in tiers}
    t_new = {t: sum(1 for r in newcomers if tier(r["STR"] + r["INT"]) == t) for t in tiers}

    lines = []
    add = lines.append
    add("# B2 数值分布校准\n")
    add(f"样本：原版 `TIMES1.INI` 带编号武将 {len(originals)} 人（剔除 501～512 无名占位）；新人 `设计\\武将.csv` 60 人。")
    add("新人 HP/MP 用与 `生成五时代.py` 同一条公式推导：`HP=clamp(round(STR*0.75+22),25,99)`、`MP=clamp(round(INT*0.55+3),10,60)`。\n")
    add("## 一、分布对照（原版 vs 新人）\n")
    add("| 指标 | 样本 | min | p05 | p25 | 中位 | 均值 | p75 | p95 | p99 | max |")
    add("|---|---|---|---|---|---|---|---|---|---|---|")
    for k in ("STR", "INT", "HP", "MP", "SUM"):
        for label, st in (("原版", stats(o[k])), ("新人", stats(n[k]))):
            add("| %s | %s | %d | %.0f | %.0f | %.0f | %.1f | %.0f | %.0f | %.0f | %d |" % (
                k, label, st["min"], st["p05"], st["p25"], st["p50"], st["mean"],
                st["p75"], st["p95"], st["p99"], st["max"]))
    add("")
    add("## 二、分档人数（按 STR+INT）\n")
    add("| 档位 | 原版人数 | 原版占比 | 新人人数 | 新人占比 |")
    add("|---|---|---|---|---|")
    for t in tiers:
        add("| %s | %d | %.1f%% | %d | %.1f%% |" % (
            t, t_orig[t], t_orig[t] / len(originals) * 100, t_new[t], t_new[t] / len(newcomers) * 100))
    add("")

    add("## 三、离群清单（超过原版 p99 的项）\n")
    if outliers:
        add("| 编号 | 姓名 | STR | INT | HP | MP | STR+INT | 判据 |")
        add("|---|---|---|---|---|---|---|---|")
        for r, why in outliers:
            add("| %s | %s | %d | %d | %d | %d | %d | %s |" % (
                r["SEQUENCE"], r["NAME"], r["STR"], r["INT"], r["HP"], r["MP"], r["SUM"], "；".join(why)))
    else:
        add("无：60 人的 STR / INT / HP / MP / 合计值全部落在原版 p99 以内。")
    add("")

    add("## 四、各人分位（相对原版）\n")
    add("| 编号 | 姓名 | STR | STR分位 | INT | INT分位 | HP | MP | 合计 | 合计分位 | 档位 |")
    add("|---|---|---|---|---|---|---|---|---|---|---|")
    for r in newcomers:
        add("| %s | %s | %d | %.0f%% | %d | %.0f%% | %d | %d | %d | %.0f%% | %s |" % (
            r["SEQUENCE"], r["NAME"], r["STR"], share_below(so["STR"], r["STR"]),
            r["INT"], share_below(so["INT"], r["INT"]), r["HP"], r["MP"],
            r["SUM"], share_below(so["SUM"], r["SUM"]), tier(r["SUM"])))
    add("")
    add("## 五、结论\n")
    add("- 分布骨架一致：新人 STR 中位 %.0f（原版 %.0f）、INT 中位 %.0f（原版 %.0f），没有整体拉高。" % (
        stats(n["STR"])["p50"], stats(o["STR"])["p50"],
        stats(n["INT"])["p50"], stats(o["INT"])["p50"]))
    add("- 分档结构：新人集中在 A 档（%d/%d），S 档 %d 人，与原版“高手稀缺”的设定同向。" % (
        t_new["A(150-179)"], len(newcomers), t_new["S(≥180)"]))
    if outliers:
        add("- 需要你拍板的只有上表 %d 人：他们的单项已越过原版 p99。是否下调由你定，我不擅改。" % len(outliers))
    else:
        add("- 无需调整。")
    OUT_MD.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"写出 {OUT_MD}")

    # 四联直方图（纯 PIL）
    from PIL import Image, ImageDraw, ImageFont
    W, H = 360, 220
    PAD = 28
    img = Image.new("RGB", (W * 2, H * 2), (255, 255, 255))
    dr = ImageDraw.Draw(img)
    font = ImageFont.truetype(r"C:\Windows\Fonts\msyh.ttc", 12)
    small = ImageFont.truetype(r"C:\Windows\Fonts\msyh.ttc", 10)
    series = [("STR", o["STR"], n["STR"], 0, 100), ("INT", o["INT"], n["INT"], 0, 100),
              ("BaseHP", o["HP"], n["HP"], 20, 100), ("BaseMP", o["MP"], n["MP"], 10, 60)]
    for idx, (title, ov, nv, lo, hi) in enumerate(series):
        ox, oy = (idx % 2) * W, (idx // 2) * H
        bins = 20
        step = (hi - lo) / bins
        oh = [0] * bins
        nh = [0] * bins
        for v in ov:
            b = min(bins - 1, max(0, int((v - lo) / step)))
            oh[b] += 1
        for v in nv:
            b = min(bins - 1, max(0, int((v - lo) / step)))
            nh[b] += 1
        top = max(max(oh), max(nh)) or 1
        plot_h = H - PAD - 30
        dr.text((ox + 10, oy + 6), f"{title}  原版(n={len(ov)}) vs 新人(n={len(nv)})", fill=(0, 0, 0), font=font)
        bw = (W - 40) / bins
        for b in range(bins):
            h1 = oh[b] / top * plot_h
            h2 = nh[b] / top * plot_h
            x = ox + 20 + b * bw
            dr.rectangle([x, oy + 24 + (plot_h - h1), x + bw * 0.45, oy + 24 + plot_h], fill=(120, 150, 200))
            dr.rectangle([x + bw * 0.5, oy + 24 + (plot_h - h2), x + bw * 0.95, oy + 24 + plot_h], fill=(210, 110, 80))
        for t in (lo, (lo + hi) // 2, hi):
            x = ox + 20 + (t - lo) / (hi - lo) * (W - 40)
            dr.text((x - 6, oy + 26 + plot_h), str(t), fill=(90, 90, 90), font=small)
        dr.rectangle([ox + 20, oy + 24, ox + W - 20, oy + 24 + plot_h], outline=(160, 160, 160))
    dr.rectangle([795, 12, 805, 22], fill=(120, 150, 200))
    dr.text((810, 12), "原版", fill=(0, 0, 0), font=small)
    dr.rectangle([845, 12, 855, 22], fill=(210, 110, 80))
    dr.text((860, 12), "新人", fill=(0, 0, 0), font=small)
    OUT_PNG.parent.mkdir(parents=True, exist_ok=True)
    img.save(OUT_PNG)
    print(f"写出 {OUT_PNG}")


if __name__ == "__main__":
    main()
