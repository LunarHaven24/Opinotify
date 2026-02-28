from __future__ import annotations

import asyncio
import json
import logging
from collections.abc import Awaitable, Callable, Iterable
from typing import Any

from websockets.asyncio.client import connect
from websockets.exceptions import ConnectionClosed

from .config import Settings
from .parsing import chunked

logger = logging.getLogger(__name__)

EventHandler = Callable[[dict[str, Any]], Awaitable[None]]


class OpinionWebSocketClient:
    def __init__(self, settings: Settings, on_event: EventHandler) -> None:
        self._settings = settings
        self._on_event = on_event
        self._desired_market_ids: set[int] = set()
        self._lock = asyncio.Lock()
        self._refresh_requested = asyncio.Event()
        self._stop = asyncio.Event()

    async def set_market_ids(self, market_ids: Iterable[int]) -> tuple[int, int]:
        next_ids = set(market_ids)
        async with self._lock:
            added = len(next_ids - self._desired_market_ids)
            removed = len(self._desired_market_ids - next_ids)
            self._desired_market_ids = next_ids

        if added or removed:
            self._refresh_requested.set()
        return added, removed

    async def run_forever(self) -> None:
        backoff = self._settings.reconnect_min_sec
        while not self._stop.is_set():
            try:
                await self._run_once()
                backoff = self._settings.reconnect_min_sec
            except asyncio.CancelledError:
                raise
            except Exception:
                logger.exception("WebSocket loop failed, reconnecting")
                await asyncio.sleep(backoff)
                backoff = min(backoff * 2, self._settings.reconnect_max_sec)

    async def stop(self) -> None:
        self._stop.set()

    async def _run_once(self) -> None:
        logger.info("Connecting WebSocket to %s", self._settings.websocket_url)
        async with connect(
            self._settings.websocket_url,
            ping_interval=None,
            open_timeout=self._settings.request_timeout_sec,
            close_timeout=10,
            max_size=2**23,
        ) as ws:
            logger.info("WebSocket connected")

            heartbeat_task = asyncio.create_task(self._heartbeat_loop(ws), name="ws-heartbeat")
            resubscribe_task = asyncio.create_task(self._resubscribe_loop(ws), name="ws-resubscribe")
            self._refresh_requested.set()

            try:
                async for message in ws:
                    if isinstance(message, bytes):
                        continue
                    try:
                        payload = json.loads(message)
                    except json.JSONDecodeError:
                        continue
                    await self._on_event(payload)
            except ConnectionClosed:
                logger.warning("WebSocket connection closed")
            finally:
                heartbeat_task.cancel()
                resubscribe_task.cancel()
                await asyncio.gather(heartbeat_task, resubscribe_task, return_exceptions=True)

    async def _heartbeat_loop(self, ws: Any) -> None:
        heartbeat_payload = json.dumps({"action": "HEARTBEAT"})
        while True:
            await asyncio.sleep(self._settings.heartbeat_interval_sec)
            await ws.send(heartbeat_payload)

    async def _resubscribe_loop(self, ws: Any) -> None:
        subscribed: set[int] = set()
        while True:
            try:
                await asyncio.wait_for(self._refresh_requested.wait(), timeout=5.0)
            except TimeoutError:
                pass
            self._refresh_requested.clear()

            async with self._lock:
                desired = set(self._desired_market_ids)

            stale_ids = [m for m in subscribed if m not in desired]
            if stale_ids:
                logger.info(
                    "Desired market set shrank by %s, reconnecting WebSocket for exact subscriptions",
                    len(stale_ids),
                )
                await ws.close()
                return

            pending_ids = [m for m in desired if m not in subscribed]

            if not pending_ids:
                continue

            logger.info("Sending subscriptions for %s markets", len(pending_ids))
            for batch in chunked(sorted(pending_ids), 500):
                for market_id in batch:
                    for channel in self._settings.channels:
                        payload = {
                            "action": "SUBSCRIBE",
                            "channel": channel,
                            "marketId": market_id,
                        }
                        await ws.send(json.dumps(payload))
                        await asyncio.sleep(self._settings.subscribe_delay_sec)
                    subscribed.add(market_id)

            logger.info("Subscribed markets=%s", len(subscribed))
