from __future__ import annotations

import json
import sqlite3
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any


SCHEMA = """
CREATE TABLE IF NOT EXISTS repo_snapshots (
  repository TEXT NOT NULL,
  snapshot_date TEXT NOT NULL,
  stars INTEGER NOT NULL,
  forks INTEGER NOT NULL,
  pushed_at TEXT,
  payload_json TEXT NOT NULL,
  PRIMARY KEY(repository, snapshot_date)
);
CREATE TABLE IF NOT EXISTS feedback (
  repository TEXT PRIMARY KEY,
  action TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  cooldown_until TEXT
);
CREATE TABLE IF NOT EXISTS recommendations (
  repository TEXT NOT NULL,
  report_date TEXT NOT NULL,
  score REAL NOT NULL,
  PRIMARY KEY(repository, report_date)
);
CREATE TABLE IF NOT EXISTS inspirations (
  inspiration_id TEXT PRIMARY KEY,
  repository TEXT NOT NULL,
  finding_type TEXT NOT NULL,
  pattern_name TEXT NOT NULL,
  evidence_hash TEXT NOT NULL,
  target_project TEXT NOT NULL,
  first_seen_at TEXT NOT NULL,
  last_seen_at TEXT NOT NULL,
  status TEXT NOT NULL
);
"""


class RadarState:
    def __init__(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        self.path = path
        self.conn = sqlite3.connect(path)
        self.conn.row_factory = sqlite3.Row
        self.conn.executescript(SCHEMA)

    def close(self) -> None:
        self.conn.close()

    def save_snapshot(self, repository: str, payload: dict[str, Any], day: date) -> int:
        previous = self.conn.execute(
            "SELECT stars FROM repo_snapshots WHERE repository=? AND snapshot_date<? "
            "ORDER BY snapshot_date DESC LIMIT 1",
            (repository, day.isoformat()),
        ).fetchone()
        stars = int(payload.get("stargazers_count") or payload.get("stars") or 0)
        self.conn.execute(
            "INSERT OR REPLACE INTO repo_snapshots VALUES (?, ?, ?, ?, ?, ?)",
            (
                repository,
                day.isoformat(),
                stars,
                int(payload.get("forks_count") or payload.get("forks") or 0),
                payload.get("pushed_at"),
                json.dumps(payload, ensure_ascii=False),
            ),
        )
        self.conn.commit()
        return stars - int(previous["stars"]) if previous else 0

    def feedback(self) -> dict[str, dict[str, str | None]]:
        return {
            row["repository"].lower(): dict(row)
            for row in self.conn.execute("SELECT * FROM feedback")
        }

    def set_feedback(self, repository: str, action: str, cooldown_days: int = 0) -> None:
        now = datetime.now(timezone.utc)
        cooldown = (now + timedelta(days=cooldown_days)).date().isoformat() if cooldown_days else None
        self.conn.execute(
            "INSERT OR REPLACE INTO feedback VALUES (?, ?, ?, ?)",
            (repository.lower(), action, now.isoformat(), cooldown),
        )
        self.conn.commit()

    def recent_recommendation_count(self, repository: str, since_days: int = 30) -> int:
        cutoff = (date.today() - timedelta(days=since_days)).isoformat()
        row = self.conn.execute(
            "SELECT COUNT(*) AS n FROM recommendations WHERE repository=? AND report_date>=?",
            (repository.lower(), cutoff),
        ).fetchone()
        return int(row["n"])

    def record_recommendations(self, rows: list[dict[str, Any]], day: date) -> None:
        self.conn.executemany(
            "INSERT OR REPLACE INTO recommendations VALUES (?, ?, ?)",
            [(r["repository"].lower(), day.isoformat(), float(r["score"])) for r in rows],
        )
        self.conn.commit()

    def record_inspirations(self, rows: list[dict[str, Any]]) -> None:
        now = datetime.now(timezone.utc).isoformat()
        for row in rows:
            self.conn.execute(
                """
                INSERT INTO inspirations VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(inspiration_id) DO UPDATE SET
                  last_seen_at=excluded.last_seen_at,
                  status=CASE
                    WHEN inspirations.status IN ('dismissed', 'learned', 'adopted')
                    THEN inspirations.status ELSE excluded.status END
                """,
                (
                    row["inspiration_id"],
                    row["repository"].lower(),
                    row["finding_type"],
                    row["pattern_name"],
                    row["evidence_hash"],
                    row["target_project"],
                    now,
                    now,
                    row.get("status", "shown"),
                ),
            )
        self.conn.commit()

    def inspiration_statuses(self) -> dict[str, str]:
        return {
            row["inspiration_id"]: row["status"]
            for row in self.conn.execute("SELECT inspiration_id, status FROM inspirations")
        }

    def inspiration_recently_seen(
        self, inspiration_id: str, day: date, cooldown_days: int = 90
    ) -> bool:
        row = self.conn.execute(
            "SELECT last_seen_at FROM inspirations WHERE inspiration_id=?",
            (inspiration_id,),
        ).fetchone()
        if not row:
            return False
        # last_seen_at 以 UTC 存，但 radar 整条"日"轴是本地的(self.today=date.today())。
        # 转回本地日历再比，否则 UTC+8 清晨窗口 UTC 日期=本地昨天，会把当天 inspiration
        # 提前一天判"已冷却"藏掉。.astimezone() 对 naive 行按本地解释，对 UTC 行正确换算。
        seen = datetime.fromisoformat(row["last_seen_at"]).astimezone().date()
        return seen < day and seen >= day - timedelta(days=cooldown_days)

    def set_inspiration_status(self, inspiration_id: str, status: str) -> bool:
        cursor = self.conn.execute(
            "UPDATE inspirations SET status=?, last_seen_at=? WHERE inspiration_id=?",
            (status, datetime.now(timezone.utc).isoformat(), inspiration_id),
        )
        self.conn.commit()
        return cursor.rowcount > 0
