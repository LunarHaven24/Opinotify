from __future__ import annotations

import asyncio
import time
from dataclasses import dataclass, field
from typing import Any

from .parsing import extract_price_with_outcome, extract_stream_market_id


@dataclass(slots=True)
class MarketRuntime:
    last_price: float | None = None
    last_outcome_id: str | None = None
    last_event_at: float | None = None
    last_payload: dict[str, Any] | None = None
    event_count: int = 0


@dataclass(slots=True)
class AppliedMarketEvent:
    market_id: int
    price: float | None
    outcome_id: str | None
    event_ts: float


@dataclass(slots=True)
class RuntimeState:
    known_markets: set[int] = field(default_factory=set)
    market_data: dict[int, MarketRuntime] = field(default_factory=dict)
    total_events: int = 0
    _lock: asyncio.Lock = field(default_factory=asyncio.Lock)

    async def set_known_markets(self, market_ids: set[int]) -> tuple[int, int]:
        async with self._lock:
            next_ids = set(market_ids)
            added = len(next_ids - self.known_markets)
            removed = len(self.known_markets - next_ids)
            self.known_markets = next_ids
            return added, removed

    async def apply_ws_event(self, payload: dict[str, Any]) -> AppliedMarketEvent | None:
        market_id = extract_stream_market_id(payload)
        if market_id is None:
            return None

        price, outcome_id = extract_price_with_outcome(payload)
        now = time.time()

        async with self._lock:
            runtime = self.market_data.setdefault(market_id, MarketRuntime())
            runtime.last_price = price if price is not None else runtime.last_price
            runtime.last_outcome_id = outcome_id if price is not None else runtime.last_outcome_id
            runtime.last_event_at = now
            runtime.last_payload = payload
            runtime.event_count += 1
            self.total_events += 1

        return AppliedMarketEvent(market_id=market_id, price=price, outcome_id=outcome_id, event_ts=now)

    async def snapshot(self) -> dict[str, Any]:
        async with self._lock:
            prices_seen = sum(1 for item in self.market_data.values() if item.last_price is not None)
            return {
                "known_markets": len(self.known_markets),
                "markets_with_events": len(self.market_data),
                "markets_with_prices": prices_seen,
                "total_events": self.total_events,
            }
