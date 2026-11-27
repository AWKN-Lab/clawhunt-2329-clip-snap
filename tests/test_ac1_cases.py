"""AC1：12 组构造用例（过短、过长、句中切断、重叠、含敏感段）结果与期望一致（pytest）。

共 14 组：过短 2 组、过长 2 组、句中切断 1 组、停顿吸附 1 组、
逐字时间戳优先 1 组、敏感 3 组 + 对照 1 组、重叠 2 组、字幕 1 组。
"""

from clip_check.core import deduplicate_clips, validate_clip
from conftest import (
    line,
    make_clip,
    make_transcript,
    sentence,
    transcript_t1,
    word,
    words_even,
)


def test_case_01_short_extends_to_next_boundary():
    """过短：raw 20 秒，吸附后 32 秒，进入 30–60 秒，保留。"""
    result = validate_clip(transcript_t1(), make_clip("c01", 1, 10000, 30000))
    assert result["status"] == "kept"
    assert (result["start_ms"], result["end_ms"], result["duration_ms"]) == (8000, 40000, 32000)


def test_case_02_short_still_too_short_discarded():
    """过短：整篇文稿只有 20 秒，扩无可扩，丢弃 duration。"""
    short = make_transcript([sentence("只有一句话。", 0, 20000, words_even("只有一句话", 0, 20000))])
    result = validate_clip(short, make_clip("c02", 1, 2000, 15000))
    assert result["status"] == "discarded"
    assert result["discard_reason"] == "duration"


def test_case_03_long_shrinks_forward():
    """过长：raw 65 秒吸附后 70 秒，止点向前收缩两步到 52 秒，保留。"""
    result = validate_clip(transcript_t1(), make_clip("c03", 1, 0, 65000))
    assert result["status"] == "kept"
    assert (result["start_ms"], result["end_ms"], result["duration_ms"]) == (0, 52000, 52000)


def test_case_04_long_single_sentence_discarded():
    """过长：单句 70 秒无边界可缩，丢弃 duration。"""
    single = make_transcript([sentence("一句话很长很长。", 0, 70000, words_even("一句话很长很长", 0, 70000))])
    result = validate_clip(single, make_clip("c04", 1, 0, 70000))
    assert result["status"] == "discarded"
    assert result["discard_reason"] == "duration"


def test_case_05_mid_sentence_cut_snaps_to_boundaries():
    """句中切断：起止都在句中，吸附到相邻句末，保留。"""
    result = validate_clip(transcript_t1(), make_clip("c05", 1, 9000, 30000))
    assert result["status"] == "kept"
    assert (result["start_ms"], result["end_ms"]) == (8000, 40000)


def test_case_06_pause_boundary_snaps_to_word_end():
    """停顿吸附：raw 起点落在 800 毫秒停顿里，吸附到停顿前词尾 1500。"""
    pause_transcript = make_transcript(
        [
            sentence(
                "我们先看数据。",
                0,
                8000,
                [word("我们", 0, 1500), word("先看", 2300, 4000), word("数据", 4000, 8000)],
            ),
            sentence("第二句。", 8000, 16000, words_even("第二句", 8000, 16000)),
            sentence("第三句。", 16000, 24000, words_even("第三句", 16000, 24000)),
            sentence("第四句。", 24000, 32000, words_even("第四句", 24000, 32000)),
            sentence("第五句。", 32000, 40000, words_even("第五句", 32000, 40000)),
        ]
    )
    result = validate_clip(pause_transcript, make_clip("c06", 1, 1800, 36000))
    assert result["status"] == "kept"
    assert result["start_ms"] == 1500
    assert result["end_ms"] == 40000


def test_case_07_word_timestamps_preferred_over_sentence_end():
    """逐字时间戳优先：句末标 10000，末词止于 9200，吸附用 9200。"""
    word_transcript = make_transcript(
        [
            sentence(
                "欢迎来到会员空间。",
                0,
                10000,
                [word("欢迎", 0, 3000), word("来到", 3000, 6000), word("会员空间", 6000, 9200)],
            ),
            sentence("第二句。", 10000, 20000, words_even("第二句", 10000, 20000)),
            sentence("第三句。", 20000, 30000, words_even("第三句", 20000, 30000)),
            sentence("第四句。", 30000, 40000, words_even("第四句", 30000, 40000)),
            sentence("第五句。", 40000, 50000, words_even("第五句", 40000, 50000)),
        ]
    )
    result = validate_clip(word_transcript, make_clip("c07", 1, 9300, 45000))
    assert result["status"] == "kept"
    assert result["start_ms"] == 9200
    assert result["end_ms"] == 50000


def test_case_08_sensitive_pending_discarded():
    """含敏感段：与 pending 段重叠，丢弃 sensitive。"""
    sensitive = [{"start_ms": 20000, "end_ms": 25000, "disposition": "pending"}]
    result = validate_clip(transcript_t1(), make_clip("c08", 1, 10000, 45000), sensitive)
    assert result["status"] == "discarded"
    assert result["discard_reason"] == "sensitive"


def test_case_09_sensitive_remove_discarded():
    """含敏感段：与 remove 段重叠，丢弃 sensitive。"""
    sensitive = [{"start_ms": 20000, "end_ms": 25000, "disposition": "remove"}]
    result = validate_clip(transcript_t1(), make_clip("c09", 1, 10000, 45000), sensitive)
    assert result["status"] == "discarded"
    assert result["discard_reason"] == "sensitive"


def test_case_10_sensitive_need_license_discarded():
    """含敏感段：与 need_license 段重叠，丢弃 sensitive。"""
    sensitive = [{"start_ms": 20000, "end_ms": 25000, "disposition": "need_license"}]
    result = validate_clip(transcript_t1(), make_clip("c10", 1, 10000, 45000), sensitive)
    assert result["status"] == "discarded"
    assert result["discard_reason"] == "sensitive"


def test_case_11_sensitive_approved_kept():
    """对照：disposition 为 approved 的段不视为敏感，保留。"""
    sensitive = [{"start_ms": 20000, "end_ms": 25000, "disposition": "approved"}]
    result = validate_clip(transcript_t1(), make_clip("c11", 1, 10000, 45000), sensitive)
    assert result["status"] == "kept"
    assert (result["start_ms"], result["end_ms"]) == (8000, 52000)


def test_case_12_overlap_over_half_keeps_higher_rank():
    """重叠：两条完全重叠，重叠率 100% > 50%，只保留排名靠前的一条。"""
    clips = [make_clip("c12a", 1, 0, 45000), make_clip("c12b", 2, 5000, 50000)]
    results = deduplicate_clips(transcript_t1(), clips)
    by_id = {r["clip_id"]: r for r in results}
    assert by_id["c12a"]["status"] == "kept"
    assert by_id["c12b"]["status"] == "discarded"
    assert by_id["c12b"]["discard_reason"] == "overlap"


def test_case_13_overlap_under_half_keeps_both():
    """重叠：重叠 12 秒 / 较短 40 秒 = 30% <= 50%，两条都保留。"""
    clips = [make_clip("c13a", 1, 0, 32000), make_clip("c13b", 2, 30000, 70000)]
    results = deduplicate_clips(transcript_t1(), clips)
    assert [r["status"] for r in results] == ["kept", "kept"]


def test_case_14_subtitle_lines_reallocated():
    """字幕：越界行钳制、坏行与范围外行丢弃，余下 3 行。"""
    lines = [
        line("欢迎来到", 5000, 12000),
        line("总结", 45000, 60000),
        line("坏行", 20000, 18000),
        line("案例", 30000, 35000),
        line("范围外", 60000, 65000),
    ]
    result = validate_clip(transcript_t1(), make_clip("c14", 1, 10000, 45000, lines))
    assert result["status"] == "kept"
    assert (result["start_ms"], result["end_ms"]) == (8000, 52000)
    subs = result["subtitle_lines"]
    assert len(subs) == 3
    assert [(s["start_ms"], s["end_ms"]) for s in subs] == [
        (8000, 12000),
        (30000, 35000),
        (45000, 52000),
    ]
