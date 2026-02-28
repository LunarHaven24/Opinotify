# Dashboard Alerts Telegram Linking Wireframes

## Scope
Экранная спецификация для маршрутов:
- `/dashboard`
- `/dashboard/alerts`
- `/dashboard/alerts/telegram-linking`

Документ ориентирован на реализацию в Next.js App Router.

## Navigation & IA
- Основной путь пользователя: `Dashboard -> Alerts -> Telegram Linking`.
- Breadcrumbs на дочерних экранах:
  - Alerts: `Dashboard / Alerts`
  - Telegram Linking: `Dashboard / Alerts / Telegram Linking`
- Active nav state синхронизируется с URL.

## Shared Shell

### Desktop (1024+)
```
+--------------------------------------------------------------------------------+
| Top Bar: Logo | Search | Workspace | SyncStatusBadge | Notifications | Profile  |
+--------------------------------------------------------------------------------+
| Side Nav (72px) | Content Area (12-col grid)                                   |
|                 |                                                                |
+--------------------------------------------------------------------------------+
```

### Mobile (<768)
- Top bar: `Page title + SyncStatusBadge + Menu`.
- Bottom nav: `Dashboard`, `Alerts`, `Settings`.
- Sticky primary action только на соответствующих экранах.

## Screen A: `/dashboard`

### Goal
Дать быстрый вход в мониторинг и управление alert-системой.

### Desktop Wireframe
```
+--------------------------------------------------------------------------------+
| Header: Dashboard | Date range | Last update                                   |
+--------------------------------------------------------------------------------+
| KPI Row: Active Alerts | Triggered 24h | Failed Deliveries | Telegram Status       |
+--------------------------------------------------------------------------------+
| Left (8 cols): Market/Alert overview chart     | Right (4 cols): Action rail     |
|                                                 | - Create Alert                    |
|                                                 | - Open Alerts Center              |
|                                                 | - Telegram Link status card       |
+--------------------------------------------------------------------------------+
| Recent Alert Activity (table, 100% width)                                        |
+--------------------------------------------------------------------------------+
```

### Mobile Wireframe
```
Header
KPI horizontal scroll
Telegram status compact card
Recent activity cards
Sticky CTA: Create Alert
```

### UX Rules
- CTA `Open Alerts Center` всегда выше fold.
- `Telegram Status` карточка всегда отображает текущее состояние интеграции.
- Ошибки доставки в KPI кликабельны и ведут с фильтром на `/dashboard/alerts?status=failed`.

### States
- Loading: skeleton KPI + skeleton activity list.
- Empty activity: text + CTA `Create first alert`.
- Degraded sync: persistent banner + active Retry.

## Screen B: `/dashboard/alerts`

### Goal
Управлять жизненным циклом алертов и каналами доставки.

### Desktop Wireframe
```
+--------------------------------------------------------------------------------+
| Header: Alerts | Search | Filters | Bulk actions | Create Alert                 |
+--------------------------------------------------------------------------------+
| Filter chips row: Status | Market | Channel | Trigger count | Last triggered      |
+--------------------------------------------------------------------------------+
| Alerts table (12 cols):                                                           |
| [ ] Market | Condition | Channels | Status | Triggered | Last trigger | Actions  |
+--------------------------------------------------------------------------------+
| Sticky footer bulk bar (appears on multi-select)                                 |
+--------------------------------------------------------------------------------+
| Right drawer (on demand): Create/Edit AlertForm                                  |
+--------------------------------------------------------------------------------+
```

### Mobile Wireframe
```
Header + filter button
Filter sheet (full-screen)
Alert cards (stacked)
Bottom sticky: Create Alert
Bulk actions in bottom sheet
```

### UX Rules
- Multi-select включает bulk bar без перезагрузки списка.
- `Channel` chip `Telegram: not linked` открывает `/dashboard/alerts/telegram-linking`.
- Сортировка и фильтры сохраняются в URL (`?status=active&channel=telegram`).
- Delete подтверждается modal с названием рынка.

### States
- Loading: 12 skeleton rows.
- Empty by filters: CTA `Reset filters`.
- API error: inline error panel + retry button.
- Partial delivery outage: warning chips у затронутых rows.

## Screen C: `/dashboard/alerts/telegram-linking`

### Goal
Безошибочно привязать Telegram как alert-канал и подтвердить работоспособность.

### Desktop Wireframe
```
+--------------------------------------------------------------------------------+
| Header: Telegram Linking | Breadcrumbs | Back to Alerts                         |
+--------------------------------------------------------------------------------+
| Integration Status Card (full width): status chip | linked account | last sync   |
+--------------------------------------------------------------------------------+
| Stepper (3 шага): [1 Open bot] [2 Enter one-time code] [3 Confirm test message] |
+-------------------------------------------+------------------------------------+
| Left panel (7 cols):                      | Right panel (5 cols):              |
| - Instructions per current step           | - Deep link button to bot          |
| - Security notes                          | - One-time code input (6 chars)    |
| - Troubleshooting accordion               | - Timer + resend                    |
|                                           | - Confirm / Disconnect actions      |
+-------------------------------------------+------------------------------------+
| Recent Delivery Activity (table/list)                                            |
+--------------------------------------------------------------------------------+
```

### Mobile Wireframe
```
Header + breadcrumbs (compact)
Status card
Horizontal stepper
Instruction accordion
Code form card
Actions: Confirm / Resend / Disconnect
Recent activity cards
```

### UX Rules
- Статус карточки закреплен сверху при скролле на desktop.
- Кнопка `Open Telegram Bot` открывает `t.me/...` deep link в новой вкладке.
- Код допускает вставку целиком и авторазбивку по ячейкам.
- По успешному подтверждению обязателен `Send test message`; только после успеха state = `linked`.
- `Disconnect` показывает последствия: отключение Telegram из channels во всех алертах.

### Business States
1. `not_linked`
- Primary CTA: `Connect Telegram`
- Stepper активен с шага 1.

2. `pending_verification`
- Активен шаг 2, таймер истечения кода, доступен `Resend code`.

3. `linked`
- Success state + account metadata + action `Disconnect`.

4. `failed`
- Ошибка с явным reason (`code_expired`, `invalid_code`, `bot_blocked`), CTA `Try again`.

### Validation & Error Handling
- Код: только `[A-Z0-9]`, длина 6, case-insensitive.
- `Confirm` disabled до валидного кода.
- Если таймер истек во время ввода: поле блокируется и показывается CTA `Resend code`.
- Network error: non-blocking inline alert + повторная попытка без потери введенного кода.

## Cross-Screen Responsive Rules
- Не более 2 колонок контента на tablet, 1 колонка на mobile.
- Все primary CTA на mobile находятся в нижней половине экрана.
- Виртуализация списков включается при 100+ строках.

## Screen-to-Screen Transitions
- `/dashboard` -> `/dashboard/alerts` через CTA `Open Alerts Center`.
- `/dashboard/alerts` -> `/dashboard/alerts/telegram-linking` через channel status chip.
- После успешного linking: редирект на `/dashboard/alerts?channel=telegram&state=linked` (или back navigation, если пользователь пришел оттуда).

## Acceptance Criteria (UI/UX)
1. Пользователь может пройти linking flow за <= 90 секунд без внешних инструкций.
2. На каждом экране есть явные `loading`, `empty`, `error`, `offline/degraded` состояния.
3. Telegram integration status читается в пределах 1 секунды визуального сканирования.
4. Нет layout shift при обновлении таблиц/статусов.
5. Keyboard-only пользователь проходит flow подтверждения кода и disconnect.
