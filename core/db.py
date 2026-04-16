import time

import aiosqlite

from core.interfaces import ThresholdConfig

SCHEMA = """
CREATE TABLE IF NOT EXISTS thresholds (
    metric  TEXT    PRIMARY KEY,
    value   REAL    NOT NULL,
    enabled INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS settings (
    key   TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS alert_history (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    metric       TEXT    NOT NULL,
    value        REAL    NOT NULL,
    threshold    REAL    NOT NULL,
    fired_at     REAL    NOT NULL,
    recovered_at REAL
);
"""


class DB:
    def __init__(self, path: str) -> None:
        self.path = path

    async def init(self) -> None:
        async with aiosqlite.connect(self.path) as conn:
            await conn.executescript(SCHEMA)
            await conn.commit()

    async def get_threshold(self, metric: str) -> float | None:
        async with aiosqlite.connect(self.path) as conn:
            async with conn.execute(
                "SELECT value FROM thresholds WHERE metric = ? AND enabled = 1", (metric,)
            ) as cur:
                row = await cur.fetchone()
                return float(row[0]) if row else None

    async def set_threshold(self, metric: str, value: float, enabled: bool = True) -> None:
        async with aiosqlite.connect(self.path) as conn:
            await conn.execute(
                "INSERT INTO thresholds (metric, value, enabled) VALUES (?, ?, ?) "
                "ON CONFLICT(metric) DO UPDATE SET value = excluded.value, enabled = excluded.enabled",
                (metric, value, int(enabled)),
            )
            await conn.commit()

    async def toggle_threshold(self, metric: str) -> bool:
        async with aiosqlite.connect(self.path) as conn:
            async with conn.execute(
                "SELECT enabled FROM thresholds WHERE metric = ?", (metric,)
            ) as cur:
                row = await cur.fetchone()
                new_state = 0 if (row and row[0]) else 1
            await conn.execute(
                "UPDATE thresholds SET enabled = ? WHERE metric = ?", (new_state, metric)
            )
            await conn.commit()
            return bool(new_state)

    async def get_all_thresholds(self) -> dict[str, ThresholdConfig]:
        async with aiosqlite.connect(self.path) as conn:
            async with conn.execute("SELECT metric, value, enabled FROM thresholds") as cur:
                rows = await cur.fetchall()
        return {r[0]: ThresholdConfig(metric=r[0], value=r[1], enabled=bool(r[2])) for r in rows}

    async def get_setting(self, key: str) -> str | None:
        async with aiosqlite.connect(self.path) as conn:
            async with conn.execute("SELECT value FROM settings WHERE key = ?", (key,)) as cur:
                row = await cur.fetchone()
                return row[0] if row else None

    async def set_setting(self, key: str, value: str) -> None:
        async with aiosqlite.connect(self.path) as conn:
            await conn.execute(
                "INSERT INTO settings (key, value) VALUES (?, ?) "
                "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                (key, value),
            )
            await conn.commit()

    async def record_alert(self, metric: str, value: float, threshold: float, fired_at: float) -> int:
        async with aiosqlite.connect(self.path) as conn:
            async with conn.execute(
                "INSERT INTO alert_history (metric, value, threshold, fired_at) VALUES (?, ?, ?, ?)",
                (metric, value, threshold, fired_at),
            ) as cur:
                row_id = cur.lastrowid
            await conn.commit()
            return row_id  # type: ignore[return-value]  # aiosqlite возвращает Optional[int]

    async def record_recovery(self, alert_id: int, recovered_at: float) -> None:
        async with aiosqlite.connect(self.path) as conn:
            await conn.execute(
                "UPDATE alert_history SET recovered_at = ? WHERE id = ?", (recovered_at, alert_id)
            )
            await conn.commit()

    async def prune_history(self, keep_days: int = 7) -> int:
        cutoff = time.time() - keep_days * 86400
        async with aiosqlite.connect(self.path) as conn:
            async with conn.execute(
                "DELETE FROM alert_history WHERE fired_at < ? AND recovered_at IS NOT NULL",
                (cutoff,),
            ) as cur:
                deleted = cur.rowcount
            await conn.commit()
        return deleted
