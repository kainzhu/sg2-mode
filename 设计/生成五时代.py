# -*- coding: utf-8 -*-
"""从 设计/武将.csv 生成五份正式 TIMES 文件。

输入是 PAK 解出的五份原始文件，不叠加 003 探针；因此输出自动洗白
測試甲、測試一～五。新增人物统一为在野，POS 控制五时代出场。

默认只写 设计/生成，不碰游戏目录；显式传 --deploy 才部署。
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import shutil
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
BASE_DIR = ROOT / "侦察" / "解包"
DEFAULT_OUT = HERE / "生成"
ROSTER = HERE / "武将.csv"
MAGIC = ROOT / "侦察" / "解包" / "MAGIC.INI"
GAME_MAGIC = Path(r"D:\Games\SG2\MAGIC.INI")
EXPECTED_SEQ = list(range(401, 461))
ENCODING = "big5"


def read_big5(path: Path) -> str:
    return path.read_bytes().decode(ENCODING)


def encode_checked(text: str, label: str) -> bytes:
    try:
        raw = text.encode(ENCODING, errors="strict")
    except UnicodeEncodeError as exc:
        raise ValueError(f"{label}: 存在 Big5 无法编码的字符：{exc}") from exc
    if raw.decode(ENCODING) != text:
        raise ValueError(f"{label}: Big5 往返校验失败")
    if text.count("\n") != text.count("\r\n") or "\r" in text.replace("\r\n", ""):
        raise ValueError(f"{label}: 行尾不是纯 CRLF，拒绝写出")
    return raw


def general_match(text: str, name: str) -> re.Match[str]:
    pattern = (
        r"(?s)\[GENERAL\]\r\n(SEQUENCE=\d+\r\nNAME="
        + re.escape(name)
        + r"\r\n.*?)(?=\r\n\[GENERAL\])"
    )
    match = re.search(pattern, text)
    if not match:
        raise ValueError(f"找不到武将模板：{name}")
    return match


def replace_field(block: str, key: str, value: str | int) -> str:
    pattern = rf"(?m)^{re.escape(key)}=[^\r\n]*"
    if len(re.findall(pattern, block)) != 1:
        raise ValueError(f"模板字段 {key} 数量不是 1")
    return re.sub(pattern, lambda _: f"{key}={value}", block)


def section_ids(magic_text: str, section: str) -> set[int]:
    return {
        int(value)
        for value in re.findall(
            rf"(?ms)^\[{section}\]\s*?SEQUENCE\s*=\s*(\d+)", magic_text
        )
    }


def city_names(text: str) -> set[str]:
    return set(re.findall(r"(?ms)^\[CITY\d+\]\r\nNAME=([^\r\n]+)", text))


def load_roster(path: Path, original_text: str) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle))
    required = {
        "SEQUENCE", "NAME", "FACE", "STR", "INT",
        "POS1", "POS2", "POS3", "POS4", "POS5", "TEMPLATE", "GROUP",
    }
    if set(rows[0]) != required:
        raise ValueError(f"CSV 字段不符：{set(rows[0])}")
    if len(rows) != 60:
        raise ValueError(f"名单必须为 60 人，实际 {len(rows)}")

    sequences = [int(row["SEQUENCE"]) for row in rows]
    names = [row["NAME"] for row in rows]
    if sorted(sequences) != EXPECTED_SEQ or len(set(sequences)) != 60:
        raise ValueError("SEQUENCE 必须恰好覆盖 401～460 且不重复")
    if len(set(names)) != 60:
        raise ValueError("NAME 存在重复")
    if "測試" in "".join(names):
        raise ValueError("正式名单不能含測試名")

    original_names = set(re.findall(r"(?ms)^SEQUENCE=\d+\r\nNAME=([^\r\n]+)", original_text))
    duplicate = sorted(set(names) & original_names)
    if duplicate:
        raise ValueError(f"与原版 400 人重名：{duplicate}")

    valid_cities = city_names(original_text)
    for index, row in enumerate(rows):
        seq = int(row["SEQUENCE"])
        if row["FACE"] != rf"FACE\FACE{seq:03d}":
            raise ValueError(f"{row['NAME']}: FACE 必须与编号一致")
        for key in ("STR", "INT"):
            value = int(row[key])
            if not 0 <= value <= 100:
                raise ValueError(f"{row['NAME']}: {key} 超出 0～100")
        for era in range(5):
            pos = row[f"POS{era + 1}"]
            if pos != "未" and pos not in valid_cities:
                raise ValueError(f"{row['NAME']}: POS{era + 1} 不是有效城池：{pos}")
        general_match(original_text, row["TEMPLATE"])
        # 在生成前逐字验证，避免到写文件阶段才发现生僻字。
        encode_checked(row["NAME"], f"{row['NAME']} 姓名")
    return rows


def derived_hp(str_value: int, band: tuple[int, int] | None = None,
               ref: list[int] | None = None, ref_sum: list[int] | None = None) -> int:
    """HP 推导。默认沿用旧线性公式；给了 band/ref 时改用“原版分位映射”：
    取该 STR 在原版 STR 分布中的分位，再取原版 HP 分布同分位的值（clamp 进 band）。"""
    if band and ref and ref_sum:
        p = share_below(ref_sum, str_value)
        v = quantile(ref, p) if ref_sum else 0
        return int(max(band[0], min(band[1], round(v))))
    return max(25, min(99, int(str_value * 0.75 + 22 + 0.5)))


def derived_mp(int_value: int, band: tuple[int, int] | None = None,
               ref: list[int] | None = None, ref_sum: list[int] | None = None) -> int:
    if band and ref and ref_sum:
        p = share_below(ref_sum, int_value)
        v = quantile(ref, p)
        return int(max(band[0], min(band[1], round(v))))
    return max(10, min(60, int(int_value * 0.55 + 3 + 0.5)))


def share_below(sorted_vals: list[int], v: float) -> float:
    """v 在 sorted_vals 中的分位（0..1，用中位秩）"""
    lo = sum(1 for x in sorted_vals if x < v)
    eq = sum(1 for x in sorted_vals if x == v)
    return (lo + eq / 2) / len(sorted_vals)


def quantile(sorted_vals: list[int], p: float) -> float:
    k = (len(sorted_vals) - 1) * max(0.0, min(1.0, p))
    lo = int(k)
    hi = min(lo + 1, len(sorted_vals) - 1)
    return sorted_vals[lo] + (sorted_vals[hi] - sorted_vals[lo]) * (k - lo)


def original_bands(base_text: str) -> dict:
    """从原版 TIMES1 里取 400 人的 STR/INT/BaseHP/BaseMP 分布，供分位映射用"""
    blocks = re.split(r"(?m)^\[GENERAL\]\r?$", base_text)[1:]
    rec = []
    for block in blocks:
        m = re.search(r"(?m)^SEQUENCE=(\d+)", block)
        if not m or not (1 <= int(m.group(1)) <= 400):
            continue
        f = {}
        for key in ("STR", "INT", "BaseHP", "BaseMP"):
            mm = re.search(rf"(?m)^{key}=(-?\d+)", block)
            if not mm:
                break
            f[key] = int(mm.group(1))
        if len(f) == 4:
            rec.append(f)
    if len(rec) < 300:
        raise ValueError(f"原版样本不足：{len(rec)}")
    return {
        "str": sorted(r["STR"] for r in rec),
        "int": sorted(r["INT"] for r in rec),
        "hp": sorted(r["BaseHP"] for r in rec),
        "mp": sorted(r["BaseMP"] for r in rec),
    }



def make_block(template: str, row: dict[str, str], era: int, bands: dict | None = None) -> str:
    seq = int(row["SEQUENCE"])
    pos_values = [row[f"POS{index}"] for index in range(1, 6)]
    current = pos_values[era - 1]
    block = template
    if bands:
        hp = derived_hp(int(row["STR"]), (bands["hp"][0], bands["hp"][-1]), bands["hp"], bands["str"])
        mp = derived_mp(int(row["INT"]), (bands["mp"][0], bands["mp"][-1]), bands["mp"], bands["int"])
    else:
        hp = derived_hp(int(row["STR"]))
        mp = derived_mp(int(row["INT"]))
    overrides = {
        "SEQUENCE": f"{seq:03d}",
        "NAME": row["NAME"],
        "FACE": row["FACE"],
        "STR": int(row["STR"]),
        "INT": int(row["INT"]),
        "BaseHP": hp,
        "BaseMP": mp,
        "POS": " ".join(pos_values),
        "CITY": "" if current == "未" else current,
        "Status": "未" if current == "未" else "野",
        "LoyalKing": "",
        "BLOOD": "",
    }
    for key, value in overrides.items():
        block = replace_field(block, key, value)
    return block.rstrip("\r\n")


def trailing_spaces(text: str) -> str:
    match = re.search(r"[ \t]+$", text)
    return match.group(0) if match else ""


# ---------------------------------------------------------------- 城池扩容（C1）
# 引擎侧容量是 64（侦察\城池容量.md：0x405339 cmp [ebp+8],0x40 与 0x430BDB 循环上限 0x40），
# 原版只填了 60 段，这里补满第 61～64 号。坐标须落在陆地且与既有 60 城不重叠（已按 CHINAMAP 逐点核过）。
EXTRA_CITIES = [
    {"no": 61, "name": "酒泉", "pos": (150, 60), "pop": 62000, "def": 208, "money": 1820,
     "rate": 2, "kings": ["董卓", "馬騰", "馬騰", "馬騰", "徹里吉"]},
    {"no": 62, "name": "上郡", "pos": (440, 175), "pop": 78000, "def": 236, "money": 2240,
     "rate": 3, "kings": ["董卓", "董卓", "馬騰", "馬騰", "曹操"]},
    {"no": 63, "name": "交趾", "pos": (300, 900), "pop": 88000, "def": 176, "money": 2640,
     "rate": 3, "kings": ["劉焉", "劉表", "劉璋", "孟獲", "孟獲"]},
    {"no": 64, "name": "蒼梧", "pos": (560, 900), "pop": 96000, "def": 188, "money": 2810,
     "rate": 3, "kings": ["劉焉", "劉表", "劉表", "劉備", "孫權"]},
]

# 新路网：13 条（用户 2026-12-27 指定）。两端可以是新城↔原版城，也可以是原版城↔原版城。
# 原版已有的同名道路会自动跳过，不重复生成。
EXTRA_PATHS = [
    ("酒泉", "西涼"), ("酒泉", "上郡"),
    ("上郡", "晉陽"), ("上郡", "弘農"),
    ("交趾", "建寧"), ("交趾", "零陵"), ("交趾", "蒼梧"),
    ("蒼梧", "零陵"), ("蒼梧", "廬陵"), ("蒼梧", "夷州"),
    ("襄平", "北海"),
    ("汝南", "長板"),
    ("上庸", "梓潼"),
]


def city_pos(text: str, name: str) -> tuple[int, int]:
    m = re.search(rf"(?m)^\[CITY\d+\]\r\nNAME={re.escape(name)}\r\n[\s\S]*?^POS=(\d+) (\d+)", text)
    if not m:
        raise ValueError(f"找不到城池 {name} 的 POS")
    return int(m.group(1)), int(m.group(2))


def existing_path_pairs(text: str) -> set[frozenset]:
    pairs = set()
    for m in re.finditer(r"(?m)^\[PATH\d+\]\r\nStart=([^\r\n]+)\r\nEnd=([^\r\n]+)", text):
        pairs.add(frozenset((m.group(1), m.group(2))))
    return pairs


def add_extra_cities(text: str, era: int) -> str:
    """把第 61～64 城与配套 PATH 插进一份 TIMES。

    插入位置有讲究（见 侦察\\PE_扩容上限.md 与 侦察\\城池容量.md）：
      城段必须落在 CITY 序列内部（CITY60 之后、PATH001 之前），不能排到文件尾填充区之后；
      PATH 段必须落在 PATH 序列内部（最后一条 PATH 之后、[GENERAL] 之前）。
    """
    king_names = set(re.findall(r"(?m)^\[KING\d+\]\r\nNAME=([^\r\n]+)", text))
    existing_cities = re.findall(r"(?m)^\[CITY\d+\]\r\nNAME=([^\r\n]+)", text)
    pos_seen = {tuple(map(int, m.groups())) for m in
                re.finditer(r"(?m)^POS=(\d+) (\d+)\r?$", text)}

    city_blocks = []
    for item in EXTRA_CITIES:
        if item["name"] in existing_cities:
            raise ValueError(f"TIMES{era}: 城名 {item['name']} 与原版重复")
        if item["pos"] in pos_seen:
            raise ValueError(f"TIMES{era}: 坐标 {item['pos']} 与原版城池重叠")
        pos_seen.add(item["pos"])
        king = item["kings"][era - 1]
        if king and king not in king_names:
            king = ""          # 该时代没有这家势力 → 该城无主
        x, y = item["pos"]
        city_blocks.append(
            f"[CITY{item['no']:02d}]\r\nNAME={item['name']}\r\nKING={king}\r\n"
            f"MAJOR={king}\r\nWISE={king}\r\nPOPULATION={item['pop']}\r\n"
            f"DEFENSE={item['def']}\r\nMONEY={item['money']}\r\n"
            f"POS={x} {y}\r\nFLAGPOS={x} {y}\r\nRATE={item['rate']}\r\nFLAGS=4\r\n"
        )

    anchor = re.search(r"(?m)^\[PATH001\]", text)
    if not anchor:
        raise ValueError(f"TIMES{era}: 找不到 [PATH001]")
    text = text[: anchor.start()] + "\r\n" + "".join(city_blocks) + text[anchor.start():]

    # PATH：接着现有最大编号往后排，插在最后一个 PATH 之后、[GENERAL] 之前
    paths = list(re.finditer(r"(?m)^\[PATH(\d+)\]", text))
    next_id = max(int(m.group(1)) for m in paths) + 1
    pairs_now = existing_path_pairs(text)
    path_blocks = []
    for a, b in EXTRA_PATHS:
        key = frozenset((a, b))
        if key in pairs_now:
            continue                       # 原版已有这条路（或不区分方向重复），跳过
        pairs_now.add(key)
        x1, y1 = city_pos(text, a)
        x2, y2 = city_pos(text, b)
        length = int(((x2 - x1) ** 2 + (y2 - y1) ** 2) ** 0.5)
        path_blocks.append(
            f"[PATH{next_id:03d}]\r\nStart={a}\r\nEnd={b}\r\n"
            f"Length={length}\r\nPoint={(x1 + x2) // 2},{(y1 + y2) // 2}\r\n"
        )
        next_id += 1

    last_path = list(re.finditer(r"(?m)^\[PATH\d+\]", text))[-1]
    following = re.search(r"\r\n\[", text[last_path.end():])
    insert_at = last_path.end() + following.start() + 2
    text = text[:insert_at] + "\r\n" + "".join(path_blocks) + text[insert_at:]

    cities_now = re.findall(r"(?m)^\[CITY(\d+)\]", text)
    if len(cities_now) != 64:
        raise ValueError(f"TIMES{era}: 城池段数为 {len(cities_now)}，不是 64")
    return text



def build_one(
    base_text: str,
    roster: list[dict[str, str]],
    era: int,
    magic_ids: set[int],
    wise_ids: set[int],
    bands: dict | None = None,
) -> tuple[str, list[dict[str, object]]]:
    anchor = general_match(base_text, "于禁")
    if "測試" in anchor.group(0):
        raise ValueError("原始底座含測試名，不能用于正式生成")

    additions = []
    report = []
    for row in roster:
        template_match = general_match(base_text, row["TEMPLATE"])
        block = make_block(template_match.group(1), row, era, bands)
        for skill_id in re.findall(r"(?m)^SKILL=(\d+),", block):
            if int(skill_id) not in magic_ids:
                raise ValueError(f"{row['NAME']}: 非法武将技 {skill_id}")
        for wise_id in re.findall(r"(?m)^WISESKILL=(\d+),", block):
            if int(wise_id) not in wise_ids:
                raise ValueError(f"{row['NAME']}: 非法军师技 {wise_id}")
        additions.append("\r\n[GENERAL]\r\n" + block)
        report.append({
            "sequence": int(row["SEQUENCE"]),
            "name": row["NAME"],
            "city": "" if row[f"POS{era}"] == "未" else row[f"POS{era}"],
            "status": "未" if row[f"POS{era}"] == "未" else "野",
            "template": row["TEMPLATE"],
        })

    result = base_text[:anchor.end()] + "".join(additions) + base_text[anchor.end():]
    old_padding = trailing_spaces(base_text)
    if trailing_spaces(result) != old_padding:
        raise ValueError("末尾空格填充发生变化")

    sequences = [int(v) for v in re.findall(r"(?m)^SEQUENCE=(\d+)\r?$", result)]
    if len(sequences) != 460 or len(set(sequences)) != 460:
        raise ValueError(f"输出编号数量异常：{len(sequences)}")
    if not EXPECTED_SEQ == sorted(set(sequences) & set(EXPECTED_SEQ)):
        raise ValueError("输出未完整包含 401～460")
    if "NAME=測試" in result:
        raise ValueError("输出仍含測試人物")
    return result, report


def sha256(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest().upper()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--roster", type=Path, default=ROSTER)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--magic", type=Path, default=GAME_MAGIC if GAME_MAGIC.exists() else MAGIC)
    parser.add_argument("--deploy", type=Path, help="显式指定游戏目录才部署")
    parser.add_argument("--legacy-hp", action="store_true",
                        help="回退到旧线性 HP/MP 公式（默认用原版分位映射，见 设计\\数值分布校准.md）")
    args = parser.parse_args()

    magic_text = read_big5(args.magic)
    magic_ids = section_ids(magic_text, "MAGIC")
    wise_ids = section_ids(magic_text, "WISE")
    if len(magic_ids) not in (110, 118) or len(wise_ids) != 67:
        raise ValueError(f"技能配置数量异常：MAGIC={len(magic_ids)} WISE={len(wise_ids)}")

    base_texts = {era: read_big5(BASE_DIR / f"TIMES{era}.INI") for era in range(1, 6)}
    roster = load_roster(args.roster, base_texts[1])
    bands = None if args.legacy_hp else original_bands(base_texts[1])
    args.output.mkdir(parents=True, exist_ok=True)

    manifest: dict[str, object] = {
        "roster": str(args.roster),
        "base": "PAK 解包原始 TIMES1～5（非 003 探针）",
        "magic_source": str(args.magic),
        "magic_count": len(magic_ids),
        "wise_count": len(wise_ids),
        "count": 460,
        "new_count": 60,
        "appearance": "新增人物按 POS 出场，出场时 Status=野",
        "hp_formula": ("legacy: round_half_up(STR*0.75+22) clamp 25..99" if args.legacy_hp
                       else "原版分位映射: 取 STR 在原版 STR 分布的分位 → 原版 HP 同分位值"),
        "mp_formula": ("legacy: round_half_up(INT*0.55+3) clamp 10..60" if args.legacy_hp
                       else "原版分位映射: 取 INT 在原版 INT 分布的分位 → 原版 MP 同分位值"),
        "files": [],
    }
    all_sequence_sets = []
    for era in range(1, 6):
        text, people = build_one(base_texts[era], roster, era, magic_ids, wise_ids, bands)
        text = add_extra_cities(text, era)
        raw = encode_checked(text, f"TIMES{era}.INI")
        destination = args.output / f"TIMES{era}.INI"
        destination.write_bytes(raw)
        sequences = {int(v) for v in re.findall(r"(?m)^SEQUENCE=(\d+)\r?$", text)}
        all_sequence_sets.append(sequences)
        manifest["files"].append({
            "file": destination.name,
            "bytes": len(raw),
            "sha256": sha256(raw),
            "crlf": text.count("\r\n"),
            "trailing_spaces": len(trailing_spaces(text)),
            "new_people": people,
        })

    if any(item != all_sequence_sets[0] for item in all_sequence_sets[1:]):
        raise ValueError("五时代 SEQUENCE 集合不一致")

    # 清单最后写；任何时代失败都不会留下“成功”清单。
    manifest_path = args.output / "生成清单.json"
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"已生成五份正式 TIMES：{args.output}")
    for item in manifest["files"]:
        print(f"  {item['file']}: {item['bytes']} B  SHA256 {item['sha256'][:16]}…")
    print("校验：460 编号、五时代集合一致、Big5、CRLF、末尾填充、技能编号均通过")

    if args.deploy:
        backup = ROOT / "_回收" / ("v2.1_" + datetime.now().strftime("%Y%m%d_%H%M%S"))
        backup.mkdir(parents=True, exist_ok=False)
        args.deploy.mkdir(parents=True, exist_ok=True)
        for era in range(1, 6):
            source = args.output / f"TIMES{era}.INI"
            target = args.deploy / source.name
            if target.exists():
                shutil.copy2(target, backup / target.name)
            shutil.copy2(source, target)
            if sha256(target.read_bytes()) != sha256(source.read_bytes()):
                raise IOError(f"部署后哈希不一致：{target}")
        print(f"已部署到 {args.deploy}；原文件备份在 {backup}")


if __name__ == "__main__":
    main()
