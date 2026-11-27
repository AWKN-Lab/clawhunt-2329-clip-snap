"""切片起止吸附句子边界与时长合规校验（纯函数，不碰数据库与网络）。

任务：S5-IP-021 会员空间平台 · 切片起止吸附句子边界与时长合规校验。

规则（与任务描述一一对应，口径写死在模块常量里，测试按同一口径断言）：

1. 吸附：起止吸附到句子边界。句子边界 = 句末（句子 end_ms）与停顿
   处（相邻逐字时间戳间隔 >= PAUSE_MS 毫秒的词尾）。有逐字时间戳时优先
   用词尾时间戳，不用句子 end_ms。起吸附为不大于 raw 起点的最大边界
   （无则取文稿起点），止吸附为不小于 raw 止点的最小边界（无则取文稿终点）。
2. 时长：吸附后按 start_ms / end_ms 算时长。小于 30 秒时止点向后扩展到
   下一个句子边界，直到进入 30–60 秒或无边界可扩；大于 60 秒时止点向前
   收缩到上一个句子边界，直到进入 30–60 秒；收缩一步会跌破 30 秒或无
   边界可缩时丢弃，discard_reason="duration"。调整后仍不在 30–60 秒内
   则丢弃，discard_reason="duration"。
3. 敏感：调整后的切片与 disposition 为 pending / remove / need_license
   的敏感段有交集（>0 毫秒）时丢弃，discard_reason="sensitive"。
   disposition 为 approved 等其他值不视为敏感。
4. 重叠：两条切片时间重叠超过 50% 时只保留排名靠前的一条。重叠率 =
   重叠毫秒 / 两条中较短一条的时长；> 0.5 判定为重叠，后者丢弃，
   discard_reason="overlap"。rank 数字越小排名越靠前。
5. 字幕：字幕行按吸附后的时间重新分配时间码：每行钳制到切片起止范围
   内，落在范围外的行丢弃，再强制单调递增（后行起点不早于前行终点，
   被挤压到空的行丢弃）。
6. 通过的切片由 store.py 的写库函数写入 ip_output_versions
   （output_type=clip_script）。本模块不写库。

时间单位一律毫秒；所有测试数据均为虚构。
"""

from __future__ import annotations

MIN_DURATION_MS = 30_000
MAX_DURATION_MS = 60_000
PAUSE_MS = 500
OVERLAP_RATIO_THRESHOLD = 0.5
SENSITIVE_DISPOSITIONS = frozenset({"pending", "remove", "need_license"})


def sentence_boundaries(transcript: dict) -> list[int]:
    """从文稿抽出全部句子边界（毫秒，升序去重）。

    边界来源：文稿起点（首句起点）、每句句末、停顿处词尾。
    有逐字时间戳时句末取最后一词的 end_ms；无词时取句子 end_ms。
    """
    sentences = transcript.get("sentences") or []
    if not sentences:
        raise ValueError("transcript has no sentences")
    points: set[int] = set()
    for sent in sentences:
        words = sent.get("words") or []
        if words:
            points.add(int(words[0]["start_ms"]))
            points.add(int(words[-1]["end_ms"]))
            for prev, nxt in zip(words, words[1:]):
                if int(nxt["start_ms"]) - int(prev["end_ms"]) >= PAUSE_MS:
                    points.add(int(prev["end_ms"]))
        else:
            points.add(int(sent["start_ms"]))
            points.add(int(sent["end_ms"]))
    return sorted(points)


def _snap_start(boundaries: list[int], raw_start_ms: int) -> int:
    candidates = [b for b in boundaries if b <= raw_start_ms]
    return candidates[-1] if candidates else boundaries[0]


def _snap_end(boundaries: list[int], raw_end_ms: int) -> int:
    candidates = [b for b in boundaries if b >= raw_end_ms]
    return candidates[0] if candidates else boundaries[-1]


def _adjust_duration(boundaries: list[int], start_ms: int, end_ms: int):
    """按 30–60 秒调整止点；调不进范围返回 None（丢弃）。"""
    duration = end_ms - start_ms
    if duration < MIN_DURATION_MS:
        while end_ms - start_ms < MIN_DURATION_MS:
            later = [b for b in boundaries if b > end_ms]
            if not later:
                return None
            end_ms = later[0]
        return start_ms, end_ms
    if duration > MAX_DURATION_MS:
        while end_ms - start_ms > MAX_DURATION_MS:
            earlier = [b for b in boundaries if start_ms < b < end_ms]
            if not earlier:
                return None
            new_end = earlier[-1]
            if new_end - start_ms < MIN_DURATION_MS:
                return None
            end_ms = new_end
        return start_ms, end_ms
    return start_ms, end_ms


def _overlaps_ms(a_start: int, a_end: int, b_start: int, b_end: int) -> int:
    return max(0, min(a_end, b_end) - max(a_start, b_start))


def reallocate_subtitles(lines: list[dict], start_ms: int, end_ms: int) -> list[dict]:
    """字幕行重分配时间码：钳制到切片范围内，再强制单调递增。"""
    kept: list[dict] = []
    for line in lines or []:
        s = max(int(line["start_ms"]), start_ms)
        e = min(int(line["end_ms"]), end_ms)
        if e <= s:
            continue
        kept.append({"text": line.get("text", ""), "start_ms": s, "end_ms": e})
    kept.sort(key=lambda item: (item["start_ms"], item["end_ms"]))
    out: list[dict] = []
    for line in kept:
        if out and line["start_ms"] < out[-1]["end_ms"]:
            line = dict(line, start_ms=out[-1]["end_ms"])
            if line["end_ms"] <= line["start_ms"]:
                continue
        out.append(line)
    return out


def validate_clip(transcript: dict, clip: dict, sensitive_segments=None) -> dict:
    """校验并修正一条切片，返回 kept / discarded 的结果字典。

    discarded 的结果仍带吸附后的 start_ms / end_ms（供排查），
    duration_ms 为吸附后、时长调整前的时长；kept 的 duration_ms
    为调整后、最终写入的时长。
    """
    boundaries = sentence_boundaries(transcript)
    raw_start = int(clip["start_ms"])
    raw_end = int(clip["end_ms"])
    start_ms = _snap_start(boundaries, raw_start)
    end_ms = _snap_end(boundaries, raw_end)
    base = {
        "clip_id": clip.get("clip_id", ""),
        "rank": clip.get("rank", 0),
        "raw_start_ms": raw_start,
        "raw_end_ms": raw_end,
        "start_ms": start_ms,
        "end_ms": end_ms,
        "duration_ms": end_ms - start_ms,
        "discard_reason": None,
        "subtitle_lines": [],
    }
    if end_ms <= start_ms:
        return dict(base, status="discarded", discard_reason="duration")
    adjusted = _adjust_duration(boundaries, start_ms, end_ms)
    if adjusted is None:
        return dict(base, status="discarded", discard_reason="duration")
    start_ms, end_ms = adjusted
    for seg in sensitive_segments or []:
        if seg.get("disposition") not in SENSITIVE_DISPOSITIONS:
            continue
        if _overlaps_ms(start_ms, end_ms, int(seg["start_ms"]), int(seg["end_ms"])) > 0:
            return dict(
                base,
                status="discarded",
                start_ms=start_ms,
                end_ms=end_ms,
                duration_ms=end_ms - start_ms,
                discard_reason="sensitive",
            )
    return dict(
        base,
        status="kept",
        start_ms=start_ms,
        end_ms=end_ms,
        duration_ms=end_ms - start_ms,
        subtitle_lines=reallocate_subtitles(clip.get("subtitle_lines") or [], start_ms, end_ms),
    )


def deduplicate_clips(transcript: dict, clips: list[dict], sensitive_segments=None) -> list[dict]:
    """批量校验并按排名去重：重叠率 > 0.5 时只保留排名靠前的一条。

    返回与输入同顺序的结果；去重时按 rank 升序贪心保留。
    """
    results = [validate_clip(transcript, clip, sensitive_segments) for clip in clips]
    kept: list[dict] = []
    dropped_ids: set[str] = set()
    for result in sorted(
        (r for r in results if r["status"] == "kept"), key=lambda r: r["rank"]
    ):
        dropped = False
        for other in kept:
            overlap = _overlaps_ms(
                result["start_ms"], result["end_ms"], other["start_ms"], other["end_ms"]
            )
            shorter = min(result["duration_ms"], other["duration_ms"])
            if shorter > 0 and overlap / shorter > OVERLAP_RATIO_THRESHOLD:
                dropped = True
                break
        if dropped:
            dropped_ids.add(result["clip_id"])
        else:
            kept.append(result)
    out: list[dict] = []
    for result in results:
        if result["clip_id"] in dropped_ids:
            out.append(dict(result, status="discarded", discard_reason="overlap"))
        else:
            out.append(result)
    return out
