"""演示：对一条句中切断的切片做校验与写库（虚构数据）。

用法：PYTHONPATH=src python3 scripts/demo.py
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from clip_check.core import validate_clip  # noqa: E402
from clip_check.store import SqliteClipStore, write_clip_script  # noqa: E402


def main() -> int:
    transcript = {
        "sentences": [
            {"text": "欢迎来到会员空间。", "start_ms": 0, "end_ms": 8000, "words": []},
            {"text": "今天分享三个案例。", "start_ms": 8000, "end_ms": 18000, "words": []},
            {"text": "第一个案例讲选址。", "start_ms": 18000, "end_ms": 28000, "words": []},
            {"text": "第二个案例讲招商。", "start_ms": 28000, "end_ms": 40000, "words": []},
            {"text": "第三个案例讲运营。", "start_ms": 40000, "end_ms": 52000, "words": []},
            {"text": "总结一下今天的内容。", "start_ms": 52000, "end_ms": 62000, "words": []},
            {"text": "下期再见。", "start_ms": 62000, "end_ms": 70000, "words": []},
        ]
    }
    clip = {"clip_id": "demo-1", "rank": 1, "start_ms": 9000, "end_ms": 30000,
            "subtitle_lines": [{"text": "欢迎来到", "start_ms": 5000, "end_ms": 12000}]}
    result = validate_clip(transcript, clip)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    store = SqliteClipStore()
    try:
        version_id = write_clip_script(store, result)
        row = store.get(version_id)
        print("WRITE: ip_output_versions id=%d output_type=%s" % (version_id, row["output_type"]))
    finally:
        store.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
