from __future__ import annotations

import os
from dataclasses import dataclass
from urllib.parse import quote_plus


@dataclass(slots=True)
class Settings:
    api_key: str
    openapi_base_url: str = "https://proxy.opinion.trade:8443/openapi"
    market_web_base_url: str = "https://app.opinion.trade/market"
    openapi_market_type: int = 2
    openapi_market_status: str | None = None
    openapi_market_sort_by: int | None = None
    openapi_market_chain_id: str | None = None
    ws_endpoint: str = "wss://ws.opinion.trade"
    channels: tuple[str, ...] = ("market.last.price",)
    request_timeout_sec: float = 20.0
    start_page: int = 1
    page_limit: int = 20
    max_pages: int = 10_000
    sync_interval_sec: float = 300.0
    token_price_poll_interval_sec: float = 10.0
    heartbeat_interval_sec: float = 20.0
    subscribe_delay_sec: float = 0.005
    reconnect_min_sec: float = 1.0
    reconnect_max_sec: float = 30.0
    db_path: str = "opinotify.db"
    rules_reload_interval_sec: float = 30.0
    max_rule_timeframe_sec: int = 604800
    history_window_padding_sec: int = 300
    telegram_bot_token: str | None = None
    telegram_api_base: str = "https://api.telegram.org"
    telegram_poll_timeout_sec: int = 25
    telegram_retry_min_sec: float = 1.0
    telegram_retry_max_sec: float = 30.0

    @property
    def websocket_url(self) -> str:
        if "{API_KEY}" in self.ws_endpoint:
            return self.ws_endpoint.replace("{API_KEY}", quote_plus(self.api_key))
        sep = "&" if "?" in self.ws_endpoint else "?"
        return f"{self.ws_endpoint}{sep}apikey={quote_plus(self.api_key)}"


class SettingsError(ValueError):
    pass


def _parse_float(name: str, default: float) -> float:
    raw = os.getenv(name)
    if raw is None:
        return default
    try:
        return float(raw)
    except ValueError as exc:
        raise SettingsError(f"{name} must be a float, got {raw!r}") from exc


def _parse_int(name: str, default: int) -> int:
    raw = os.getenv(name)
    if raw is None:
        return default
    try:
        return int(raw)
    except ValueError as exc:
        raise SettingsError(f"{name} must be an int, got {raw!r}") from exc


def _parse_optional_str(name: str) -> str | None:
    raw = os.getenv(name)
    if raw is None:
        return None
    stripped = raw.strip()
    return stripped or None


def load_settings() -> Settings:
    api_key = os.getenv("OPINION_API_KEY", "").strip()
    if not api_key:
        raise SettingsError("OPINION_API_KEY is required")

    channels_raw = os.getenv("OPINION_WS_CHANNELS", "market.last.price")
    channels = tuple(x.strip() for x in channels_raw.split(",") if x.strip())
    if not channels:
        raise SettingsError("OPINION_WS_CHANNELS must contain at least one channel")

    page_limit = _parse_int("OPINION_OPENAPI_PAGE_LIMIT", 20)
    if page_limit <= 0 or page_limit > 20:
        raise SettingsError("OPINION_OPENAPI_PAGE_LIMIT must be in range 1..20")
    market_type = _parse_int("OPINION_OPENAPI_MARKET_TYPE", 2)
    if market_type not in {0, 1, 2}:
        raise SettingsError("OPINION_OPENAPI_MARKET_TYPE must be one of: 0, 1, 2")
    market_sort_by_raw = os.getenv("OPINION_OPENAPI_SORT_BY")
    market_sort_by: int | None = None
    if market_sort_by_raw is not None and market_sort_by_raw.strip():
        try:
            market_sort_by = int(market_sort_by_raw.strip())
        except ValueError as exc:
            raise SettingsError(f"OPINION_OPENAPI_SORT_BY must be an int, got {market_sort_by_raw!r}") from exc
        if market_sort_by not in {1, 2, 3, 4, 5, 6, 7, 8}:
            raise SettingsError("OPINION_OPENAPI_SORT_BY must be one of: 1..8")

    return Settings(
        api_key=api_key,
        openapi_base_url=os.getenv(
            "OPINION_OPENAPI_BASE_URL", "https://proxy.opinion.trade:8443/openapi"
        ).rstrip("/"),
        market_web_base_url=os.getenv(
            "OPINION_MARKET_WEB_BASE_URL", "https://app.opinion.trade/market"
        ).rstrip("/"),
        openapi_market_type=market_type,
        openapi_market_status=_parse_optional_str("OPINION_OPENAPI_STATUS"),
        openapi_market_sort_by=market_sort_by,
        openapi_market_chain_id=_parse_optional_str("OPINION_OPENAPI_CHAIN_ID"),
        ws_endpoint=os.getenv("OPINION_WS_ENDPOINT", "wss://ws.opinion.trade"),
        channels=channels,
        request_timeout_sec=_parse_float("OPINION_REQUEST_TIMEOUT_SEC", 20.0),
        start_page=_parse_int("OPINION_OPENAPI_START_PAGE", 1),
        page_limit=page_limit,
        max_pages=_parse_int("OPINION_OPENAPI_MAX_PAGES", 10_000),
        sync_interval_sec=_parse_float("OPINION_MARKET_SYNC_INTERVAL_SEC", 300.0),
        token_price_poll_interval_sec=_parse_float("OPINION_TOKEN_PRICE_POLL_INTERVAL_SEC", 10.0),
        heartbeat_interval_sec=_parse_float("OPINION_WS_HEARTBEAT_INTERVAL_SEC", 20.0),
        subscribe_delay_sec=_parse_float("OPINION_WS_SUBSCRIBE_DELAY_SEC", 0.005),
        reconnect_min_sec=_parse_float("OPINION_WS_RECONNECT_MIN_SEC", 1.0),
        reconnect_max_sec=_parse_float("OPINION_WS_RECONNECT_MAX_SEC", 30.0),
        db_path=os.getenv("OPINION_DB_PATH", "opinotify.db").strip() or "opinotify.db",
        rules_reload_interval_sec=_parse_float("OPINION_RULES_RELOAD_INTERVAL_SEC", 30.0),
        max_rule_timeframe_sec=_parse_int("OPINION_MAX_RULE_TIMEFRAME_SEC", 604800),
        history_window_padding_sec=_parse_int("OPINION_HISTORY_WINDOW_PADDING_SEC", 300),
        telegram_bot_token=_parse_optional_str("TELEGRAM_BOT_TOKEN"),
        telegram_api_base=os.getenv("TELEGRAM_API_BASE", "https://api.telegram.org").rstrip("/"),
        telegram_poll_timeout_sec=_parse_int("TELEGRAM_POLL_TIMEOUT_SEC", 25),
        telegram_retry_min_sec=_parse_float("TELEGRAM_RETRY_MIN_SEC", 1.0),
        telegram_retry_max_sec=_parse_float("TELEGRAM_RETRY_MAX_SEC", 30.0),
    )
