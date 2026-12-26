# -*- coding: utf-8 -*-
"""从本次运行轨迹整理 image_gen 的完整提示词、参数与真实短链。

用法：python 设计\整理头像生成记录.py [trajectory.jsonl]
仅整理本任务新生成的 39 张；既有 21 张来源见头像清单与样张目录。
"""
from __future__ import annotations

import csv
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DEFAULT_TRACE = Path(r"C:\Users\kainz\AppData\Local\Doubao\User Data\Profile 3\.doubao\agent_mode\workspace\.sessions\38462064556784386\agents\m_0cwr6I9jvz7\system\trajectory.jsonl")
TRACE = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_TRACE
OUT = ROOT / "头像" / "生成记录.json"
RESULT_RE = re.compile(
    r'<image_generation_result index="(?P<index>\d+)" status="(?P<status>[^"]+)">'
    r'<pixel_size width="(?P<width>\d+)" height="(?P<height>\d+)" />'
    r'<uri>(?P<uri>[^<]+)</uri>'
)


def main() -> None:
    rows = [json.loads(line) for line in TRACE.read_text(encoding="utf-8").splitlines() if line.strip()]
    results = {row.get("tool_call_id"): row.get("content", "") for row in rows if row.get("role") == "tool"}
    with (ROOT / "武将.csv").open("r", encoding="utf-8-sig", newline="") as f:
        roster = {row["NAME"]: int(row["SEQUENCE"]) for row in csv.DictReader(f)}

    records = []
    for row in rows:
        for call in row.get("tool_calls", []):
            function = call.get("function", {})
            if function.get("name") != "image_gen":
                continue
            arguments = function.get("arguments", {})
            if isinstance(arguments, str):
                arguments = json.loads(arguments)
            content = results.get(call.get("id"), "")
            returned = list(RESULT_RE.finditer(content))
            requests = arguments.get("request_list", [])
            assert len(returned) == len(requests), f"调用 {call.get('id')} 请求与返回数量不一致"
            for request, match in zip(requests, returned):
                name = request["image_name"].removesuffix("头像")
                assert name in roster, f"未在 CSV 找到人物：{name}"
                records.append({
                    "sequence": roster[name],
                    "name": name,
                    "purpose": f"三国群英传2 MOD 专属头像 FACE{roster[name]:03d}",
                    "image_name": request["image_name"],
                    "prompt": request["prompt"],
                    "requested_width": request["width"],
                    "requested_height": request["height"],
                    "model_version": arguments.get("model_version", "未指定（工具默认）"),
                    "transparent": arguments.get("transparent", False),
                    "tool_call_id": call.get("id"),
                    "result_index": int(match.group("index")),
                    "status": match.group("status"),
                    "actual_width": int(match.group("width")),
                    "actual_height": int(match.group("height")),
                    "result_url": match.group("uri"),
                    "local_file": f"设计/头像/png/{name}.png",
                    "postprocess": "宽度62%居中裁切、顶部2%起裁、饱和×1.22、对比×1.12、缩至100×120、锐化×1.35、RGB565编码",
                })

    assert len(records) == 39, f"本任务新图应为 39 张，实际 {len(records)}"
    assert len({r["name"] for r in records}) == 39, "生成记录存在重名"
    records.sort(key=lambda r: r["sequence"])
    OUT.write_text(json.dumps({
        "source_trace": str(TRACE),
        "scope": "本任务新生成39张；既有21张未重新生成",
        "count": len(records),
        "records": records,
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"已整理 {len(records)} 条完整生图记录：{OUT}")


if __name__ == "__main__":
    main()
