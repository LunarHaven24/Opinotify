from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

Direction = Literal["up", "down", "both"]


@dataclass(slots=True)
class User:
    user_id: str
    telegram_chat_id: str | None = None
    timezone: str = "UTC"


@dataclass(slots=True)
class UserSettings:
    user_id: str
    notifications_enabled: bool = True
    default_timeframe_sec: int = 300
    default_threshold_pct: float = 5.0
    default_direction: Direction = "both"


@dataclass(slots=True)
class AlertRule:
    rule_id: int
    user_id: str
    market_id: int | None
    outcome_id: str | None
    timeframe_sec: int
    threshold_pct: float
    direction: Direction
    cooldown_sec: int
    is_active: bool
    name: str | None = None


@dataclass(slots=True)
class AlertTrigger:
    rule_id: int
    user_id: str
    market_id: int
    outcome_id: str | None
    timeframe_sec: int
    threshold_pct: float
    direction: Direction
    price_from: float
    price_to: float
    change_pct: float
    event_ts: float


@dataclass(slots=True)
class MarketSummary:
    market_id: int
    title: str
    slug: str | None = None
    thumbnail_url: str | None = None


@dataclass(slots=True)
class OutcomeSummary:
    market_id: int
    outcome_id: str
    name: str


@dataclass(slots=True)
class TokenPriceUpdate:
    market_id: int
    outcome_id: str | None
    price: float
    event_ts: float | None = None


def validate_direction(direction: str) -> Direction:
    normalized = direction.strip().lower()
    if normalized not in {"up", "down", "both"}:
        raise ValueError(f"direction must be one of up/down/both, got {direction!r}")
    return normalized  # type: ignore[return-value]
