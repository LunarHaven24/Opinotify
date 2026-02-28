from __future__ import annotations

import asyncio
import json
import logging
from dataclasses import dataclass
from typing import Protocol
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from .models import AlertTrigger, MarketSummary
from .store import SQLiteStore

logger = logging.getLogger(__name__)


@dataclass(slots=True)
class NotificationResult:
    delivered: bool
    error: str | None = None


class AlertNotifier(Protocol):
    async def notify(self, trigger: AlertTrigger) -> NotificationResult:
        pass


class LogNotifier:
    async def notify(self, trigger: AlertTrigger) -> NotificationResult:
        outcome_part = trigger.outcome_id if trigger.outcome_id is not None else "any"
        logger.info(
            "ALERT user=%s rule=%s market=%s outcome=%s change=%.4f%% timeframe=%ss price_from=%.6f price_to=%.6f",
            trigger.user_id,
            trigger.rule_id,
            trigger.market_id,
            outcome_part,
            trigger.change_pct,
            trigger.timeframe_sec,
            trigger.price_from,
            trigger.price_to,
        )
        return NotificationResult(delivered=True)


class TelegramNotifier:
    def __init__(
        self,
        bot_token: str,
        api_base: str = "https://api.telegram.org",
        store: SQLiteStore | None = None,
        market_web_base_url: str = "https://app.opinion.trade/market",
    ) -> None:
        self._bot_token = bot_token
        self._api_base = api_base.rstrip("/")
        self._store = store
        self._market_web_base_url = market_web_base_url.rstrip("/")
        self._market_cache: dict[int, MarketSummary] = {}
        self._outcome_cache: dict[tuple[int, str], str] = {}

    async def notify(self, trigger: AlertTrigger) -> NotificationResult:
        # `user_id` is expected to be Telegram chat_id in this basic integration.
        chat_id = trigger.user_id
        market_summary = await self._resolve_market_summary(trigger.market_id)
        market_title = market_summary.title
        market_url = self._build_market_url(trigger.market_id, market_summary.slug)
        timeframe_text = self._format_timeframe(trigger.timeframe_sec)
        move_icon = "📈" if trigger.change_pct > 0 else "📉" if trigger.change_pct < 0 else "📊"
        outcome_line = ""
        if trigger.outcome_id is not None:
            outcome_label = await self._resolve_outcome_label(trigger.market_id, trigger.outcome_id)
            if outcome_label and outcome_label != trigger.outcome_id:
                outcome_line = f"Outcome: {outcome_label} ({trigger.outcome_id})\n"
            else:
                outcome_line = f"Outcome: {trigger.outcome_id}\n"
        text = (
            "🚨 Alert Triggered\n"
            f"{market_title}\n"
            f"{outcome_line}"
            f"{move_icon} {trigger.change_pct:+.2f}% in {timeframe_text}\n"
            f"Price: {self._format_price(trigger.price_from)} -> {self._format_price(trigger.price_to)}\n"
            f"Rule: #{trigger.rule_id} | >= {trigger.threshold_pct:g}% | {self._direction_label(trigger.direction)}\n"
            f"Open market: {market_url}"
        )

        try:
            await asyncio.to_thread(self._send_sync, chat_id, text, market_url)
            return NotificationResult(delivered=True)
        except Exception as exc:
            return NotificationResult(delivered=False, error=str(exc))

    def _send_sync(self, chat_id: str, text: str, market_url: str) -> None:
        reply_markup = {
            "inline_keyboard": [
                [
                    {
                        "text": "🔗 Open market",
                        "url": market_url,
                    }
                ]
            ]
        }
        query = urlencode(
            {
                "chat_id": chat_id,
                "text": text,
                "disable_web_page_preview": "true",
                "reply_markup": json.dumps(reply_markup, ensure_ascii=False),
            }
        )
        url = f"{self._api_base}/bot{self._bot_token}/sendMessage?{query}"
        request = Request(url, method="GET")
        with urlopen(request, timeout=20) as response:
            payload = json.loads(response.read().decode("utf-8"))
            if not payload.get("ok"):
                raise RuntimeError(f"telegram sendMessage failed: {payload!r}")

    async def _resolve_market_summary(self, market_id: int) -> MarketSummary:
        cached = self._market_cache.get(market_id)
        if cached:
            return cached
        if self._store is None:
            return MarketSummary(market_id=market_id, title=f"Market #{market_id}", slug=None)
        try:
            market_map = await self._store.get_market_summaries([market_id])
            summary = market_map.get(market_id)
            if summary is not None:
                self._market_cache[market_id] = summary
                return summary
        except Exception:
            logger.exception("Failed to resolve market summary for alert market_id=%s", market_id)
        return MarketSummary(market_id=market_id, title=f"Market #{market_id}", slug=None)

    def _build_market_url(self, market_id: int, slug: str | None = None) -> str:
        if slug:
            normalized = slug.strip()
            if normalized.startswith("http://") or normalized.startswith("https://"):
                return normalized
            normalized = normalized.lstrip("/")
            if normalized.startswith("market/"):
                normalized = normalized[len("market/") :]
            normalized = normalized.strip("/")
            if normalized:
                return f"{self._market_web_base_url}/{normalized}"
        return f"{self._market_web_base_url}/{market_id}"

    async def _resolve_outcome_label(self, market_id: int, outcome_id: str) -> str | None:
        key = (market_id, outcome_id)
        cached = self._outcome_cache.get(key)
        if cached:
            return cached
        if self._store is None:
            return None
        try:
            label = await self._store.get_market_outcome_name(market_id, outcome_id)
            if label is not None:
                self._outcome_cache[key] = label
            return label
        except Exception:
            logger.exception(
                "Failed to resolve outcome label market_id=%s outcome_id=%s",
                market_id,
                outcome_id,
            )
            return None

    @staticmethod
    def _format_timeframe(seconds: int) -> str:
        minutes = seconds / 60
        if seconds % 60 == 0:
            return f"{int(minutes)}m"
        return f"{minutes:.1f}m"

    @staticmethod
    def _format_price(value: float) -> str:
        return f"{value:.6f}".rstrip("0").rstrip(".")

    @staticmethod
    def _direction_label(direction: str) -> str:
        mapping = {
            "up": "UP",
            "down": "DOWN",
            "both": "BOTH",
        }
        return mapping.get(direction, direction.upper())


class MultiNotifier:
    def __init__(self, notifiers: list[AlertNotifier]) -> None:
        self._notifiers = notifiers

    async def notify(self, trigger: AlertTrigger) -> NotificationResult:
        if not self._notifiers:
            return NotificationResult(delivered=False, error="no notifiers configured")

        errors: list[str] = []
        delivered = False
        for notifier in self._notifiers:
            result = await notifier.notify(trigger)
            delivered = delivered or result.delivered
            if result.error:
                errors.append(result.error)

        return NotificationResult(delivered=delivered, error="; ".join(errors) if errors else None)
