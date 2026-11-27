"""测试共享构造器：全部虚构数据，不含真实个人信息与企业信息。"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))


def word(text, start_ms, end_ms):
    return {"text": text, "start_ms": start_ms, "end_ms": end_ms}


def words_even(text, start_ms, end_ms, count=4):
    """把一句按时间均分成 count 个词（无停顿，词间无间隔）。"""
    step = (end_ms - start_ms) // count
    parts = [text[i : i + max(1, len(text) // count)] for i in range(count)]
    out = []
    for i in range(count):
        s = start_ms + i * step
        e = start_ms + (i + 1) * step if i < count - 1 else end_ms
        out.append(word(parts[i] or "词", s, e))
    return out


def sentence(text, start_ms, end_ms, words=None):
    return {
        "text": text,
        "start_ms": start_ms,
        "end_ms": end_ms,
        "words": words if words is not None else [],
    }


def make_transcript(sentences):
    return {"sentences": sentences}


def make_clip(clip_id, rank, start_ms, end_ms, lines=None):
    return {
        "clip_id": clip_id,
        "rank": rank,
        "start_ms": start_ms,
        "end_ms": end_ms,
        "subtitle_lines": lines if lines is not None else [],
    }


def line(text, start_ms, end_ms):
    return {"text": text, "start_ms": start_ms, "end_ms": end_ms}


def transcript_t1():
    """70 秒标准文稿：7 句，边界 0 / 8000 / 18000 / 28000 / 40000 /
    52000 / 62000 / 70000（毫秒）。"""
    return make_transcript(
        [
            sentence("欢迎来到会员空间。", 0, 8000, words_even("欢迎来到会员空间", 0, 8000)),
            sentence("今天分享三个案例。", 8000, 18000, words_even("今天分享三个案例", 8000, 18000)),
            sentence("第一个案例讲选址。", 18000, 28000, words_even("第一个案例讲选址", 18000, 28000)),
            sentence("第二个案例讲招商。", 28000, 40000, words_even("第二个案例讲招商", 28000, 40000)),
            sentence("第三个案例讲运营。", 40000, 52000, words_even("第三个案例讲运营", 40000, 52000)),
            sentence("总结一下今天的内容。", 52000, 62000, words_even("总结一下今天的内容", 52000, 62000)),
            sentence("下期再见。", 62000, 70000, words_even("下期再见", 62000, 70000)),
        ]
    )
