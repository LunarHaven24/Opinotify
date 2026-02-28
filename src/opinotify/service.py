from __future__ import annotations

import asyncio
import logging
import time
from typing import Any

from .alert_engine import AlertEngine, AlertRulesReloader
from .config import Settings
from .notifier import LogNotifier, MultiNotifier, TelegramNotifier
from .openapi import OpinionOpenAPIClient
from .state import RuntimeState
from .store import SQLiteStore
from .telegram_bot import TelegramBotService
from .ws_client import OpinionWebSocketClient

logger = logging.getLogger(__name__)


class MarketIngestionService:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._state = RuntimeState()
        self._openapi = OpinionOpenAPIClient(settings)
        self._ws = OpinionWebSocketClient(settings, self._on_ws_event)
        self._store = SQLiteStore(settings.db_path)
        notifiers = [LogNotifier()]
        if settings.telegram_bot_token:
            notifiers.append(
                TelegramNotifier(
                    settings.telegram_bot_token,
                    settings.telegram_api_base,
                    store=self._store,
                    market_web_base_url=settings.market_web_base_url,
                )
            )
        self._alert_engine = AlertEngine(
            store=self._store,
            notifier=MultiNotifier(notifiers),
            max_timeframe_sec=settings.max_rule_timeframe_sec,
            history_window_padding_sec=settings.history_window_padding_sec,
        )
        self._rules_reloader = AlertRulesReloader(self._alert_engine, settings.rules_reload_interval_sec)
        self._bot: TelegramBotService | None = None
        if settings.telegram_bot_token:
            self._bot = TelegramBotService(
                settings=settings,
                store=self._store,
                on_rules_changed=self._alert_engine.refresh_rules,
            )
        self._sync_task: asyncio.Task[None] | None = None
        self._token_prices_task: asyncio.Task[None] | None = None
        self._rules_task: asyncio.Task[None] | None = None
        self._bot_task: asyncio.Task[None] | None = None

    async def run(self) -> None:
        await self._store.initialize()
        loaded_rules = await self._alert_engine.refresh_rules()
        logger.info("Rules loaded: %s active", loaded_rules)

        market_index, market_outcomes = await self._openapi.fetch_market_index_with_outcomes()
        if market_index:
            await self._store.upsert_market_index(market_index)
            if market_outcomes:
                await self._store.upsert_market_outcomes(market_outcomes)
            initial_ids = {item.market_id for item in market_index}
            logger.info("Market index loaded: %s markets", len(market_index))
        else:
            initial_ids = await self._openapi.fetch_all_market_ids()
        await self._state.set_known_markets(initial_ids)
        await self._ws.set_market_ids(initial_ids)
        logger.info("Initial market universe loaded: %s markets", len(initial_ids))

        self._sync_task = asyncio.create_task(self._sync_markets_loop(), name="market-sync")
        if self._settings.token_price_poll_interval_sec > 0:
            self._token_prices_task = asyncio.create_task(self._token_prices_loop(), name="token-prices-sync")
        self._rules_task = asyncio.create_task(self._rules_reloader.run_forever(), name="rules-reload")
        if self._bot is not None:
            self._bot_task = asyncio.create_task(self._bot.run_forever(), name="telegram-bot")
            logger.info("Telegram bot polling started")

        try:
            await self._ws.run_forever()
        finally:
            if self._sync_task is not None:
                self._sync_task.cancel()
            if self._token_prices_task is not None:
                self._token_prices_task.cancel()
            if self._rules_task is not None:
                self._rules_task.cancel()
            if self._bot_task is not None:
                self._bot_task.cancel()
            await asyncio.gather(
                *[
                    task
                    for task in (self._sync_task, self._token_prices_task, self._rules_task, self._bot_task)
                    if task is not None
                ],
                return_exceptions=True,
            )

    async def _sync_markets_loop(self) -> None:
        while True:
            await asyncio.sleep(self._settings.sync_interval_sec)
            try:
                market_index, market_outcomes = await self._openapi.fetch_market_index_with_outcomes()
                if market_index:
                    await self._store.upsert_market_index(market_index)
                    if market_outcomes:
                        await self._store.upsert_market_outcomes(market_outcomes)
                    current_ids = {item.market_id for item in market_index}
                else:
                    current_ids = await self._openapi.fetch_all_market_ids()
                added, removed = await self._state.set_known_markets(current_ids)
                ws_added, ws_removed = await self._ws.set_market_ids(current_ids)
                logger.info(
                    "Market sync done total=%s added=%s removed=%s ws_added=%s ws_removed=%s",
                    len(current_ids),
                    added,
                    removed,
                    ws_added,
                    ws_removed,
                )
            except asyncio.CancelledError:
                raise
            except Exception:
                logger.exception("Failed market sync iteration")

    async def _token_prices_loop(self) -> None:
        interval = max(1.0, float(self._settings.token_price_poll_interval_sec))
        while True:
            await asyncio.sleep(interval)
            try:
                updates = await self._openapi.fetch_latest_token_prices()
                if not updates:
                    continue

                triggered_total = 0
                for update in updates:
                    event_ts = update.event_ts if update.event_ts is not None else time.time()
                    triggered_total += await self._alert_engine.process_price(
                        market_id=update.market_id,
                        outcome_id=update.outcome_id,
                        price=update.price,
                        event_ts=event_ts,
                    )
                if triggered_total:
                    logger.info(
                        "Token price sync processed=%s triggered=%s",
                        len(updates),
                        triggered_total,
                    )
            except asyncio.CancelledError:
                raise
            except Exception:
                logger.exception("Failed token price sync iteration")

    async def _on_ws_event(self, payload: dict[str, Any]) -> None:
        applied_event = await self._state.apply_ws_event(payload)
        if applied_event is None:
            return

        if applied_event.price is not None:
            triggered = await self._alert_engine.process_price(
                market_id=applied_event.market_id,
                outcome_id=applied_event.outcome_id,
                price=applied_event.price,
                event_ts=applied_event.event_ts,
            )
            if triggered:
                logger.info(
                    "Alerts triggered=%s market=%s",
                    triggered,
                    applied_event.market_id,
                )

        snapshot = await self._state.snapshot()
        total_events = snapshot["total_events"]
        if total_events % 1_000 == 0:
            logger.info(
                "Events=%s markets_with_events=%s markets_with_prices=%s",
                snapshot["total_events"],
                snapshot["markets_with_events"],
                snapshot["markets_with_prices"],
            )
