# -*- coding: utf-8 -*-
"""按武将.csv 的 SEQUENCE/NAME/FACE 显式生成 401～460 专属头像。

不依赖 PNG 文件名排序，不直接写入游戏目录。输出后逐张回读 SHP，
验证 100×120、25236 字节、行指针与 CSV 编号映射。
"""
from __future__ import annotations

import csv
import hashlib
import json
import os
import sys
from pathlib import Path

from PIL import Image, ImageEnhance

ROOT = Path(__file__).resolve().parent
PROJECT = ROOT.parent
sys.path.insert(0, str(PROJECT / "侦察"))
import shp_tool as T  # noqa: E402

CSV_PATH = ROOT / "武将.csv"
PNG_DIR = ROOT / "头像" / "png"
OUT_DIR = ROOT / "头像" / "SHP"
SMALL_DIR = ROOT / "头像" / "100x120"
BACK_DIR = ROOT / "头像" / "回读"
MANIFEST = ROOT / "头像" / "头像清单.json"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest().upper()


def crop_resize(src: Path, dst: Path, w: int = 100, h: int = 120) -> None:
    """沿用已实测样张的取景、色彩与锐化参数。"""
    im = Image.open(src).convert("RGB")
    tw, th = im.size
    cw = int(tw * 0.62)
    ch = int(cw * h / w)
    if ch > th:
        ch = th
        cw = int(ch * w / h)
    left = (tw - cw) // 2
    top = int(th * 0.02)
    if top + ch > th:
        top = th - ch
    im = im.crop((left, top, left + cw, top + ch))
    im = ImageEnhance.Color(im).enhance(1.22)
    im = ImageEnhance.Contrast(im).enhance(1.12)
    im = im.resize((w, h), Image.LANCZOS)
    im = ImageEnhance.Sharpness(im).enhance(1.35)
    im.save(dst)


def load_roster() -> list[dict[str, str]]:
    with CSV_PATH.open("r", encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == 60, f"CSV 人数不是 60：{len(rows)}"
    sequences = [int(row["SEQUENCE"]) for row in rows]
    assert sequences == list(range(401, 461)), "编号必须严格为 401～460"
    assert len({row["NAME"] for row in rows}) == 60, "CSV 存在重名"
    for row in rows:
        no = int(row["SEQUENCE"])
        assert row["FACE"] == rf"FACE\FACE{no:03d}", f"{no} FACE 映射错误"
    return rows


def main() -> None:
    rows = load_roster()
    expected_sources = {f"{row['NAME']}.png" for row in rows}
    actual_sources = {p.name for p in PNG_DIR.glob("*.png")}
    assert actual_sources == expected_sources, (
        f"原图集合不一致；缺少={sorted(expected_sources - actual_sources)}；"
        f"多出={sorted(actual_sources - expected_sources)}"
    )
    for directory in (OUT_DIR, SMALL_DIR, BACK_DIR):
        directory.mkdir(parents=True, exist_ok=True)

    records = []
    for row in rows:
        no = int(row["SEQUENCE"])
        name = row["NAME"]
        src = PNG_DIR / f"{name}.png"
        small = SMALL_DIR / f"{no:03d}_{name}.png"
        shp = OUT_DIR / f"FACE{no:03d}.SHP"
        back = BACK_DIR / f"{no:03d}_{name}.png"

        crop_resize(src, small)
        size = T.encode(str(small), str(shp), order="rgb")
        data = shp.read_bytes()
        hd = T.read_header(data)
        assert size == len(data) == 25236, f"{no} SHP 大小错误"
        assert (hd["w"], hd["h"]) == (100, 120), f"{no} 尺寸错误"
        assert hd["ptrs"][0] == T.HEADER, f"{no} 首行指针错误"
        assert hd["ptrs"][-1] == T.HEADER + 119 * T.STRIDE, f"{no} 末行指针错误"
        img, back_hd = T.decode(str(shp), order="rgb")
        assert img.size == (100, 120) and back_hd["size"] == 25236
        img.save(back)

        records.append({
            "sequence": no,
            "name": name,
            "face": row["FACE"],
            "source": str(src.relative_to(PROJECT)),
            "source_sha256": sha256(src),
            "small": str(small.relative_to(PROJECT)),
            "shp": str(shp.relative_to(PROJECT)),
            "shp_sha256": sha256(shp),
            "bytes": size,
            "readback": str(back.relative_to(PROJECT)),
            "readback_ok": True,
        })
        print(f"FACE{no:03d}.SHP <- {name}.png  {size} B  回读 OK")

    assert [r["sequence"] for r in records] == list(range(401, 461))
    assert len({r["shp_sha256"] for r in records}) == 60, "存在字节完全相同的 SHP"
    manifest = {
        "roster": str(CSV_PATH.relative_to(PROJECT)),
        "mapping": "CSV SEQUENCE/NAME/FACE 显式映射，不按文件名排序",
        "format": "100x120 RGB565 SHP",
        "bytes_each": 25236,
        "count": len(records),
        "source_duplicates_by_sha256": len({r["source_sha256"] for r in records}) != 60,
        "shp_duplicates_by_sha256": len({r["shp_sha256"] for r in records}) != 60,
        "records": records,
    }
    MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"共 {len(records)} 张，编号 401～460；清单：{MANIFEST}")


if __name__ == "__main__":
    main()
