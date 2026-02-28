from __future__ import annotations

import asyncio
import json
import sqlite3
import time
from pathlib import Path

from .models import AlertRule, MarketSummary, OutcomeSummary, User, UserSettings, validate_direction


class SQLiteStore:
    def __init__(self, path: str) -> None:
        self._path = Path(path)
        self._lock = asyncio.Lock()

    async def initialize(self) -> None:
        await asyncio.to_thread(self._initialize_sync)

    def _initialize_sync(self) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(self._path) as conn:
            conn.executescript(
                """
                PRAGMA journal_mode=WAL;

                CREATE TABLE IF NOT EXISTS users (
                  user_id TEXT PRIMARY KEY,
                  telegram_chat_id TEXT,
                  timezone TEXT NOT NULL DEFAULT 'UTC',
                  created_at REAL NOT NULL,
                  updated_at REAL NOT NULL
                );

                CREATE TABLE IF NOT EXISTS user_settings (
                  user_id TEXT PRIMARY KEY REFERENCES users(user_id) ON DELETE CASCADE,
                  notifications_enabled INTEGER NOT NULL DEFAULT 1,
                  default_timeframe_sec INTEGER NOT NULL DEFAULT 300,
                  default_threshold_pct REAL NOT NULL DEFAULT 5.0,
                  default_direction TEXT NOT NULL DEFAULT 'both',
                  updated_at REAL NOT NULL
                );

                CREATE TABLE IF NOT EXISTS alert_rules (
                  rule_id INTEGER PRIMARY KEY AUTOINCREMENT,
                  user_id TEXT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
                  name TEXT,
                  market_id INTEGER,
                  outcome_id TEXT,
                  timeframe_sec INTEGER NOT NULL,
                  threshold_pct REAL NOT NULL,
                  direction TEXT NOT NULL,
                  cooldown_sec INTEGER NOT NULL DEFAULT 300,
                  is_active INTEGER NOT NULL DEFAULT 1,
                  created_at REAL NOT NULL,
                  updated_at REAL NOT NULL
                );

                CREATE INDEX IF NOT EXISTS idx_alert_rules_active ON alert_rules(is_active);
                CREATE INDEX IF NOT EXISTS idx_alert_rules_market ON alert_rules(market_id);

                CREATE TABLE IF NOT EXISTS alert_events (
                  event_id INTEGER PRIMARY KEY AUTOINCREMENT,
                  rule_id INTEGER NOT NULL REFERENCES alert_rules(rule_id),
                  user_id TEXT NOT NULL,
                  market_id INTEGER NOT NULL,
                  outcome_id TEXT,
                  price_from REAL NOT NULL,
                  price_to REAL NOT NULL,
                  change_pct REAL NOT NULL,
                  triggered_at REAL NOT NULL,
                  delivered INTEGER NOT NULL DEFAULT 0,
                  delivery_error TEXT
                );

                CREATE TABLE IF NOT EXISTS bot_sessions (
                  user_id TEXT PRIMARY KEY REFERENCES users(user_id) ON DELETE CASCADE,
                  state TEXT NOT NULL,
                  payload_json TEXT NOT NULL,
                  expires_at REAL NOT NULL,
                  updated_at REAL NOT NULL
                );

                CREATE TABLE IF NOT EXISTS market_index (
                  market_id INTEGER PRIMARY KEY,
                  title TEXT NOT NULL,
                  slug TEXT,
                  thumbnail_url TEXT,
                  updated_at REAL NOT NULL
                );

                CREATE TABLE IF NOT EXISTS market_outcomes (
                  market_id INTEGER NOT NULL,
                  outcome_id TEXT NOT NULL,
                  outcome_name TEXT NOT NULL,
                  updated_at REAL NOT NULL,
                  PRIMARY KEY (market_id, outcome_id)
                );

                CREATE INDEX IF NOT EXISTS idx_market_index_title ON market_index(title);
                CREATE INDEX IF NOT EXISTS idx_market_outcomes_market ON market_outcomes(market_id);
                """
            )
            self._ensure_schema_migrations(conn)

    @staticmethod
    def _ensure_schema_migrations(conn: sqlite3.Connection) -> None:
        cursor = conn.execute("PRAGMA table_info(alert_rules)")
        columns = {str(row[1]) for row in cursor.fetchall()}
        if "name" not in columns:
            conn.execute("ALTER TABLE alert_rules ADD COLUMN name TEXT")
        if "outcome_id" not in columns:
            conn.execute("ALTER TABLE alert_rules ADD COLUMN outcome_id TEXT")

        cursor = conn.execute("PRAGMA table_info(alert_events)")
        event_columns = {str(row[1]) for row in cursor.fetchall()}
        if "outcome_id" not in event_columns:
            conn.execute("ALTER TABLE alert_events ADD COLUMN outcome_id TEXT")

        cursor = conn.execute("PRAGMA table_info(market_index)")
        market_columns = {str(row[1]) for row in cursor.fetchall()}
        if "slug" not in market_columns:
            conn.execute("ALTER TABLE market_index ADD COLUMN slug TEXT")
        if "thumbnail_url" not in market_columns:
            conn.execute("ALTER TABLE market_index ADD COLUMN thumbnail_url TEXT")

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS market_outcomes (
              market_id INTEGER NOT NULL,
              outcome_id TEXT NOT NULL,
              outcome_name TEXT NOT NULL,
              updated_at REAL NOT NULL,
              PRIMARY KEY (market_id, outcome_id)
            )
            """
        )
        conn.execute("CREATE INDEX IF NOT EXISTS idx_market_outcomes_market ON market_outcomes(market_id)")

        cursor = conn.execute("PRAGMA table_info(market_outcomes)")
        outcome_columns = {str(row[1]) for row in cursor.fetchall()}
        if "outcome_name" not in outcome_columns:
            conn.execute("ALTER TABLE market_outcomes ADD COLUMN outcome_name TEXT")
        if "updated_at" not in outcome_columns:
            conn.execute("ALTER TABLE market_outcomes ADD COLUMN updated_at REAL")

    async def upsert_user(self, user: User) -> None:
        async with self._lock:
            await asyncio.to_thread(self._upsert_user_sync, user)

    def _upsert_user_sync(self, user: User) -> None:
        now = time.time()
        with sqlite3.connect(self._path) as conn:
            conn.execute(
                """
                INSERT INTO users (user_id, telegram_chat_id, timezone, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(user_id) DO UPDATE SET
                  telegram_chat_id=excluded.telegram_chat_id,
                  timezone=excluded.timezone,
                  updated_at=excluded.updated_at
                """,
                (user.user_id, user.telegram_chat_id, user.timezone, now, now),
            )

            conn.execute(
                """
                INSERT INTO user_settings (
                  user_id,
                  notifications_enabled,
                  default_timeframe_sec,
                  default_threshold_pct,
                  default_direction,
                  updated_at
                ) VALUES (?, 1, 300, 5.0, 'both', ?)
                ON CONFLICT(user_id) DO NOTHING
                """,
                (user.user_id, now),
            )

    async def set_user_settings(
        self,
        user_id: str,
        notifications_enabled: bool,
        default_timeframe_sec: int,
        default_threshold_pct: float,
        default_direction: str,
    ) -> None:
        direction = validate_direction(default_direction)
        async with self._lock:
            await asyncio.to_thread(
                self._set_user_settings_sync,
                user_id,
                notifications_enabled,
                default_timeframe_sec,
                default_threshold_pct,
                direction,
            )

    def _set_user_settings_sync(
        self,
        user_id: str,
        notifications_enabled: bool,
        default_timeframe_sec: int,
        default_threshold_pct: float,
        default_direction: str,
    ) -> None:
        now = time.time()
        with sqlite3.connect(self._path) as conn:
            conn.execute(
                """
                UPDATE user_settings
                SET notifications_enabled=?,
                    default_timeframe_sec=?,
                    default_threshold_pct=?,
                    default_direction=?,
                    updated_at=?
                WHERE user_id=?
                """,
                (
                    1 if notifications_enabled else 0,
                    default_timeframe_sec,
                    default_threshold_pct,
                    default_direction,
                    now,
                    user_id,
                ),
            )

    async def get_user_settings(self, user_id: str) -> UserSettings | None:
        row = await asyncio.to_thread(self._get_user_settings_sync, user_id)
        if row is None:
            return None
        return UserSettings(
            user_id=row[0],
            notifications_enabled=bool(row[1]),
            default_timeframe_sec=int(row[2]),
            default_threshold_pct=float(row[3]),
            default_direction=validate_direction(str(row[4])),
        )

    def _get_user_settings_sync(self, user_id: str) -> tuple | None:
        with sqlite3.connect(self._path) as conn:
            cursor = conn.execute(
                """
                SELECT user_id, notifications_enabled, default_timeframe_sec,
                       default_threshold_pct, default_direction
                FROM user_settings
                WHERE user_id=?
                """,
                (user_id,),
            )
            return cursor.fetchone()

    async def add_rule(
        self,
        user_id: str,
        market_id: int | None,
        outcome_id: str | None,
        timeframe_sec: int,
        threshold_pct: float,
        direction: str,
        cooldown_sec: int,
        name: str | None = None,
        is_active: bool = True,
    ) -> int:
        normalized_direction = validate_direction(direction)
        async with self._lock:
            return await asyncio.to_thread(
                self._add_rule_sync,
                user_id,
                market_id,
                outcome_id,
                timeframe_sec,
                threshold_pct,
                normalized_direction,
                cooldown_sec,
                name,
                is_active,
            )

    def _add_rule_sync(
        self,
        user_id: str,
        market_id: int | None,
        outcome_id: str | None,
        timeframe_sec: int,
        threshold_pct: float,
        direction: str,
        cooldown_sec: int,
        name: str | None,
        is_active: bool,
    ) -> int:
        now = time.time()
        with sqlite3.connect(self._path) as conn:
            cursor = conn.execute(
                """
                INSERT INTO alert_rules (
                  user_id, name, market_id, outcome_id, timeframe_sec, threshold_pct,
                  direction, cooldown_sec, is_active, created_at, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    user_id,
                    name,
                    market_id,
                    outcome_id,
                    timeframe_sec,
                    threshold_pct,
                    direction,
                    cooldown_sec,
                    1 if is_active else 0,
                    now,
                    now,
                ),
            )
            return int(cursor.lastrowid)

    async def list_active_rules(self) -> list[AlertRule]:
        rows = await asyncio.to_thread(self._list_active_rules_sync)
        return [self._row_to_alert_rule(row) for row in rows]

    def _list_active_rules_sync(self) -> list[tuple]:
        with sqlite3.connect(self._path) as conn:
            cursor = conn.execute(
                """
                SELECT ar.rule_id, ar.user_id, ar.market_id, ar.outcome_id, ar.timeframe_sec,
                       ar.threshold_pct, ar.direction, ar.cooldown_sec, ar.is_active, ar.name
                FROM alert_rules ar
                WHERE ar.is_active=1
                """
            )
            return list(cursor.fetchall())

    async def list_rules_for_user(self, user_id: str) -> list[AlertRule]:
        rows = await asyncio.to_thread(self._list_rules_for_user_sync, user_id)
        return [self._row_to_alert_rule(row) for row in rows]

    async def get_rule_for_user(self, user_id: str, rule_id: int) -> AlertRule | None:
        row = await asyncio.to_thread(self._get_rule_for_user_sync, user_id, rule_id)
        if row is None:
            return None
        return self._row_to_alert_rule(row)

    def _list_rules_for_user_sync(self, user_id: str) -> list[tuple]:
        with sqlite3.connect(self._path) as conn:
            cursor = conn.execute(
                """
                SELECT rule_id, user_id, market_id, outcome_id, timeframe_sec, threshold_pct,
                       direction, cooldown_sec, is_active, name
                FROM alert_rules
                WHERE user_id=?
                ORDER BY rule_id ASC
                """,
                (user_id,),
            )
            return list(cursor.fetchall())

    def _get_rule_for_user_sync(self, user_id: str, rule_id: int) -> tuple | None:
        with sqlite3.connect(self._path) as conn:
            cursor = conn.execute(
                """
                SELECT rule_id, user_id, market_id, outcome_id, timeframe_sec, threshold_pct,
                       direction, cooldown_sec, is_active, name
                FROM alert_rules
                WHERE user_id=? AND rule_id=?
                """,
                (user_id, rule_id),
            )
            return cursor.fetchone()

    @staticmethod
    def _row_to_alert_rule(row: tuple) -> AlertRule:
        return AlertRule(
            rule_id=int(row[0]),
            user_id=str(row[1]),
            market_id=int(row[2]) if row[2] is not None else None,
            outcome_id=str(row[3]) if row[3] is not None else None,
            timeframe_sec=int(row[4]),
            threshold_pct=float(row[5]),
            direction=validate_direction(str(row[6])),
            cooldown_sec=int(row[7]),
            is_active=bool(row[8]),
            name=str(row[9]) if row[9] is not None else None,
        )

    async def set_rule_active(self, rule_id: int, is_active: bool) -> None:
        async with self._lock:
            await asyncio.to_thread(self._set_rule_active_sync, rule_id, is_active)

    def _set_rule_active_sync(self, rule_id: int, is_active: bool) -> None:
        now = time.time()
        with sqlite3.connect(self._path) as conn:
            conn.execute(
                "UPDATE alert_rules SET is_active=?, updated_at=? WHERE rule_id=?",
                (1 if is_active else 0, now, rule_id),
            )

    async def set_rule_name(self, rule_id: int, name: str | None) -> None:
        async with self._lock:
            await asyncio.to_thread(self._set_rule_name_sync, rule_id, name)

    def _set_rule_name_sync(self, rule_id: int, name: str | None) -> None:
        now = time.time()
        with sqlite3.connect(self._path) as conn:
            conn.execute(
                "UPDATE alert_rules SET name=?, updated_at=? WHERE rule_id=?",
                (name, now, rule_id),
            )

    async def delete_rule(self, rule_id: int) -> None:
        async with self._lock:
            await asyncio.to_thread(self._delete_rule_sync, rule_id)

    def _delete_rule_sync(self, rule_id: int) -> None:
        with sqlite3.connect(self._path) as conn:
            conn.execute("DELETE FROM alert_rules WHERE rule_id=?", (rule_id,))

    async def update_rule(
        self,
        rule_id: int,
        market_id: int | None,
        outcome_id: str | None,
        timeframe_sec: int,
        threshold_pct: float,
        direction: str,
        cooldown_sec: int,
        is_active: bool,
    ) -> None:
        normalized_direction = validate_direction(direction)
        async with self._lock:
            await asyncio.to_thread(
                self._update_rule_sync,
                rule_id,
                market_id,
                outcome_id,
                timeframe_sec,
                threshold_pct,
                normalized_direction,
                cooldown_sec,
                is_active,
            )

    def _update_rule_sync(
        self,
        rule_id: int,
        market_id: int | None,
        outcome_id: str | None,
        timeframe_sec: int,
        threshold_pct: float,
        direction: str,
        cooldown_sec: int,
        is_active: bool,
    ) -> None:
        now = time.time()
        with sqlite3.connect(self._path) as conn:
            conn.execute(
                """
                UPDATE alert_rules
                SET market_id=?, outcome_id=?, timeframe_sec=?, threshold_pct=?, direction=?,
                    cooldown_sec=?, is_active=?, updated_at=?
                WHERE rule_id=?
                """,
                (
                    market_id,
                    outcome_id,
                    timeframe_sec,
                    threshold_pct,
                    direction,
                    cooldown_sec,
                    1 if is_active else 0,
                    now,
                    rule_id,
                ),
            )

    async def set_bot_session(
        self,
        user_id: str,
        state: str,
        payload: dict,
        ttl_sec: int = 600,
    ) -> None:
        async with self._lock:
            await asyncio.to_thread(self._set_bot_session_sync, user_id, state, payload, ttl_sec)

    def _set_bot_session_sync(self, user_id: str, state: str, payload: dict, ttl_sec: int) -> None:
        now = time.time()
        expires_at = now + max(60, int(ttl_sec))
        payload_json = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
        with sqlite3.connect(self._path) as conn:
            conn.execute(
                """
                INSERT INTO bot_sessions (user_id, state, payload_json, expires_at, updated_at)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(user_id) DO UPDATE SET
                  state=excluded.state,
                  payload_json=excluded.payload_json,
                  expires_at=excluded.expires_at,
                  updated_at=excluded.updated_at
                """,
                (user_id, state, payload_json, expires_at, now),
            )

    async def get_bot_session(self, user_id: str) -> tuple[str, dict] | None:
        row = await asyncio.to_thread(self._get_bot_session_sync, user_id)
        if row is None:
            return None
        state = str(row[0])
        payload_raw = row[1]
        try:
            payload = json.loads(payload_raw) if isinstance(payload_raw, str) else {}
        except json.JSONDecodeError:
            payload = {}
        if not isinstance(payload, dict):
            payload = {}
        return state, payload

    def _get_bot_session_sync(self, user_id: str) -> tuple | None:
        now = time.time()
        with sqlite3.connect(self._path) as conn:
            cursor = conn.execute(
                """
                SELECT state, payload_json
                FROM bot_sessions
                WHERE user_id=? AND expires_at>?
                """,
                (user_id, now),
            )
            return cursor.fetchone()

    async def clear_bot_session(self, user_id: str) -> None:
        async with self._lock:
            await asyncio.to_thread(self._clear_bot_session_sync, user_id)

    def _clear_bot_session_sync(self, user_id: str) -> None:
        with sqlite3.connect(self._path) as conn:
            conn.execute("DELETE FROM bot_sessions WHERE user_id=?", (user_id,))

    async def upsert_market_index(self, markets: list[MarketSummary]) -> int:
        if not markets:
            return 0
        async with self._lock:
            return await asyncio.to_thread(self._upsert_market_index_sync, markets)

    def _upsert_market_index_sync(self, markets: list[MarketSummary]) -> int:
        now = time.time()
        rows = [(item.market_id, item.title, item.slug, item.thumbnail_url, now) for item in markets]
        with sqlite3.connect(self._path) as conn:
            conn.executemany(
                """
                INSERT INTO market_index (market_id, title, slug, thumbnail_url, updated_at)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(market_id) DO UPDATE SET
                  title=excluded.title,
                  slug=excluded.slug,
                  thumbnail_url=excluded.thumbnail_url,
                  updated_at=excluded.updated_at
                """,
                rows,
            )
        return len(rows)

    async def upsert_market_outcomes(self, outcomes: list[OutcomeSummary]) -> int:
        if not outcomes:
            return 0
        async with self._lock:
            return await asyncio.to_thread(self._upsert_market_outcomes_sync, outcomes)

    def _upsert_market_outcomes_sync(self, outcomes: list[OutcomeSummary]) -> int:
        now = time.time()
        deduped: dict[tuple[int, str], str] = {}
        for item in outcomes:
            outcome_id = item.outcome_id.strip()
            outcome_name = item.name.strip()
            if item.market_id <= 0 or not outcome_id or not outcome_name:
                continue
            deduped[(item.market_id, outcome_id)] = outcome_name
        if not deduped:
            return 0

        rows = [(market_id, outcome_id, outcome_name, now) for (market_id, outcome_id), outcome_name in deduped.items()]
        with sqlite3.connect(self._path) as conn:
            conn.executemany(
                """
                INSERT INTO market_outcomes (market_id, outcome_id, outcome_name, updated_at)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(market_id, outcome_id) DO UPDATE SET
                  outcome_name=excluded.outcome_name,
                  updated_at=excluded.updated_at
                """,
                rows,
            )
        return len(rows)

    async def search_market_index(
        self,
        query: str,
        limit: int = 10,
        offset: int = 0,
    ) -> list[MarketSummary]:
        query = query.strip().lower()
        if not query:
            return []
        rows = await asyncio.to_thread(self._search_market_index_sync, query, limit, offset)
        return [
            MarketSummary(
                market_id=int(row[0]),
                title=str(row[1]),
                slug=str(row[2]) if row[2] is not None else None,
                thumbnail_url=str(row[3]) if row[3] is not None else None,
            )
            for row in rows
        ]

    def _search_market_index_sync(self, query: str, limit: int, offset: int) -> list[tuple]:
        wildcard = f"%{query}%"
        safe_limit = max(1, int(limit))
        safe_offset = max(0, int(offset))
        with sqlite3.connect(self._path) as conn:
            cursor = conn.execute(
                """
                SELECT market_id, title, slug, thumbnail_url
                FROM market_index
                WHERE lower(title) LIKE ?
                   OR lower(COALESCE(slug, '')) LIKE ?
                   OR CAST(market_id AS TEXT) = ?
                ORDER BY
                  CASE WHEN CAST(market_id AS TEXT) = ? THEN 0 ELSE 1 END,
                  updated_at DESC
                LIMIT ? OFFSET ?
                """,
                (wildcard, wildcard, query, query, safe_limit, safe_offset),
            )
            return list(cursor.fetchall())

    async def list_market_index(self, limit: int = 10, offset: int = 0) -> list[MarketSummary]:
        rows = await asyncio.to_thread(self._list_market_index_sync, limit, offset)
        return [
            MarketSummary(
                market_id=int(row[0]),
                title=str(row[1]),
                slug=str(row[2]) if row[2] is not None else None,
                thumbnail_url=str(row[3]) if row[3] is not None else None,
            )
            for row in rows
        ]

    def _list_market_index_sync(self, limit: int, offset: int) -> list[tuple]:
        safe_limit = max(1, int(limit))
        safe_offset = max(0, int(offset))
        with sqlite3.connect(self._path) as conn:
            cursor = conn.execute(
                """
                SELECT market_id, title, slug, thumbnail_url
                FROM market_index
                ORDER BY updated_at DESC, market_id ASC
                LIMIT ? OFFSET ?
                """,
                (safe_limit, safe_offset),
            )
            return list(cursor.fetchall())

    async def get_market_titles(self, market_ids: list[int]) -> dict[int, str]:
        normalized = sorted({int(market_id) for market_id in market_ids if int(market_id) > 0})
        if not normalized:
            return {}
        rows = await asyncio.to_thread(self._get_market_titles_sync, normalized)
        return {int(row[0]): str(row[1]) for row in rows}

    async def get_market_summaries(self, market_ids: list[int]) -> dict[int, MarketSummary]:
        normalized = sorted({int(market_id) for market_id in market_ids if int(market_id) > 0})
        if not normalized:
            return {}
        rows = await asyncio.to_thread(self._get_market_summaries_sync, normalized)
        return {
            int(row[0]): MarketSummary(
                market_id=int(row[0]),
                title=str(row[1]),
                slug=str(row[2]) if row[2] is not None else None,
                thumbnail_url=str(row[3]) if row[3] is not None else None,
            )
            for row in rows
        }

    def _get_market_titles_sync(self, market_ids: list[int]) -> list[tuple]:
        placeholders = ",".join("?" for _ in market_ids)
        with sqlite3.connect(self._path) as conn:
            cursor = conn.execute(
                f"""
                SELECT market_id, title
                FROM market_index
                WHERE market_id IN ({placeholders})
                """,
                tuple(market_ids),
            )
            return list(cursor.fetchall())

    async def get_market_outcome_name(self, market_id: int, outcome_id: str) -> str | None:
        token = outcome_id.strip()
        if market_id <= 0 or not token:
            return None
        row = await asyncio.to_thread(self._get_market_outcome_name_sync, market_id, token)
        if row is None:
            return None
        return str(row[0])

    def _get_market_outcome_name_sync(self, market_id: int, outcome_id: str) -> tuple | None:
        with sqlite3.connect(self._path) as conn:
            cursor = conn.execute(
                """
                SELECT outcome_name
                FROM market_outcomes
                WHERE market_id=? AND outcome_id=?
                """,
                (market_id, outcome_id),
            )
            return cursor.fetchone()

    async def list_market_outcomes(self, market_id: int, limit: int = 32) -> list[OutcomeSummary]:
        if market_id <= 0:
            return []
        rows = await asyncio.to_thread(self._list_market_outcomes_sync, int(market_id), max(1, int(limit)))
        return [
            OutcomeSummary(
                market_id=int(row[0]),
                outcome_id=str(row[1]),
                name=str(row[2]),
            )
            for row in rows
        ]

    def _list_market_outcomes_sync(self, market_id: int, limit: int) -> list[tuple]:
        with sqlite3.connect(self._path) as conn:
            cursor = conn.execute(
                """
                SELECT market_id, outcome_id, outcome_name
                FROM market_outcomes
                WHERE market_id=?
                ORDER BY outcome_name COLLATE NOCASE ASC
                LIMIT ?
                """,
                (market_id, limit),
            )
            return list(cursor.fetchall())

    async def get_market_outcome_names(
        self,
        pairs: list[tuple[int, str]],
    ) -> dict[tuple[int, str], str]:
        unique_pairs: set[tuple[int, str]] = set()
        for market_id_raw, outcome_id_raw in pairs:
            try:
                market_id = int(market_id_raw)
            except (TypeError, ValueError):
                continue
            if market_id <= 0:
                continue
            outcome_id = str(outcome_id_raw).strip() if outcome_id_raw is not None else ""
            if not outcome_id:
                continue
            unique_pairs.add((market_id, outcome_id))
        normalized = sorted(unique_pairs)
        if not normalized:
            return {}
        rows = await asyncio.to_thread(self._get_market_outcome_names_sync, normalized)
        return {(int(row[0]), str(row[1])): str(row[2]) for row in rows}

    def _get_market_outcome_names_sync(self, pairs: list[tuple[int, str]]) -> list[tuple]:
        where_parts = ["(market_id=? AND outcome_id=?)" for _ in pairs]
        params: list[str | int] = []
        for market_id, outcome_id in pairs:
            params.extend([market_id, outcome_id])
        where_clause = " OR ".join(where_parts)
        query = (
            "SELECT market_id, outcome_id, outcome_name "
            "FROM market_outcomes "
            f"WHERE {where_clause}"
        )
        with sqlite3.connect(self._path) as conn:
            cursor = conn.execute(query, tuple(params))
            return list(cursor.fetchall())

    def _get_market_summaries_sync(self, market_ids: list[int]) -> list[tuple]:
        placeholders = ",".join("?" for _ in market_ids)
        with sqlite3.connect(self._path) as conn:
            cursor = conn.execute(
                f"""
                SELECT market_id, title, slug, thumbnail_url
                FROM market_index
                WHERE market_id IN ({placeholders})
                """,
                tuple(market_ids),
            )
            return list(cursor.fetchall())

    async def insert_alert_event(
        self,
        rule_id: int,
        user_id: str,
        market_id: int,
        outcome_id: str | None,
        price_from: float,
        price_to: float,
        change_pct: float,
        triggered_at: float,
        delivered: bool,
        delivery_error: str | None,
    ) -> None:
        async with self._lock:
            await asyncio.to_thread(
                self._insert_alert_event_sync,
                rule_id,
                user_id,
                market_id,
                outcome_id,
                price_from,
                price_to,
                change_pct,
                triggered_at,
                delivered,
                delivery_error,
            )

    def _insert_alert_event_sync(
        self,
        rule_id: int,
        user_id: str,
        market_id: int,
        outcome_id: str | None,
        price_from: float,
        price_to: float,
        change_pct: float,
        triggered_at: float,
        delivered: bool,
        delivery_error: str | None,
    ) -> None:
        with sqlite3.connect(self._path) as conn:
            conn.execute(
                """
                INSERT INTO alert_events (
                  rule_id, user_id, market_id, outcome_id,
                  price_from, price_to, change_pct,
                  triggered_at, delivered, delivery_error
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    rule_id,
                    user_id,
                    market_id,
                    outcome_id,
                    price_from,
                    price_to,
                    change_pct,
                    triggered_at,
                    1 if delivered else 0,
                    delivery_error,
                ),
            )
