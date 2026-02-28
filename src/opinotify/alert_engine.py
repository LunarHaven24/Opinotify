from __future__ import annotations

import asyncio
import time
from collections import defaultdict, deque
from dataclasses import dataclass

from .models import AlertRule, AlertTrigger
from .notifier import AlertNotifier
from .store import SQLiteStore


@dataclass(slots=True)
class PricePoint:
    ts: float
    price: float


@dataclass(frozen=True, slots=True)
class MarketStreamKey:
    market_id: int
    outcome_id: str | None


class AlertEngine:
    def __init__(
        self,
        store: SQLiteStore,
        notifier: AlertNotifier,
        max_timeframe_sec: int,
        history_window_padding_sec: int,
    ) -> None:
        self._store = store
        self._notifier = notifier
        self._max_timeframe_sec = max_timeframe_sec
        self._history_window_sec = max_timeframe_sec + history_window_padding_sec
        self._price_windows: dict[MarketStreamKey, deque[PricePoint]] = defaultdict(deque)
        self._rules_by_market: dict[int | None, list[AlertRule]] = defaultdict(list)
        self._cooldown_state: dict[tuple[int, int, str | None], float] = {}
        self._lock = asyncio.Lock()

    async def refresh_rules(self) -> int:
        rules = await self._store.list_active_rules()
        grouped: dict[int | None, list[AlertRule]] = defaultdict(list)
        for rule in rules:
            grouped[rule.market_id].append(rule)

        async with self._lock:
            self._rules_by_market = grouped

        return len(rules)

    async def process_price(self, market_id: int, outcome_id: str | None, price: float, event_ts: float) -> int:
        stream_key = MarketStreamKey(market_id=market_id, outcome_id=outcome_id)
        async with self._lock:
            points = self._price_windows[stream_key]
            points.append(PricePoint(ts=event_ts, price=price))
            self._prune_old(points, event_ts)

            market_rules = list(self._rules_by_market.get(market_id, []))
            global_rules = list(self._rules_by_market.get(None, []))
            candidate_rules = market_rules + global_rules

        if not candidate_rules:
            return 0

        triggered_count = 0
        for rule in candidate_rules:
            trigger = await self._evaluate_rule(rule, stream_key, price, event_ts)
            if trigger is None:
                continue

            result = await self._notifier.notify(trigger)
            await self._store.insert_alert_event(
                rule_id=trigger.rule_id,
                user_id=trigger.user_id,
                market_id=trigger.market_id,
                outcome_id=trigger.outcome_id,
                price_from=trigger.price_from,
                price_to=trigger.price_to,
                change_pct=trigger.change_pct,
                triggered_at=trigger.event_ts,
                delivered=result.delivered,
                delivery_error=result.error,
            )
            triggered_count += 1

        return triggered_count

    def _prune_old(self, points: deque[PricePoint], now_ts: float) -> None:
        cutoff = now_ts - self._history_window_sec
        while points and points[0].ts < cutoff:
            points.popleft()

    async def _evaluate_rule(
        self,
        rule: AlertRule,
        stream_key: MarketStreamKey,
        current_price: float,
        event_ts: float,
    ) -> AlertTrigger | None:
        if rule.timeframe_sec <= 0 or rule.timeframe_sec > self._max_timeframe_sec:
            return None
        if current_price <= 0:
            return None
        if rule.outcome_id is not None and rule.outcome_id != stream_key.outcome_id:
            return None

        async with self._lock:
            points = self._price_windows.get(stream_key)
            if not points:
                return None
            baseline = self._baseline_price(points, event_ts - rule.timeframe_sec)

        if baseline is None or baseline <= 0:
            return None

        change_pct = ((current_price - baseline) / baseline) * 100.0
        if not self._is_threshold_met(rule, change_pct):
            return None

        cooldown_key = (rule.rule_id, stream_key.market_id, stream_key.outcome_id)
        last_fired = self._cooldown_state.get(cooldown_key)
        if last_fired is not None and (event_ts - last_fired) < rule.cooldown_sec:
            return None

        self._cooldown_state[cooldown_key] = event_ts

        return AlertTrigger(
            rule_id=rule.rule_id,
            user_id=rule.user_id,
            market_id=stream_key.market_id,
            outcome_id=stream_key.outcome_id,
            timeframe_sec=rule.timeframe_sec,
            threshold_pct=rule.threshold_pct,
            direction=rule.direction,
            price_from=baseline,
            price_to=current_price,
            change_pct=change_pct,
            event_ts=event_ts,
        )

    @staticmethod
    def _baseline_price(points: deque[PricePoint], target_ts: float) -> float | None:
        baseline: float | None = None
        for point in points:
            if point.ts <= target_ts:
                baseline = point.price
            else:
                break
        return baseline

    @staticmethod
    def _is_threshold_met(rule: AlertRule, change_pct: float) -> bool:
        threshold = abs(rule.threshold_pct)
        if rule.direction == "both":
            return abs(change_pct) >= threshold
        if rule.direction == "up":
            return change_pct >= threshold
        return change_pct <= -threshold


class AlertRulesReloader:
    def __init__(self, engine: AlertEngine, reload_interval_sec: float) -> None:
        self._engine = engine
        self._reload_interval_sec = reload_interval_sec
        self._stop = asyncio.Event()

    async def run_forever(self) -> None:
        while not self._stop.is_set():
            await self._engine.refresh_rules()
            await asyncio.sleep(self._reload_interval_sec)

    async def stop(self) -> None:
        self._stop.set()
