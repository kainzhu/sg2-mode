# -*- coding: utf-8 -*-
"""存档名册核对：从 .SAV 里直接判定"武将是否被引擎装载"。

原理：三国群英传2 存档中武将名为 Big5 明文，每条约 287 字节。
用法：
    python 侦察\\存档名册核对.py                # 扫 SAVES 下所有存档
    python 侦察\\存档名册核对.py SANGO07.SAV     # 只查指定存档
输出：原版 400 人命中数、新增 60 人命中数、缺失清单。
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SAVE_DIR = Path(r"D:\Games\SG2\SAVES")
ORIG_LIST = ROOT / "侦察" / "SG2武将名.txt"
NEW_CSV = ROOT / "设计" / "武将.csv"


def load_expected():
    import csv

    orig = []
    for line in ORIG_LIST.read_text(encoding="utf-8").splitlines():
        name = line.strip()
        if name and name != "盜賊":
            orig.append(name)
    new = []
    with NEW_CSV.open(encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            new.append(row["NAME"].strip())
    return orig, new


def check(sav: Path, orig, new):
    data = sav.read_bytes()
    def hits(name):
        try:
            pat = name.encode("cp950")
        except UnicodeEncodeError:
            pat = name.encode("big5", errors="replace")
        return data.count(pat)

    o_hit = [n for n in orig if hits(n) > 0]
    n_hit = [n for n in new if hits(n) > 0]
    n_miss = [n for n in new if hits(n) == 0]
    o_miss = [n for n in orig if hits(n) == 0]
    print(f"===== {sav.name}  ({len(data)} B) =====")
    print(f"原版 {len(orig)} 人：命中 {len(o_hit)}，缺 {len(o_miss)}")
    if o_miss:
        print("  原版缺失：", "、".join(o_miss[:20]), "..." if len(o_miss) > 20 else "")
    print(f"新增 {len(new)} 人：命中 {len(n_hit)}，缺 {len(n_miss)}")
    if n_miss:
        print("  新增缺失：", "、".join(n_miss))
    else:
        print("  新增 60 人全部出现在存档中")
    print()
    return len(o_hit), len(n_hit)


def main():
    orig, new = load_expected()
    if len(sys.argv) > 1:
        arg = sys.argv[1]
        sav = SAVE_DIR / arg if not Path(arg).is_absolute() else Path(arg)
        check(sav, orig, new)
        return
    files = sorted(SAVE_DIR.glob("SANGO*.SAV"))
    if not files:
        print(f"{SAVE_DIR} 下没有存档")
        return
    for f in files:
        check(f, orig, new)


if __name__ == "__main__":
    main()
