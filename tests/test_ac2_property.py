"""AC2：保留下来的切片时长都在 30–60 秒内（属性测试 100 例）。

固定种子 20261127 的伪随机生成：每例随机造 4–10 句文稿、随机 raw
切片、0–2 段随机敏感段；断言保留的切片时长必在 30–60 秒内，
丢弃的必带 duration / sensitive 原因；并断言 100 例中至少 10 例
保留（防测试空转）。
"""

import random

from clip_check.core import deduplicate_clips, validate_clip
from conftest import line, make_clip, make_transcript, sentence

SEED = 20261127
EXAMPLES = 100
DISPOSITIONS = ["pending", "remove", "need_license", "approved"]


def random_case(rng):
    n = rng.randint(4, 10)
    sentences = []
    cursor = 0
    for i in range(n):
        dur = rng.randint(4000, 15000)
        sentences.append(sentence("第 %d 句。" % (i + 1), cursor, cursor + dur))
        cursor += dur
    total = cursor
    raw_dur = rng.randint(20000, 75000)
    raw_start = rng.randint(0, total - 5000)
    raw_end = min(total, raw_start + raw_dur)
    sensitive = []
    for _ in range(rng.randint(0, 2)):
        s = rng.randint(0, total - 2000)
        sensitive.append(
            {
                "start_ms": s,
                "end_ms": min(total, s + rng.randint(1000, 8000)),
                "disposition": rng.choice(DISPOSITIONS),
            }
        )
    lines = []
    for j in range(rng.randint(0, 3)):
        s = rng.randint(0, total - 1000)
        lines.append(line("字幕 %d" % j, s, min(total, s + rng.randint(500, 9000))))
    clip = make_clip("prop", 1, raw_start, raw_end, lines)
    return make_transcript(sentences), clip, sensitive


def test_property_kept_duration_within_30_60s():
    rng = random.Random(SEED)
    kept_count = 0
    for _ in range(EXAMPLES):
        transcript, clip, sensitive = random_case(rng)
        result = validate_clip(transcript, clip, sensitive)
        if result["status"] == "kept":
            kept_count += 1
            assert 30000 <= result["duration_ms"] <= 60000, result
            assert result["end_ms"] - result["start_ms"] == result["duration_ms"]
        else:
            assert result["discard_reason"] in ("duration", "sensitive"), result
    assert kept_count >= 10, "kept %d / 100，属性测试空转" % kept_count


def test_property_dedup_never_keeps_overlapping_pair():
    rng = random.Random(SEED + 1)
    for _ in range(EXAMPLES):
        transcript, _, _ = random_case(rng)
        total = transcript["sentences"][-1]["end_ms"]
        clips = []
        for k in range(rng.randint(1, 4)):
            raw_dur = rng.randint(20000, 75000)
            raw_start = rng.randint(0, total - 5000)
            clips.append(
                make_clip("d%d" % k, k + 1, raw_start, min(total, raw_start + raw_dur))
            )
        results = deduplicate_clips(transcript, clips)
        kept = [r for r in results if r["status"] == "kept"]
        for i, a in enumerate(kept):
            for b in kept[i + 1 :]:
                overlap = max(0, min(a["end_ms"], b["end_ms"]) - max(a["start_ms"], b["start_ms"]))
                shorter = min(a["duration_ms"], b["duration_ms"])
                assert overlap / shorter <= 0.5, (a, b)
        for r in results:
            if r["status"] == "discarded":
                assert r["discard_reason"] in ("duration", "sensitive", "overlap"), r
