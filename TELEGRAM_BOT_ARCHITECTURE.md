# Telegram Bot Architecture (Opinotify)

## Цель

Дать каждому пользователю персональные настройки алертов и удобный интерфейс управления ими прямо в Telegram.

## Что считается "настройками пользователя"

1. Глобальные настройки аккаунта:
- `default_timeframe_sec`
- `default_threshold_pct`
- `default_direction` (`up|down|both`)
- `notifications_enabled`
- `quiet_hours` (опционально)
- `timezone`

2. Набор правил алертов:
- одно правило = `market_scope + timeframe + threshold + direction + cooldown + is_active`

## Архитектурные компоненты

1. `telegram-bot-service`
- Принимает апдейты Telegram (`/start`, `/settings`, callbacks).
- Ведёт FSM-сессии редактирования.
- Вызывает backend API для сохранения настроек и правил.

2. `api-service`
- Хранит пользователей, настройки, правила.
- Отдаёт данные для экранов бота.

3. `alert-engine`
- Считывает правила.
- Генерирует события срабатывания.

4. `notification-worker`
- Отправляет сообщения в Telegram.
- Делает retry/backoff и фиксирует delivery status.

## Ключевые команды бота

1. `/start`
- Регистрирует пользователя (`tg_user_id`, `chat_id`).
- Создаёт настройки по умолчанию.

2. `/settings`
- Показывает текущие параметры и кнопки изменения:
- `Таймфрейм`, `%`, `Направление`, `Тихие часы`, `Уведомления`.

3. `/rules`
- Список правил пользователя.
- Действия: `Добавить`, `Изменить`, `Пауза`, `Удалить`.

4. `/add_rule`
- Пошаговый wizard создания правила.

5. `/pause` и `/resume`
- Глобально выключить/включить уведомления.

## FSM (состояния диалога)

1. `idle`
2. `editing_setting_timeframe`
3. `editing_setting_threshold`
4. `editing_setting_direction`
5. `creating_rule_market_scope`
6. `creating_rule_timeframe`
7. `creating_rule_threshold`
8. `creating_rule_direction`
9. `creating_rule_cooldown`
10. `editing_rule_select`

Состояние хранится в `bot_sessions` с TTL, чтобы незавершённый диалог не зависал навсегда.

## Минимальные API методы

1. `POST /v1/users/telegram/upsert`
2. `GET /v1/users/{user_id}/settings`
3. `PATCH /v1/users/{user_id}/settings`
4. `GET /v1/users/{user_id}/rules`
5. `POST /v1/users/{user_id}/rules`
6. `PATCH /v1/users/{user_id}/rules/{rule_id}`
7. `DELETE /v1/users/{user_id}/rules/{rule_id}`

## Валидация значений

1. `timeframe_sec`: `60..604800`
2. `threshold_pct`: `0.1..100`
3. `direction`: `up|down|both`
4. `cooldown_sec`: `>=60`

## Что нужно сделать, чтобы у каждого были свои настройки

1. Ввести таблицы `users`, `user_settings`, `alert_rules`, `bot_sessions`.
2. На `/start` всегда делать `upsert` пользователя и создавать default settings.
3. Привязать все операции к `user_id`, полученному по `tg_user_id`.
4. Любое изменение в боте сохранять сразу в БД через API.
5. Alert-engine должен фильтровать и применять правила строго по `user_id`.
6. В уведомлении указывать `rule_id`, чтобы можно было быстро редактировать правило кнопкой.

## Формат уведомления

Пример:

`BTC Election Market\nЦена: 0.41 -> 0.47 (+14.63%) за 15m\nПравило: #r_128 (>= 10%, both)`

Кнопки:
- `Изменить правило`
- `Пауза 1ч`
- `Отключить это правило`

## Порядок внедрения

1. Схема БД и миграции.
2. CRUD API настроек/правил.
3. Telegram bot `/start`, `/settings`, `/rules`, `/add_rule`.
4. Интеграция alert-engine с `alert_rules`.
5. Notification worker + retry + метрики.
