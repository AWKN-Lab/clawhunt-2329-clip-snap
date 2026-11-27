"""切片起止吸附句子边界与时长合规校验（S5-IP-021 最小可验证样品）。"""

from clip_check.core import (
    MIN_DURATION_MS,
    MAX_DURATION_MS,
    OVERLAP_RATIO_THRESHOLD,
    PAUSE_MS,
    deduplicate_clips,
    reallocate_subtitles,
    sentence_boundaries,
    validate_clip,
)
from clip_check.store import SqliteClipStore, write_clip_script

__all__ = [
    "MIN_DURATION_MS",
    "MAX_DURATION_MS",
    "OVERLAP_RATIO_THRESHOLD",
    "PAUSE_MS",
    "deduplicate_clips",
    "reallocate_subtitles",
    "sentence_boundaries",
    "validate_clip",
    "SqliteClipStore",
    "write_clip_script",
]
