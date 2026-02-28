# Opinotify Architecture

## Goal

Send user-specific alerts when market price changes by at least `threshold_percent` within user-defined `timeframe`.

## High-level services

1. `market-ingestor`
- Pulls full market list from OpenAPI.
- Maintains WS subscriptions for all active markets.
- Emits normalized price events.

2. `price-store`
- Keeps latest price per market.
- Stores time-windowed price points for alert calculations.
- In production: Redis (hot state) + Postgres/ClickHouse (history).

3. `alert-engine`
- Maintains user rules: `{user_id, market_scope, timeframe_sec, threshold_pct, direction}`.
- For each event computes `% change` against baseline at `now - timeframe`.
- Triggers alert events with cooldown/idempotency.

4. `notification-service`
- Delivers alerts (Telegram, Webhook, Email, Push).
- Retries and dead-letter handling.

5. `api-service`
- CRUD for user subscriptions/rules.
- User auth and rate limiting.
- Read endpoints for current market state and triggered alerts.

6. `telegram-bot-service`
- Handles Telegram updates (webhook or long polling).
- Provides user commands and settings menus.
- Calls `api-service` to read/update user preferences and rules.
- Sends alert notifications to user chats.

## Data model (target)

1. `markets`
- `market_id` (PK)
- `topic_id/root_market_id`
- `status`, `created_at`, `updated_at`

2. `market_prices`
- `market_id`
- `ts`
- `price`
- index: `(market_id, ts)`

3. `alert_rules`
- `rule_id` (PK)
- `user_id`
- `market_filter` (all / list / topic)
- `timeframe_sec`
- `threshold_pct`
- `direction` (`up`, `down`, `both`)
- `cooldown_sec`
- `is_active`

4. `alert_events`
- `event_id` (PK)
- `rule_id`
- `user_id`
- `market_id`
- `price_from`, `price_to`, `change_pct`
- `triggered_at`, `delivery_status`

5. `users`
- `user_id` (PK, internal UUID)
- `tg_user_id` (unique)
- `tg_chat_id`
- `locale`
- `timezone`
- `created_at`, `updated_at`

6. `user_settings`
- `user_id` (FK -> users)
- `default_timeframe_sec`
- `default_threshold_pct`
- `default_direction` (`up`, `down`, `both`)
- `notifications_enabled`
- `quiet_hours_start`, `quiet_hours_end`
- `updated_at`

7. `bot_sessions`
- `session_id` (PK)
- `user_id`
- `state` (FSM state name)
- `payload_json` (temporary values while user edits settings)
- `expires_at`

## Event flow

1. Ingestor receives WS event and normalizes `{market_id, ts, price}`.
2. Price store updates latest value + rolling window.
3. Alert engine evaluates only rules affected by `market_id`.
4. On trigger, emits `alert_event` to queue.
5. Notification service consumes queue and sends messages.
6. Telegram bot delivers message to `tg_chat_id` and records delivery status.

## Telegram bot UX flow

1. `/start`
- Register user by `tg_user_id` and `tg_chat_id`.
- Create default `user_settings` and optional default alert rule.

2. `/settings`
- Show current settings.
- Inline buttons: `Timeframe`, `% Threshold`, `Direction`, `Quiet Hours`, `Notifications`.

3. Settings update flow
- User selects setting via button.
- Bot switches FSM state in `bot_sessions`.
- User sends new value or picks preset.
- Bot validates input and writes to `user_settings` (or selected `alert_rule`).
- Bot confirms update and offers `Back to settings`.

4. `/rules`
- Show paginated list of rules.
- Buttons: `Add`, `Edit`, `Pause`, `Delete`.

5. `/add_rule`
- Step-by-step wizard:
- choose market scope (`all`, `topic`, `market list`),
- choose timeframe,
- choose threshold,
- choose direction,
- choose cooldown.

## Bot command contract

1. `/start` -> init account and defaults.
2. `/help` -> command list and examples.
3. `/settings` -> open global user settings menu.
4. `/rules` -> list existing alert rules.
5. `/add_rule` -> create new alert rule.
6. `/pause` -> disable all notifications.
7. `/resume` -> enable notifications.
8. `/status` -> quick health and active rule count.

## API contract between bot and backend

1. `POST /v1/users/telegram/upsert`
- Input: `tg_user_id`, `tg_chat_id`, `locale`.
- Output: `user_id`, `settings`.

2. `GET /v1/users/{user_id}/settings`
3. `PATCH /v1/users/{user_id}/settings`

4. `GET /v1/users/{user_id}/rules`
5. `POST /v1/users/{user_id}/rules`
6. `PATCH /v1/users/{user_id}/rules/{rule_id}`
7. `DELETE /v1/users/{user_id}/rules/{rule_id}`

8. `POST /v1/users/{user_id}/notifications/pause`
9. `POST /v1/users/{user_id}/notifications/resume`

## Validation rules for user settings

1. `timeframe_sec` allowed range: `60..604800` (1 minute..7 days).
2. `threshold_pct` allowed range: `0.1..100`.
3. `direction` must be `up|down|both`.
4. `cooldown_sec` must be `>= 60`.
5. `quiet_hours` validated in user timezone.

## What must be implemented next (Telegram)

1. Bot transport layer (aiogram) with update dispatcher.
2. Auth mapping: Telegram identity -> internal `user_id`.
3. FSM-based settings editor (`/settings`, `/add_rule`, `/rules` actions).
4. Backend API methods for settings and rule CRUD.
5. Alert delivery worker to Telegram with retry and rate-limit handling.
6. Audit logs for setting changes (`who`, `when`, `old->new`).
7. Integration tests for command flows and settings persistence.

## Scalability strategy

1. Split markets into shards by `market_id % N`.
2. Run `N` ingestor workers; each owns a subscription shard.
3. Partition alert processing by `market_id` for cache locality.
4. Use queue (Kafka/Rabbit/Redis Streams) between ingestion and alerting.

## Reliability controls

1. WS reconnect with exponential backoff + forced resubscribe.
2. Idempotency key: `rule_id + market_id + bucket(timeframe)`.
3. Cooldown per rule/market to prevent spam.
4. Monitoring: ingest lag, reconnect count, trigger rate, notify failure rate.

## Delivery roadmap

1. Phase 1 (implemented): full-market ingestion + runtime state.
2. Phase 2: persistent `users`, `settings`, `rules` API + in-memory alert engine.
3. Phase 3: Telegram bot service with FSM settings and rule management.
4. Phase 4: notifier workers + retries + delivery metrics.
5. Phase 5: multi-worker sharding + queue + dashboards.
