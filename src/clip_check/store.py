"""通过的切片写入 ip_output_versions（output_type=clip_script）。

本模块是写库函数的最小可验证实现：用 Python 标准库 sqlite3 落库，
表结构与生产约定的字段名一致（id / output_type / clip_id /
start_ms / end_ms / duration_ms / payload / created_at），只写
status 为 kept 的结果，未通过的写入会报 ValueError。

生产接线点：把 SqliteClipStore 换成 PostgreSQL 的实现（同一
insert / get 签名），其余代码不用改；README 的“生产接线”一节写明
了对接点。测试只用内存数据库，不连真实服务。
"""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone

OUTPUT_TYPE = "clip_script"


class SqliteClipStore:
    """ip_output_versions 的 sqlite 实现（测试与演示用）。"""

    def __init__(self, path: str = ":memory:"):
        self._conn = sqlite3.connect(path)
        self._conn.execute(
            "CREATE TABLE IF NOT EXISTS ip_output_versions ("
            "id INTEGER PRIMARY KEY AUTOINCREMENT,"
            "output_type TEXT NOT NULL,"
            "clip_id TEXT NOT NULL,"
            "start_ms INTEGER NOT NULL,"
            "end_ms INTEGER NOT NULL,"
            "duration_ms INTEGER NOT NULL,"
            "payload TEXT NOT NULL,"
            "created_at TEXT NOT NULL)"
        )
        self._conn.commit()

    def insert(self, result: dict) -> int:
        if result.get("status") != "kept":
            raise ValueError("only kept clips may be written to ip_output_versions")
        payload = json.dumps(result, ensure_ascii=False, sort_keys=True)
        cur = self._conn.execute(
            "INSERT INTO ip_output_versions "
            "(output_type, clip_id, start_ms, end_ms, duration_ms, payload, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (
                OUTPUT_TYPE,
                result["clip_id"],
                result["start_ms"],
                result["end_ms"],
                result["duration_ms"],
                payload,
                datetime.now(timezone.utc).isoformat(),
            ),
        )
        self._conn.commit()
        return int(cur.lastrowid)

    def get(self, version_id: int) -> dict | None:
        row = self._conn.execute(
            "SELECT id, output_type, clip_id, start_ms, end_ms, duration_ms, payload, created_at "
            "FROM ip_output_versions WHERE id = ?",
            (version_id,),
        ).fetchone()
        if row is None:
            return None
        return {
            "id": row[0],
            "output_type": row[1],
            "clip_id": row[2],
            "start_ms": row[3],
            "end_ms": row[4],
            "duration_ms": row[5],
            "payload": json.loads(row[6]),
            "created_at": row[7],
        }

    def close(self) -> None:
        self._conn.close()


def write_clip_script(store: SqliteClipStore, result: dict) -> int:
    """通过的切片写入 ip_output_versions，返回版本号 id。"""
    return store.insert(result)
