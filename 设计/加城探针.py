# -*- coding: utf-8 -*-
"""C1-a 加城探针：只在「时代1」加 1 座无主城，验证引擎能否吃下第 61 个城槽。

不改 `设计\生成\` 里的正式母本（反向验证依赖它逐字节可比），探针产物写 `探针\`：
  输入 设计\生成\TIMES1.INI
  输出 探针\TIMES1_加城探针.INI  →  部署到 D:\Games\SG2\TIMES1.INI

做法：
  1) 在 CITY60 段之后插入 [CITY61]，NAME=測試城，POS/FLAGPOS 放在襄平附近的空地，
     KING 留空（无主），POPULATION/DEFENSE/MONEY/RATE/FLAGS 给合理值；
  2) 在 PATH 末尾追加 [PATH119] 連接 測試城 ↔ 襄平（Point 给两城之间的中点）。
     城池图标不用画：地图图标是 `SHAPE\\MAP\\CITY01..04.SHP` 四档尺寸图，按城规模取图，
     坐标由 POS 决定 —— 这一步只验"第 61 个城槽能不能被装载"，不验地图美观。

用法：
  python 设计\\加城探针.py            # 生成 + 部署（部署前自动备份游戏内 TIMES1）
  python 设计\\加城探针.py --revert   # 用备份还原游戏内 TIMES1
"""
from __future__ import annotations

import re
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SRC = HERE / "生成" / "TIMES1.INI"
OUT = ROOT / "探针" / "TIMES1_加城探针.INI"
GAME = Path(r"D:\Games\SG2\TIMES1.INI")
BACKUP = ROOT / "备份" / "加城探针前" / "TIMES1.INI"

NEW_CITY = """[CITY61]\r
NAME=測試城\r
KING=\r
MAJOR=\r
WISE=\r
POPULATION=50000\r
DEFENSE=200\r
MONEY=1000\r
POS=1060 150\r
FLAGPOS=1060 150\r
RATE=1\r
FLAGS=2\r
"""


def main() -> None:
    if "--revert" in sys.argv:
        if BACKUP.exists():
            shutil.copy2(BACKUP, GAME)
            print(f"已还原游戏内 TIMES1：{GAME}（来自 {BACKUP}）")
        else:
            print("没有备份可还原")
        return

    text = SRC.read_bytes().decode("big5")

    # 1) 找 CITY60 段的结束位置（下一个段头）
    m60 = re.search(r"\[CITY60\]\r\n", text)
    if not m60:
        raise SystemExit("没找到 [CITY60]")
    nxt = re.search(r"\r\n\[", text[m60.end():])
    insert_at = m60.end() + nxt.start()
    if "[PATH" not in text[insert_at:insert_at + 12]:
        raise SystemExit(f"CITY60 之后不是 PATH 段，实际：{text[insert_at:insert_at + 12]!r}")
    text = text[:insert_at] + "\r\n" + NEW_CITY + text[insert_at + 2:]

    # 2) PATH 末尾追加一条连线（用襄平的实际名字）
    names = {int(a): b for a, b in re.findall(r"\[CITY(\d+)\]\r\nNAME=([^\r]*)", text)}
    xiangping = names.get(1)
    if not xiangping:
        raise SystemExit("取不到 CITY01 的名字")
    last_path = list(re.finditer(r"\[PATH\d+\][^\[]*", text))[-1]
    new_path = ("[PATH119]\r\nStart=測試城\r\nEnd=%s\r\nLength=60\r\n"
                "Point=1080,120\r\n" % xiangping)
    end = last_path.end()
    if text[end:end + 2] == "\r\n":
        end += 2
    text = text[:end] + new_path + text[end:]

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_bytes(text.encode("big5"))

    # 3) 自检：段数、城数、Big5 可逆
    cities = re.findall(r"(?m)^\[CITY(\d+)\]", text)
    paths = re.findall(r"(?m)^\[PATH(\d+)\]", text)
    print(f"生成 {OUT}：{len(text.encode('big5'))} B；CITY {len(cities)} 段（末号 {cities[-1]}）；"
          f"PATH {len(paths)} 条；新增城名 {names[1]} 为襄平，连线 測試城↔{xiangping}")

    # 4) 部署（先备份）
    BACKUP.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(GAME, BACKUP)
    shutil.copy2(OUT, GAME)
    print(f"已部署 → {GAME}（备份 {BACKUP}）")
    print("验证：启动游戏 → 新游戏 → 时代1 → 看地图襄平东北侧是否多出一座『測試城』，"
          "并确认城数变 61；验完用 --revert 还原。")


if __name__ == "__main__":
    main()
