from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any

MARKET_ID_KEYS = ("marketId", "market_id")
ROOT_MARKET_ID_KEYS = ("rootMarketId", "root_market_id")
PRICE_KEYS = ("price", "lastPrice", "last_price")
OUTCOME_ID_KEYS = (
    "outcomeId",
    "outcome_id",
    "selectionId",
    "selection_id",
    "tokenId",
    "token_id",
    "assetId",
    "asset_id",
)


def _to_int(value: Any) -> int | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, float) and value.is_integer():
        return int(value)
    if isinstance(value, str):
        stripped = value.strip()
        if stripped.isdigit():
            return int(stripped)
    return None


def _to_float(value: Any) -> float | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        stripped = value.strip()
        if not stripped:
            return None
        try:
            return float(stripped)
        except ValueError:
            return None
    return None


def _to_token(value: Any) -> str | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    if isinstance(value, str):
        stripped = value.strip()
        if stripped:
            return stripped
    return None


def extract_market_id(payload: Mapping[str, Any]) -> int | None:
    stack: list[Any] = [payload]
    depth = 0
    while stack and depth < 6:
        next_stack: list[Any] = []
        for item in stack:
            if isinstance(item, Mapping):
                for key in MARKET_ID_KEYS:
                    parsed = _to_int(item.get(key))
                    if parsed is not None:
                        return parsed
                for value in item.values():
                    if isinstance(value, (Mapping, list, tuple)):
                        next_stack.append(value)
            elif isinstance(item, (list, tuple)):
                next_stack.extend(item)
        stack = next_stack
        depth += 1
    return None


def extract_root_market_id(payload: Mapping[str, Any]) -> int | None:
    stack: list[Any] = [payload]
    depth = 0
    while stack and depth < 6:
        next_stack: list[Any] = []
        for item in stack:
            if isinstance(item, Mapping):
                for key in ROOT_MARKET_ID_KEYS:
                    parsed = _to_int(item.get(key))
                    if parsed is not None:
                        return parsed
                for value in item.values():
                    if isinstance(value, (Mapping, list, tuple)):
                        next_stack.append(value)
            elif isinstance(item, (list, tuple)):
                next_stack.extend(item)
        stack = next_stack
        depth += 1
    return None


def extract_stream_market_id(payload: Mapping[str, Any]) -> int | None:
    root_market_id = extract_root_market_id(payload)
    if root_market_id is not None:
        return root_market_id
    return extract_market_id(payload)


def extract_outcome_id(payload: Mapping[str, Any]) -> str | None:
    stack: list[Any] = [payload]
    depth = 0
    while stack and depth < 6:
        next_stack: list[Any] = []
        for item in stack:
            if isinstance(item, Mapping):
                for key in OUTCOME_ID_KEYS:
                    parsed = _to_token(item.get(key))
                    if parsed is not None:
                        return parsed
                for value in item.values():
                    if isinstance(value, (Mapping, list, tuple)):
                        next_stack.append(value)
            elif isinstance(item, (list, tuple)):
                next_stack.extend(item)
        stack = next_stack
        depth += 1
    return None


def extract_price(payload: Mapping[str, Any]) -> float | None:
    stack: list[Any] = [payload]
    depth = 0
    while stack and depth < 6:
        next_stack: list[Any] = []
        for item in stack:
            if isinstance(item, Mapping):
                for key in PRICE_KEYS:
                    parsed = _to_float(item.get(key))
                    if parsed is not None:
                        return parsed
                for value in item.values():
                    if isinstance(value, (Mapping, list, tuple)):
                        next_stack.append(value)
            elif isinstance(item, (list, tuple)):
                next_stack.extend(item)
        stack = next_stack
        depth += 1
    return None


def extract_price_with_outcome(payload: Mapping[str, Any]) -> tuple[float | None, str | None]:
    stack: list[Any] = [payload]
    depth = 0
    while stack and depth < 6:
        next_stack: list[Any] = []
        for item in stack:
            if isinstance(item, Mapping):
                price: float | None = None
                for key in PRICE_KEYS:
                    parsed = _to_float(item.get(key))
                    if parsed is not None:
                        price = parsed
                        break
                if price is not None:
                    outcome_id: str | None = None
                    for key in OUTCOME_ID_KEYS:
                        parsed_outcome = _to_token(item.get(key))
                        if parsed_outcome is not None:
                            outcome_id = parsed_outcome
                            break
                    if outcome_id is None:
                        outcome_id = extract_outcome_id(payload)
                    return price, outcome_id
                for value in item.values():
                    if isinstance(value, (Mapping, list, tuple)):
                        next_stack.append(value)
            elif isinstance(item, (list, tuple)):
                next_stack.extend(item)
        stack = next_stack
        depth += 1
    return None, None


def extract_market_ids_from_result(result: Any) -> set[int]:
    records: list[Any] = []

    if isinstance(result, list):
        records.extend(result)
    elif isinstance(result, Mapping):
        for key in ("markets", "items", "list", "rows", "data"):
            value = result.get(key)
            if isinstance(value, list):
                records.extend(value)
        # fallback: single market object
        if not records and any(key in result for key in MARKET_ID_KEYS):
            records.append(result)

    market_ids: set[int] = set()
    for record in records:
        if not isinstance(record, Mapping):
            continue
        parsed = extract_market_id(record)
        if parsed is not None:
            market_ids.add(parsed)

    return market_ids


def chunked(values: Iterable[int], chunk_size: int) -> Iterable[list[int]]:
    chunk: list[int] = []
    for value in values:
        chunk.append(value)
        if len(chunk) >= chunk_size:
            yield chunk
            chunk = []
    if chunk:
        yield chunk
