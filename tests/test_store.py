"""写库函数：通过的切片写入 ip_output_versions（output_type=clip_script）。"""

import pytest

from clip_check.core import validate_clip
from clip_check.store import SqliteClipStore, write_clip_script
from conftest import make_clip, transcript_t1


def test_write_kept_clip_returns_version_and_row_matches():
    store = SqliteClipStore()
    try:
        result = validate_clip(transcript_t1(), make_clip("w1", 1, 10000, 45000))
        assert result["status"] == "kept"
        version_id = write_clip_script(store, result)
        row = store.get(version_id)
        assert row is not None
        assert row["output_type"] == "clip_script"
        assert row["clip_id"] == "w1"
        assert (row["start_ms"], row["end_ms"], row["duration_ms"]) == (
            result["start_ms"],
            result["end_ms"],
            result["duration_ms"],
        )
        assert row["payload"]["clip_id"] == "w1"
        assert 30000 <= row["duration_ms"] <= 60000
    finally:
        store.close()


def test_write_discarded_clip_refused():
    store = SqliteClipStore()
    try:
        single_result = {
            "clip_id": "w2",
            "rank": 1,
            "status": "discarded",
            "discard_reason": "duration",
            "start_ms": 0,
            "end_ms": 20000,
            "duration_ms": 20000,
            "subtitle_lines": [],
        }
        with pytest.raises(ValueError):
            write_clip_script(store, single_result)
        assert store.get(1) is None
    finally:
        store.close()


def test_get_missing_version_returns_none():
    store = SqliteClipStore()
    try:
        assert store.get(999) is None
    finally:
        store.close()
