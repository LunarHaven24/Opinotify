from __future__ import annotations

import asyncio
import json
import logging
from dataclasses import dataclass
from typing import Any
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from .config import Settings
from .models import MarketSummary, OutcomeSummary, TokenPriceUpdate
from .parsing import extract_market_id, extract_market_ids_from_result, extract_price_with_outcome, extract_stream_market_id

logger = logging.getLogger(__name__)


@dataclass(slots=True)
class MarketsPage:
    page: int
    market_ids: set[int]


class OpinionOpenAPIClient:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    async def fetch_all_market_ids(self) -> set[int]:
        all_ids: set[int] = set()

        page = self._settings.start_page
        for _ in range(self._settings.max_pages):
            market_page = await asyncio.to_thread(self._fetch_market_page, page)
            if not market_page.market_ids:
                logger.info("OpenAPI pagination finished at page=%s", page)
                break

            all_ids.update(market_page.market_ids)
            logger.info(
                "Fetched page=%s markets=%s total_unique=%s",
                page,
                len(market_page.market_ids),
                len(all_ids),
            )

            # Most paginated APIs return a short final page.
            if len(market_page.market_ids) < self._settings.page_limit:
                break

            page += 1

        return all_ids

    def _fetch_market_page(self, page: int) -> MarketsPage:
        payload = self._fetch_market_page_payload_sync(page=page, limit=self._settings.page_limit)

        result: Any
        if isinstance(payload, dict):
            result = payload.get("result")
        else:
            result = None

        market_ids = extract_market_ids_from_result(result)
        return MarketsPage(page=page, market_ids=market_ids)

    async def fetch_market_page_payload(self, page: int, limit: int) -> dict[str, Any]:
        payload = await asyncio.to_thread(self._fetch_market_page_payload_sync, page, limit)
        if not isinstance(payload, dict):
            raise ValueError("market page payload is not an object")
        return payload

    async def fetch_market_detail_payload(self, market_id: int) -> dict[str, Any]:
        payload = await asyncio.to_thread(self._fetch_market_detail_payload_sync, market_id)
        if not isinstance(payload, dict):
            raise ValueError("market detail payload is not an object")
        return payload

    async def fetch_market_outcomes(self, market_id: int) -> list[OutcomeSummary]:
        payload = await self.fetch_market_detail_payload(market_id)
        result = payload.get("result")
        return self._extract_market_outcomes_from_result(result, market_id)

    async def fetch_latest_token_prices(self) -> list[TokenPriceUpdate]:
        payload = await asyncio.to_thread(self._fetch_token_latest_price_payload_sync)
        if not isinstance(payload, dict):
            return []
        result = payload.get("result")
        return self._extract_token_price_updates(result)

    async def fetch_market_index(self, max_pages: int | None = None) -> list[MarketSummary]:
        markets, _ = await self.fetch_market_index_with_outcomes(max_pages=max_pages)
        return markets

    async def fetch_market_index_with_outcomes(
        self,
        max_pages: int | None = None,
    ) -> tuple[list[MarketSummary], list[OutcomeSummary]]:
        max_pages = max_pages if max_pages is not None else self._settings.max_pages
        indexed: dict[int, MarketSummary] = {}
        outcomes_indexed: dict[tuple[int, str], OutcomeSummary] = {}
        page = self._settings.start_page

        for _ in range(max_pages):
            payload = await asyncio.to_thread(self._fetch_market_page_payload_sync, page, self._settings.page_limit)
            if not isinstance(payload, dict):
                break

            items = self._as_market_list(payload.get("result"))
            if not items:
                break

            for item in items:
                market_id = extract_market_id(item)
                if market_id is None:
                    continue
                title = self._extract_market_title(item) or f"Market {market_id}"
                slug = self._extract_market_slug(item)
                thumbnail_url = self._extract_market_thumbnail_url(item)
                indexed[market_id] = MarketSummary(
                    market_id=market_id,
                    title=title,
                    slug=slug,
                    thumbnail_url=thumbnail_url,
                )
                for outcome in self._extract_market_outcomes(item, market_id):
                    outcomes_indexed[(outcome.market_id, outcome.outcome_id)] = outcome

            if len(items) < self._settings.page_limit:
                break
            page += 1

        return list(indexed.values()), list(outcomes_indexed.values())

    def _fetch_market_page_payload_sync(self, page: int, limit: int) -> Any:
        params: dict[str, Any] = {
            "page": page,
            "limit": limit,
            "marketType": self._settings.openapi_market_type,
        }
        if self._settings.openapi_market_status is not None:
            params["status"] = self._settings.openapi_market_status
        if self._settings.openapi_market_sort_by is not None:
            params["sortBy"] = self._settings.openapi_market_sort_by
        if self._settings.openapi_market_chain_id is not None:
            params["chainId"] = self._settings.openapi_market_chain_id

        query = urlencode(params)
        return self._request_json(path=f"/market?{query}")

    def _fetch_market_detail_payload_sync(self, market_id: int) -> Any:
        return self._request_json(path=f"/market/{market_id}")

    def _fetch_token_latest_price_payload_sync(self) -> Any:
        return self._request_json(path="/token/latest-price")

    def _request_json(self, path: str) -> Any:
        url = f"{self._settings.openapi_base_url}{path}"
        request = Request(url, headers={"apikey": self._settings.api_key, "accept": "application/json"})
        with urlopen(request, timeout=self._settings.request_timeout_sec) as response:
            return json.loads(response.read().decode("utf-8"))

    @staticmethod
    def _as_market_list(result: Any) -> list[dict[str, Any]]:
        if isinstance(result, list):
            return [item for item in result if isinstance(item, dict)]
        if isinstance(result, dict):
            for key in ("markets", "items", "list", "rows", "data"):
                value = result.get(key)
                if isinstance(value, list):
                    return [item for item in value if isinstance(item, dict)]
        return []

    @staticmethod
    def _extract_market_title(item: dict[str, Any]) -> str | None:
        candidate_keys = (
            "title",
            "name",
            "question",
            "marketName",
            "marketTitle",
            "topicName",
            "topicTitle",
            "description",
        )
        queue: list[Any] = [item]
        depth = 0
        while queue and depth < 5:
            next_queue: list[Any] = []
            for current in queue:
                if isinstance(current, dict):
                    for key in candidate_keys:
                        value = current.get(key)
                        if isinstance(value, str) and value.strip():
                            return value.strip()
                    for value in current.values():
                        if isinstance(value, (dict, list, tuple)):
                            next_queue.append(value)
                elif isinstance(current, (list, tuple)):
                    next_queue.extend(current)
            queue = next_queue
            depth += 1
        return None

    @staticmethod
    def _extract_market_slug(item: dict[str, Any]) -> str | None:
        candidate_keys = (
            "slug",
            "marketSlug",
            "market_slug",
            "urlSlug",
            "url_slug",
            "path",
            "urlPath",
        )
        queue: list[Any] = [item]
        depth = 0
        while queue and depth < 5:
            next_queue: list[Any] = []
            for current in queue:
                if isinstance(current, dict):
                    for key in candidate_keys:
                        raw = current.get(key)
                        slug = OpinionOpenAPIClient._normalize_market_slug(raw)
                        if slug:
                            return slug
                    for value in current.values():
                        if isinstance(value, (dict, list, tuple)):
                            next_queue.append(value)
                elif isinstance(current, (list, tuple)):
                    next_queue.extend(current)
            queue = next_queue
            depth += 1
        return None

    @staticmethod
    def _normalize_market_slug(raw: Any) -> str | None:
        if not isinstance(raw, str):
            return None
        value = raw.strip()
        if not value:
            return None
        if value.startswith("http://") or value.startswith("https://"):
            marker = "/market/"
            if marker in value:
                tail = value.split(marker, 1)[1].strip("/")
                return tail or None
            return value
        value = value.lstrip("/")
        if value.startswith("market/"):
            value = value[len("market/") :]
        value = value.strip("/")
        return value or None

    @staticmethod
    def _extract_market_thumbnail_url(item: dict[str, Any]) -> str | None:
        candidate_keys = (
            "thumbnailUrl",
            "thumbnail_url",
            "imageUrl",
            "image_url",
            "image",
            "coverUrl",
            "cover_url",
            "iconUrl",
            "icon_url",
        )
        queue: list[Any] = [item]
        depth = 0
        while queue and depth < 5:
            next_queue: list[Any] = []
            for current in queue:
                if isinstance(current, dict):
                    for key in candidate_keys:
                        normalized = OpinionOpenAPIClient._normalize_url(current.get(key))
                        if normalized:
                            return normalized
                    for value in current.values():
                        if isinstance(value, (dict, list, tuple)):
                            next_queue.append(value)
                elif isinstance(current, (list, tuple)):
                    next_queue.extend(current)
            queue = next_queue
            depth += 1
        return None

    @staticmethod
    def _extract_market_outcomes(item: dict[str, Any], market_id: int) -> list[OutcomeSummary]:
        indexed: dict[str, str] = {}
        container_keys = (
            "outcomes",
            "outcomeList",
            "outcome_list",
            "selections",
            "selectionList",
            "selection_list",
            "options",
            "optionList",
            "option_list",
            "tokens",
            "tokenList",
            "token_list",
            "assets",
            "assetList",
            "asset_list",
        )

        def collect_from_list(raw_list: Any) -> None:
            if not isinstance(raw_list, list):
                return
            for raw_item in raw_list:
                if not isinstance(raw_item, dict):
                    continue
                outcome_id = OpinionOpenAPIClient._extract_outcome_id_from_container_item(raw_item)
                outcome_name = OpinionOpenAPIClient._extract_outcome_name_from_dict(raw_item)
                if outcome_id and outcome_name:
                    indexed[outcome_id] = outcome_name

        outcome_ids_raw = item.get("outcomeIds")
        outcome_names_raw = item.get("outcomeNames")
        if isinstance(outcome_ids_raw, list) and isinstance(outcome_names_raw, list):
            for idx, raw_id in enumerate(outcome_ids_raw):
                if idx >= len(outcome_names_raw):
                    break
                outcome_id = OpinionOpenAPIClient._normalize_outcome_id(raw_id)
                outcome_name = OpinionOpenAPIClient._normalize_outcome_name(outcome_names_raw[idx])
                if outcome_id and outcome_name:
                    indexed[outcome_id] = outcome_name

        queue: list[Any] = [item]
        depth = 0
        while queue and depth < 6:
            next_queue: list[Any] = []
            for current in queue:
                if isinstance(current, dict):
                    for key in container_keys:
                        collect_from_list(current.get(key))
                    for value in current.values():
                        if isinstance(value, (dict, list, tuple)):
                            next_queue.append(value)
                elif isinstance(current, (list, tuple)):
                    next_queue.extend(current)
            queue = next_queue
            depth += 1

        return [
            OutcomeSummary(market_id=market_id, outcome_id=outcome_id, name=name)
            for outcome_id, name in indexed.items()
        ]

    @staticmethod
    def _extract_market_outcomes_from_result(result: Any, market_id: int) -> list[OutcomeSummary]:
        queue: list[Any] = [result]
        depth = 0
        indexed: dict[str, OutcomeSummary] = {}

        while queue and depth < 8:
            next_queue: list[Any] = []
            for current in queue:
                if isinstance(current, dict):
                    extracted_market_id = extract_market_id(current)
                    if extracted_market_id == market_id or depth == 0:
                        for outcome in OpinionOpenAPIClient._extract_market_outcomes(current, market_id):
                            indexed[outcome.outcome_id] = outcome
                    for value in current.values():
                        if isinstance(value, (dict, list, tuple)):
                            next_queue.append(value)
                elif isinstance(current, (list, tuple)):
                    next_queue.extend(current)
            queue = next_queue
            depth += 1

        return list(indexed.values())

    @staticmethod
    def _extract_token_price_updates(result: Any) -> list[TokenPriceUpdate]:
        queue: list[Any] = [result]
        depth = 0
        latest: dict[tuple[int, str | None], TokenPriceUpdate] = {}

        while queue and depth < 8:
            next_queue: list[Any] = []
            for current in queue:
                if isinstance(current, dict):
                    market_id = extract_stream_market_id(current)
                    price, outcome_id = extract_price_with_outcome(current)
                    if market_id is not None and price is not None and price > 0:
                        event_ts = OpinionOpenAPIClient._extract_event_ts(current)
                        latest[(market_id, outcome_id)] = TokenPriceUpdate(
                            market_id=market_id,
                            outcome_id=outcome_id,
                            price=price,
                            event_ts=event_ts,
                        )
                    for value in current.values():
                        if isinstance(value, (dict, list, tuple)):
                            next_queue.append(value)
                elif isinstance(current, (list, tuple)):
                    next_queue.extend(current)
            queue = next_queue
            depth += 1

        return list(latest.values())

    @staticmethod
    def _extract_event_ts(item: dict[str, Any]) -> float | None:
        candidate_keys = (
            "timestamp",
            "ts",
            "eventTs",
            "event_ts",
            "updatedAt",
            "updated_at",
            "time",
        )
        for key in candidate_keys:
            raw = item.get(key)
            parsed = OpinionOpenAPIClient._normalize_ts(raw)
            if parsed is not None:
                return parsed
        return None

    @staticmethod
    def _normalize_ts(raw: Any) -> float | None:
        if isinstance(raw, bool):
            return None
        if isinstance(raw, (int, float)):
            value = float(raw)
        elif isinstance(raw, str):
            text = raw.strip()
            if not text:
                return None
            try:
                value = float(text)
            except ValueError:
                return None
        else:
            return None
        # normalize ms epoch to seconds
        if value > 1e12:
            value = value / 1000.0
        # keep only plausible unix timestamps
        if value < 946684800:
            return None
        return value

    @staticmethod
    def _extract_outcome_id_from_dict(item: dict[str, Any]) -> str | None:
        candidate_keys = (
            "outcomeId",
            "outcome_id",
            "selectionId",
            "selection_id",
            "tokenId",
            "token_id",
            "assetId",
            "asset_id",
            "id",
        )
        for key in candidate_keys:
            normalized = OpinionOpenAPIClient._normalize_outcome_id(item.get(key))
            if normalized:
                return normalized
        return None

    @staticmethod
    def _extract_outcome_id_from_container_item(item: dict[str, Any]) -> str | None:
        return OpinionOpenAPIClient._extract_outcome_id_from_dict(item)

    @staticmethod
    def _extract_outcome_name_from_dict(item: dict[str, Any]) -> str | None:
        candidate_keys = (
            "name",
            "title",
            "label",
            "outcome",
            "outcomeName",
            "outcome_name",
            "text",
        )
        for key in candidate_keys:
            normalized = OpinionOpenAPIClient._normalize_outcome_name(item.get(key))
            if normalized:
                return normalized
        return None

    @staticmethod
    def _normalize_outcome_id(raw: Any) -> str | None:
        if isinstance(raw, bool):
            return None
        if isinstance(raw, int):
            return str(raw)
        if isinstance(raw, float):
            if raw.is_integer():
                return str(int(raw))
            return None
        if isinstance(raw, str):
            value = raw.strip()
            if value:
                return value
        return None

    @staticmethod
    def _normalize_outcome_name(raw: Any) -> str | None:
        if not isinstance(raw, str):
            return None
        value = raw.strip()
        if not value:
            return None
        if len(value) > 120:
            return value[:120].rstrip()
        return value

    @staticmethod
    def _normalize_url(raw: Any) -> str | None:
        if not isinstance(raw, str):
            return None
        value = raw.strip()
        if not value:
            return None
        if value.startswith("http://") or value.startswith("https://"):
            return value
        return None
