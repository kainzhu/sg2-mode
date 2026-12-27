# -*- coding: utf-8 -*-
"""外部资源优先性判定（C1/C2 共用前置）。

问题：游戏目录里的同名资源，是否优先于 `Sango2.PAK` 里的那一份？
做法：把 PAK 内的 `SHAPE\\FACE\\FACE001.SHP`（曹操头像，编号 001）取出来，
      在四周画一圈 6 px 红框，写到 `D:\\Games\\SG2\\SHAPE\\FACE\\FACE001.SHP`。
      进游戏「新游戏 → 选君主」，看曹操头像有没有红框：
        有红框 → 外部优先，地图图标/字库都可以外部替换，不必碰 PAK；
        没红框 → PAK 优先，改资源必须等长写回 PAK。

用法：
  python 侦察\\外部优先验证.py            # 投放带红框的探针
  python 侦察\\外部优先验证.py --revert   # 删除探针，恢复原状
"""
import struct
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from shp_tool import decode, encode  # noqa: E402

from PIL import Image, ImageDraw  # noqa: E402

PAK = Path(r"D:\Games\SG2\Sango2.PAK")
TARGET = Path(r"D:\Games\SG2\SHAPE\FACE\FACE001.SHP")
TMP_PNG = HERE / "解包_贴图" / "FACE001_探针.png"


def pak_entry(pak: Path, want: str):
    with pak.open("rb") as f:
        head = f.read(24)
        count, idx_off = struct.unpack_from("<II", head, 4)
        f.seek(idx_off)
        raw = f.read(count * 64)
        for i in range(count):
            rec = raw[i * 64:(i + 1) * 64]
            size, off = struct.unpack_from("<II", rec, 0)
            name = rec[0x18:0x18 + 40].split(b"\x00")[0].decode("latin1")
            if name.upper() == want.upper():
                f.seek(off)
                return f.read(size)
    raise KeyError(want)


def main():
    if "--revert" in sys.argv:
        if TARGET.exists():
            TARGET.unlink()
            print(f"已删除探针：{TARGET}")
        else:
            print("探针不在，无需删除")
        return

    data = pak_entry(PAK, r"SHAPE\FACE\FACE001.SHP")
    src = HERE / "解包_贴图" / "FACE001.SHP"
    TMP_PNG.parent.mkdir(parents=True, exist_ok=True)
    src.write_bytes(data)
    img, hd = decode(str(src))
    print(f"PAK 内 FACE001.SHP：{len(data)} B，{hd['w']}×{hd['h']}，色键 0x{hd['key']:04X}")

    rgb = img.convert("RGB")
    dr = ImageDraw.Draw(rgb)
    dr.rectangle([0, 0, hd["w"] - 1, hd["h"] - 1], outline=(255, 0, 0), width=6)
    rgb.save(TMP_PNG)
    TARGET.parent.mkdir(parents=True, exist_ok=True)
    size = encode(str(TMP_PNG), str(TARGET))
    print(f"已投放探针：{TARGET}（{size} B，四周 6 px 红框）")
    print("验证：进游戏 → 新游戏 → 选君主界面看曹操头像是否有红框；验完执行 --revert")


if __name__ == "__main__":
    main()
