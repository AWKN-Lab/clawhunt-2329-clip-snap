"""AC3：字幕行时间码单调递增且落在切片起止范围内（断言）。

构造用例逐行断言 + 100 例随机复核：保留切片的字幕行必满足
start_ms >= 切片起点、end_ms <= 切片止点、每行 end_ms > start_ms、
且按 start_ms / end_ms 单调递增（后行起点不早于前行终点）。
"""

import random

from clip_check.core import validate_clip
from conftest import line, make_clip, transcript_t1
from test_ac2_property import EXAMPLES, random_case


def assert_subtitles_ok(result):
    subs = result["subtitle_lines"]
    assert result["status"] == "kept"
    for s in subs:
        assert result["start_ms"] <= s["start_ms"] < s["end_ms"] <= result["end_ms"], s
    for prev, cur in zip(subs, subs[1:]):
        assert cur["start_ms"] >= prev["end_ms"], (prev, cur)


def test_subtitles_constructed_out_of_order_lines():
    """构造：乱序与越界字幕行重分配后仍单调且在范围内。"""
    lines = [
        line("后行", 40000, 48000),
        line("前行", 9000, 15000),
        line("越界", 60000, 68000),
        line("中行", 20000, 26000),
    ]
    result = validate_clip(transcript_t1(), make_clip("s1", 1, 10000, 45000, lines))
    assert_subtitles_ok(result)
    assert [(s["start_ms"], s["end_ms"]) for s in result["subtitle_lines"]] == [
        (9000, 15000),
        (20000, 26000),
        (40000, 48000),
    ]


def test_subtitles_constructed_empty_lines_kept():
    """构造：无字幕行的切片照常保留，字幕列表为空。"""
    result = validate_clip(transcript_t1(), make_clip("s2", 1, 10000, 45000, []))
    assert_subtitles_ok(result)
    assert result["subtitle_lines"] == []


def test_subtitles_property_100_examples():
    rng = random.Random(20261127 + 2)
    checked = 0
    for _ in range(EXAMPLES):
        transcript, clip, sensitive = random_case(rng)
        result = validate_clip(transcript, clip, sensitive)
        if result["status"] == "kept":
            assert_subtitles_ok(result)
            checked += 1
    assert checked >= 10, "checked %d / 100，复核空转" % checked
