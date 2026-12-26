# -*- coding: utf-8 -*-
"""独立验证生成结果：删除 401～460 后必须逐字节等于 PAK 原始文件。"""
from pathlib import Path
import argparse
import hashlib
import re

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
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
        text = generated.decode("big5")
        cleaned, removed = NEW_BLOCK.subn("", text)
        restored = cleaned.encode("big5")
        if removed != 60:
            raise ValueError(f"TIMES{era}: 新增段数量为 {removed}，不是 60")
        if restored != original:
            raise ValueError(f"TIMES{era}: 删除新增段后不能逐字节还原原件")
        names = re.findall(r"(?m)^NAME=([^\r\n]+)", text)
        if any(name.startswith("測試") for name in names):
            raise ValueError(f"TIMES{era}: 仍有測試人物")
        print(
            f"TIMES{era}: 通过；60 段外逐字节等于原件；"
            f"{len(generated)} B；SHA256 {digest(generated)[:16]}…"
        )
    print("五份文件独立反向验证全部通过")


if __name__ == "__main__":
    main()
