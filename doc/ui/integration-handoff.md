# Integration Handoff (Round 2)

## Контекст и цель
Сверка выполнена между текущим UI в `apps/web` и спецификацией из:
- `doc/ui/style-guide.md`
- `doc/ui/component-specs.md`
- `doc/ui/dashboard-wireframes.md`

Цель этого handoff: зафиксировать, что уже реализовано, и какие state-cases обязательно добавить, чтобы довести Alerts + Telegram Linking до production-потока с двусторонней синхронизацией (client <-> server + realtime).

## Текущее покрытие (реализовано сейчас)

### 1) Routing и shell
Реализовано:
- Есть базовые страницы: `/dashboard`, `/alerts`, `/settings/telegram`.
- Есть общий layout с top-nav.

Отклонение от спеки:
- В спецификации маршрутная модель: `/dashboard`, `/dashboard/alerts`, `/dashboard/alerts/telegram-linking`.
- Сейчас отсутствует вложенная IA/breadcrumb-структура для Alerts и Telegram Linking.

### 2) Компоненты из `apps/web`
Реализовано:
- `SyncStatusBadge` (базовый visual chip).
- `AlertForm` (создание алерта, базовая валидация и submitting-state).
- `AlertsTable` (таблица, empty-state, pause/enable, delete).
- Telegram settings panel (loading/success/no-data/error + generate link action).
- API + realtime clients как skeleton.

Отклонение от спеки:
- Не реализованы spec-компоненты: `AlertsFiltersBar`, `AlertsOverviewKpiStrip`, `TelegramLinkStatusCard`, `TelegramLinkStepper`, `TelegramCodeVerificationForm`, `TelegramInstructionsPanel`, `TelegramDeliveryActivityList`, `DisconnectTelegramModal`.
- Нет связки channel-chip -> переход в Telegram Linking.
- Нет production-state покрытия `loading/empty/error/offline/degraded` на уровне экранов по контракту.

### 3) Что уже есть по state-cases
`/alerts`:
- Есть local create flow.
- Есть empty state таблицы (`No alerts yet`).
- Есть row action states enabled/paused.

`/settings/telegram`:
- Есть `isLoading`.
- Есть `linked/not linked` (в бинарном виде).
- Есть generic error state.
- Есть состояние успешной генерации ссылки (`linkUrl`).

## Критичные разрывы для production двусторонней синхронизации

### P0. Унификация state-модели (обязательно)
Нужно выровнять типы и визуальные состояния с контрактом:
- Sync: `synced | delayed | reconnecting | offline | degraded` (сейчас другие значения и semantics).
- Telegram linking: `not_linked | pending_verification | linked | failed | disconnecting` (сейчас только boolean `linked`).
- Alert row status: `active | paused | triggered | failed` (сейчас только enabled/paused как boolean).

### P0. Lifecycle состояний для client <-> server мутаций
Для `create/pause/resume/delete alert`, `connect/verify/resend/disconnect telegram` обязательно добавить:
- `idle -> submitting -> success | error`.
- Optimistic update + rollback при API error.
- Disabled controls для повторных кликов во время pending.
- Локальный retry без потери пользовательского ввода.

### P0. Realtime + REST reconciliation (двусторонняя синхронизация)
Обязательные state-cases:
- `initial_snapshot_loading` (до первого консистентного snapshot).
- `realtime_connecting`, `realtime_open`, `realtime_reconnecting`, `realtime_offline`.
- `sync_delayed/degraded` при устаревании `lastSuccessAt`.
- Re-sync после reconnect: повторный fetch snapshot + merge событий.
- Дедупликация и защита от out-of-order событий (`event.ts <= known.ts` игнорируется).

### P0. Telegram Linking flow-machine
Обязательные переходы:
- `not_linked -> pending_verification -> linked`.
- `pending_verification -> failed` (invalid/expired/network/bot_blocked).
- `linked -> disconnecting -> not_linked`.

Обязательные под-состояния:
- `code_input_invalid`.
- `code_expired`.
- `resend_pending`.
- `verify_pending`.
- `disconnect_pending`.

### P1. Экранные состояния из wireframes/component-spec
`/dashboard/alerts`:
- `loading` (skeleton rows).
- `empty_by_filters` (отдельно от global empty).
- `api_error` + retry.
- `partial_delivery_outage` (warning chips per row).
- `bulk_selection_active` + sticky bulk bar.

`/dashboard/alerts/telegram-linking`:
- `status_card_loading`.
- `pending_verification` с таймером и блокировкой по expiry.
- `failed` с reason-code (`invalid_code`, `code_expired`, `too_many_attempts`, `bot_blocked`, `network_error`).
- Activity list: `loading/empty/error`.

### P1. Консистентность между экранами
После успешной/неуспешной операции Telegram state должен одновременно обновляться на:
- Dashboard KPI/Status.
- Alerts row/channel chips.
- Telegram Linking screen.

Нужно добавить единый client-store или query-cache стратегию, чтобы не было расхождений между экранами при навигации и reconnect.

## Рекомендуемая интеграционная последовательность
1. Перестроить маршруты на spec-структуру `/dashboard/alerts/*`.
2. Ввести shared domain types (из `doc/ui/component-specs.md`) и state machine для Telegram linking.
3. Добавить query-param driven filters/sort в Alerts.
4. Подключить realtime reconciliation + unified sync badge semantics.
5. Дособрать недостающие UI-компоненты и состояния (loading/empty/error/offline/degraded) по каждому экрану.

## Acceptance Criteria (short)

### Alerts (`/dashboard/alerts`)
1. Экран покрывает `loading`, `empty`, `empty_by_filters`, `error`, `offline/degraded` без потери управления фильтрами.
2. Фильтры/сортировка синхронизированы с URL и восстанавливаются после refresh.
3. Любая row mutation (pause/resume/delete) показывает pending-state и корректно откатывается при ошибке API.
4. Channel state `Telegram: not linked` ведет на `/dashboard/alerts/telegram-linking`.
5. При reconnect realtime список не дублирует и не “откатывает назад” более свежие локальные данные.

### Telegram Linking (`/dashboard/alerts/telegram-linking`)
1. Отображаются все business states: `not_linked`, `pending_verification`, `linked`, `failed`, `disconnecting`.
2. Код подтверждения: только `[A-Z0-9]`, длина 6, submit недоступен до валидного значения.
3. При `expiresAt` форма блокируется и доступен `Resend code` без потери контекста шага.
4. Ошибки `invalid_code/code_expired/bot_blocked/network_error` показываются явным reason + recovery action.
5. После успешного подтверждения и test message статус становится `linked` и синхронно отражается на Alerts и Dashboard.
