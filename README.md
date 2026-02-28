# Opinotify

`Opinotify` is a Python service for Opinion markets:
- syncs market index from OpenAPI;
- ingests live prices from WebSocket;
- evaluates alert rules per user;
- sends Telegram notifications with market links and context.

The project is focused on fast market discovery and practical Telegram UX:
- inline search (`@bot query`);
- button-based rule wizard;
- support for multi-outcome markets (`market_id:outcome_id`);
- editable rules directly from `/rules`.

## Features

- Full market universe bootstrap + periodic resync.
- WebSocket subscription management with heartbeat and reconnect backoff.
- Alert engine with:
  - timeframe (`timeframe_min`);
  - threshold (`threshold_pct`);
  - direction (`up | down | both`);
  - cooldown.
- Outcome-aware rules for categorical markets.
- Local SQLite index for fast `/find` and `/find_market`.
- Telegram inline mode with market cards and deep-link to add alert in DM.

## Architecture At A Glance

```text
OpenAPI (/market, /token/latest-price) ---> SQLite (markets, outcomes)
                      |                          |
                      v                          v
WebSocket (market.last.price) ---> Runtime state + Alert engine ---> Telegram notifier
                                                        ^
                                                        |
                                           Telegram bot (rules CRUD, wizard, inline UX)
```

## Requirements

- Python `3.11+`
- Opinion API key (`OPINION_API_KEY`)
- Optional: Telegram bot token (`TELEGRAM_BOT_TOKEN`)

## Quick Start

```bash
git clone <your-repo-url>
cd opinotify
python -m venv .venv
source .venv/bin/activate
pip install -e .
cp .env.example .env
```

Set required env vars:

```bash
export OPINION_API_KEY="<YOUR_API_KEY>"
export TELEGRAM_BOT_TOKEN="<YOUR_TELEGRAM_BOT_TOKEN>"  # optional
```

Run service:

```bash
python -m opinotify.main
```

or:

```bash
opinotify-run
```

## Configuration

### Core

| Variable | Default | Description |
|---|---|---|
| `OPINION_API_KEY` | required | API key for OpenAPI/WS |
| `OPINION_OPENAPI_BASE_URL` | `https://proxy.opinion.trade:8443/openapi` | OpenAPI base URL |
| `OPINION_MARKET_WEB_BASE_URL` | `https://app.opinion.trade/market` | Base URL for market links in bot messages |
| `OPINION_DB_PATH` | `opinotify.db` | SQLite file path |

### Market Sync

| Variable | Default | Description |
|---|---|---|
| `OPINION_OPENAPI_MARKET_TYPE` | `2` | `0` binary, `1` categorical, `2` all |
| `OPINION_OPENAPI_STATUS` | empty | Optional market status filter |
| `OPINION_OPENAPI_SORT_BY` | empty | Optional sort mode (`1..8`) |
| `OPINION_OPENAPI_CHAIN_ID` | empty | Optional chain filter |
| `OPINION_OPENAPI_START_PAGE` | `1` | First page for market sync |
| `OPINION_OPENAPI_PAGE_LIMIT` | `20` | Page size (`1..20`) |
| `OPINION_OPENAPI_MAX_PAGES` | `10000` | Hard cap for pagination loop |
| `OPINION_MARKET_SYNC_INTERVAL_SEC` | `300` | Periodic market index refresh interval |

### WebSocket / Ingestion

| Variable | Default | Description |
|---|---|---|
| `OPINION_WS_ENDPOINT` | `wss://ws.opinion.trade` | WS endpoint |
| `OPINION_WS_CHANNELS` | `market.last.price` | Comma-separated market channels |
| `OPINION_WS_HEARTBEAT_INTERVAL_SEC` | `20` | WS heartbeat interval |
| `OPINION_WS_SUBSCRIBE_DELAY_SEC` | `0.005` | Delay between subscribe messages |
| `OPINION_WS_RECONNECT_MIN_SEC` | `1` | Reconnect backoff start |
| `OPINION_WS_RECONNECT_MAX_SEC` | `30` | Reconnect backoff ceiling |
| `OPINION_REQUEST_TIMEOUT_SEC` | `20` | HTTP/WS open timeout |
| `OPINION_TOKEN_PRICE_POLL_INTERVAL_SEC` | `10` | REST token price sync interval; set `0` to disable |

### Alert Engine

| Variable | Default | Description |
|---|---|---|
| `OPINION_RULES_RELOAD_INTERVAL_SEC` | `30` | Reload active rules interval |
| `OPINION_MAX_RULE_TIMEFRAME_SEC` | `604800` | Max timeframe (7 days) |
| `OPINION_HISTORY_WINDOW_PADDING_SEC` | `300` | Extra history retained for baseline search |

### Telegram

| Variable | Default | Description |
|---|---|---|
| `TELEGRAM_BOT_TOKEN` | empty | Enables Telegram bot and notifier |
| `TELEGRAM_API_BASE` | `https://api.telegram.org` | Telegram Bot API base URL |
| `TELEGRAM_POLL_TIMEOUT_SEC` | `25` | `getUpdates` long-poll timeout |
| `TELEGRAM_RETRY_MIN_SEC` | `1` | Polling retry backoff start |
| `TELEGRAM_RETRY_MAX_SEC` | `30` | Polling retry backoff ceiling |

## Telegram Bot UX

### Main Commands

```text
/start
/help
/status
/rules
/find [text]
/find_market [text]
/add_rule
/add_rule <market_id[:outcome_id]|all> <timeframe_min> <threshold_pct> <direction> [cooldown_min] [name]
/cancel
```

### Rule Management

```text
/delete_rule <number|id:<rule_id>>
/name_rule <number|id:<rule_id>> <name>
/activate_rule <number|id:<rule_id>>
/deactivate_rule <number|id:<rule_id>>
```

`number` means the displayed index from `/rules`.

### Inline Search

```text
@<bot_username> <query>
```

Flow:
1. pick market from inline results;
2. press `➕ Add alert in DM`;
3. in DM wizard choose market scope, outcome (if available), timeframe, threshold, direction, cooldown, name.

## Rule Scope Semantics

- `all`:
  - track all markets and all outcomes.
- `<market_id>`:
  - track all outcomes for one market.
- `<market_id>:<outcome_id>`:
  - track a specific outcome of one market.

Example:

```text
/add_rule 8250:0xabc123... 5 5 both 5 ETH short-term
```

## CLI

Initialize DB:

```bash
opinotify-cli init-db
```

Upsert user:

```bash
opinotify-cli upsert-user --user-id 123 --chat-id 123 --timezone UTC
```

Add rule:

```bash
opinotify-cli add-rule \
  --user-id 123 \
  --market-id 8250 \
  --outcome-id 0xabc123 \
  --timeframe-sec 300 \
  --threshold-pct 5 \
  --direction both \
  --cooldown-sec 300 \
  --name "ETH Momentum"
```

List rules:

```bash
opinotify-cli list-rules --user-id 123
```

Inspect raw market payloads:

```bash
opinotify-cli inspect-market-data --page 1 --limit 20 --full-page-json --max-chars 20000
```

## Data Storage (SQLite)

Main tables:
- `users`
- `user_settings`
- `alert_rules`
- `alert_events`
- `bot_sessions`
- `market_index`
- `market_outcomes`

Schema migrations are applied automatically on startup.

## Troubleshooting

### `HTTP 429 Too Many Requests` from Telegram

Most common reasons:
- multiple bot instances polling `getUpdates` with the same token;
- request burst (inline/callback activity spikes).

What to check:
1. ensure only one polling process is running per bot token;
2. avoid parallel local runs with same `TELEGRAM_BOT_TOKEN`;
3. keep retry/backoff env vars (`TELEGRAM_RETRY_MIN_SEC`, `TELEGRAM_RETRY_MAX_SEC`) non-zero.

### `HTTP 502 Bad Gateway` from Telegram

Usually temporary Telegram-side issue. Service should recover on retry.

### New market appears on site but not in local browse yet

`market_index` is refreshed by `OPINION_MARKET_SYNC_INTERVAL_SEC`.  
Lower this interval if you need faster discovery.

## Project Docs

- [ARCHITECTURE.md](./ARCHITECTURE.md)
- [TELEGRAM_BOT_ARCHITECTURE.md](./TELEGRAM_BOT_ARCHITECTURE.md)
- [doc/README.md](./doc/README.md) (Opinion API/WS reference pack)

with love to opinion fam 🧡
