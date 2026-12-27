# -*- coding: utf-8 -*-
"""独立验证生成结果。

两条判据同时成立才算通过：
  1) 删掉新增的 401～460 六十段后，剩下的内容逐字节等于「原厂 TIMES + 同一套加城改动」
     —— 即除新人、新城之外，一个字节都没动原版；
  2) 新城段与配套 PATH 的数量、编号、坐标与 `生成五时代.EXTRA_CITIES` 完全一致。

之所以跟「原厂 + 加城」比而不是跟纯原厂比：C1 城池扩容后，60 个原版城之外多了 61～64 四个城段
和若干条 PATH，这些是本 MOD 的合法改动，必须在验证里显式承认；除此之外的差异仍然一律算失败。
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
GEN = importlib.util.spec_from_file_location("sg2gen", HERE / "生成五时代.py")
_gen = importlib.util.module_from_spec(GEN)
GEN.loader.exec_module(_gen)

NEW_SEQS = "|".join(str(value) for value in range(401, 461))
NEW_BLOCK = re.compile(
    rf"\r\n\[GENERAL\]\r\nSEQUENCE=(?:{NEW_SEQS})\r\n.*?(?=\r\n\[GENERAL\])",
    re.S,
)


def digest(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest().upper()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=HERE / "生成")
    args = parser.parse_args()

    for era in range(1, 6):
        original = (ROOT / "侦察" / "解包" / f"TIMES{era}.INI").read_bytes()
        generated = (args.source / f"TIMES{era}.INI").read_bytes()
        expected = _gen.add_extra_cities(original.decode("big5"), era).encode("big5")

        text = generated.decode("big5")
        cleaned, removed = NEW_BLOCK.subn("", text)
        restored = cleaned.encode("big5")
        if removed != 60:
            raise ValueError(f"TIMES{era}: 新增段数量为 {removed}，不是 60")
        if restored != expected:
            raise ValueError(f"TIMES{era}: 删除新增武将段后，与「原件+加城」不一致")

        for item in _gen.EXTRA_CITIES:
            block = re.search(rf"\[CITY{item['no']:02d}\]\r\n([\s\S]*?)(?=\r\n\[)", text)
            if not block:
                raise ValueError(f"TIMES{era}: 缺 [CITY{item['no']:02d}]")
            body = block.group(1)
            if f"NAME={item['name']}" not in body:
                raise ValueError(f"TIMES{era}: CITY{item['no']} 城名不对")
            if f"POS={item['pos'][0]} {item['pos'][1]}" not in body:
                raise ValueError(f"TIMES{era}: CITY{item['no']} 坐标不对")

        names = re.findall(r"(?m)^NAME=([^\r\n]+)", text)
        if any(name.startswith("測試") for name in names):
            raise ValueError(f"TIMES{era}: 仍有測試人物/測試城")
        print(
            f"TIMES{era}: 通过；新人 60 段外逐字节等于「原件+4 新城」；"
            f"城 {len(re.findall(r'(?m)^\[CITY\d+\]', text))} 段；"
            f"{len(generated)} B；SHA256 {digest(generated)[:16]}…"
        )
    print("五份文件独立反向验证全部通过（含 C1 城池扩容）")


if __name__ == "__main__":
    main()
