import json
import sqlite3
from typing import List, Dict, Any, Optional


class FrameIndexer:
    def __init__(self, db_path: str = ":memory:"):
        self.conn = sqlite3.connect(db_path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self._create_table()

    def _create_table(self) -> None:
        self.conn.execute(
            """
            CREATE TABLE IF NOT EXISTS frames (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                frame_number INTEGER NOT NULL,
                timestamp TEXT NOT NULL,
                hour INTEGER NOT NULL,
                zone TEXT NOT NULL,
                altitude_m REAL NOT NULL,
                caption TEXT NOT NULL,
                log_entry TEXT NOT NULL,
                objects_json TEXT NOT NULL,
                snapshot_path TEXT
            )
            """
        )
        cols = {row["name"] for row in self.conn.execute("PRAGMA table_info(frames)").fetchall()}
        if "snapshot_path" not in cols:
            self.conn.execute("ALTER TABLE frames ADD COLUMN snapshot_path TEXT")
        self.conn.commit()

    def index_frame(self, record: Dict[str, Any]) -> int:
        cur = self.conn.execute(
            """
            INSERT INTO frames (
                frame_number, timestamp, hour, zone, altitude_m, caption, log_entry, objects_json, snapshot_path
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                record["frame_number"],
                record["timestamp"],
                record["hour"],
                record["zone"],
                record["altitude_m"],
                record["caption"],
                record["log_entry"],
                json.dumps(record["objects"]),
                record.get("snapshot_path"),
            ),
        )
        self.conn.commit()
        return int(cur.lastrowid)

    @staticmethod
    def _to_minutes(ts: str) -> int:
        parts = ts.strip().split(":")
        return int(parts[0]) * 60 + int(parts[1])

    def query_frames(
        self,
        object_filter: Optional[str] = None,
        zone_filter: Optional[str] = None,
        time_from: Optional[str] = None,
        time_to: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        clauses = ["1=1"]
        params: List[Any] = []

        if object_filter and object_filter.strip().lower() not in {"", "all"}:
            term = object_filter.strip().lower()
            clauses.append("(LOWER(objects_json) LIKE ? OR LOWER(caption) LIKE ?)")
            params.extend([f"%{term}%", f"%{term}%"])

        if zone_filter and zone_filter.strip().lower() not in {"", "all"}:
            clauses.append("LOWER(zone) = ?")
            params.append(zone_filter.strip().lower())

        sql = f"SELECT * FROM frames WHERE {' AND '.join(clauses)} ORDER BY frame_number ASC"
        rows = self.conn.execute(sql, params).fetchall()

        min_from = self._to_minutes(time_from) if time_from and time_from.strip() else None
        max_to = self._to_minutes(time_to) if time_to and time_to.strip() else None

        output: List[Dict[str, Any]] = []
        for row in rows:
            item = dict(row)
            item["objects"] = json.loads(item.pop("objects_json"))
            ts_mins = self._to_minutes(item["timestamp"])
            if min_from is not None and ts_mins < min_from:
                continue
            if max_to is not None and ts_mins > max_to:
                continue
            output.append(item)
        return output

    def all_frames(self) -> List[Dict[str, Any]]:
        return self.query_frames()