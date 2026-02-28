# Dashboard Alerts Telegram Linking Component Specs

## Scope
Контракты UI-компонентов для маршрутов:
- `/dashboard`
- `/dashboard/alerts`
- `/dashboard/alerts/telegram-linking`

Формат: React + Next.js + TypeScript. Компоненты ориентированы на presentation layer.

## Global Requirements
- Поддержка `className` и `data-testid`.
- Поддержка `loading`, `empty`, `error` состояний там, где применимо.
- Никакой API-логики внутри визуальных компонентов.
- Все действия наружу через callback props.
- Все интерактивные элементы поддерживают keyboard navigation.

## Shared Domain Types
```ts
export type SyncState = 'synced' | 'delayed' | 'reconnecting' | 'offline' | 'degraded';

export type TelegramLinkState =
  | 'not_linked'
  | 'pending_verification'
  | 'linked'
  | 'failed'
  | 'disconnecting';

export type TelegramLinkErrorCode =
  | 'invalid_code'
  | 'code_expired'
  | 'too_many_attempts'
  | 'bot_blocked'
  | 'network_error'
  | 'unknown';

export interface TelegramAccountMeta {
  telegramUserId: string;
  username?: string;
  linkedAt?: number; // unix ms
  lastDeliveryAt?: number; // unix ms
}

export interface TelegramActivityItem {
  id: string;
  ts: number; // unix ms
  type: 'verification_code_sent' | 'verification_success' | 'test_message_sent' | 'delivery_failed';
  message: string;
  severity: 'info' | 'success' | 'warning' | 'error';
}
```

---

## 1) `SyncStatusBadge`

### Role
Глобальный индикатор состояния синхронизации для top bar и ключевых секций.

### Props
```ts
export interface SyncStatusBadgeProps {
  state: SyncState;
  latencyMs?: number;
  lastSuccessAt?: number;
  compact?: boolean;
  showTimestamp?: boolean;
  onRetry?: () => void;
  className?: string;
  'data-testid'?: string;
}
```

### UX Behavior
- `synced`: success token + latency.
- `delayed/degraded`: warning token + tooltip с `lastSuccessAt`.
- `offline`: danger token + `Retry` (если передан `onRetry`).
- `reconnecting`: neutral token + spinner.

### Accessibility
- `role="status"`, `aria-live="polite"`.

---

## 2) `AlertsOverviewKpiStrip`

### Role
KPI-блок на `/dashboard` для состояния alert-системы.

### Props
```ts
export interface AlertsOverviewKpiValue {
  key: 'active_alerts' | 'triggered_24h' | 'failed_deliveries' | 'telegram_link_state';
  label: string;
  value: string;
  trend?: 'up' | 'down' | 'flat';
  status?: 'neutral' | 'success' | 'warning' | 'danger';
  href?: string;
}

export interface AlertsOverviewKpiStripProps {
  items: AlertsOverviewKpiValue[];
  loading?: boolean;
  error?: string | null;
  onItemClick?: (key: AlertsOverviewKpiValue['key']) => void;
  className?: string;
  'data-testid'?: string;
}
```

### UX Behavior
- Карточка `failed_deliveries` при клике ведет на alerts с фильтром failed.
- KPI `telegram_link_state` должен отражать `TelegramLinkState` текстом.

---

## 3) `AlertsFiltersBar`

### Role
Фильтрация и сортировка списка алертов на `/dashboard/alerts`.

### Props
```ts
export type AlertsSortField = 'updated_at' | 'trigger_count' | 'status';
export type AlertsSortOrder = 'asc' | 'desc';

export interface AlertsFiltersValue {
  query?: string;
  statuses?: Array<'active' | 'paused' | 'triggered' | 'failed'>;
  markets?: string[];
  channels?: Array<'telegram' | 'in_app' | 'email'>;
}

export interface AlertsFiltersBarProps {
  value: AlertsFiltersValue;
  sort: { field: AlertsSortField; order: AlertsSortOrder };
  loading?: boolean;
  onChange: (next: AlertsFiltersValue) => void;
  onSortChange: (next: { field: AlertsSortField; order: AlertsSortOrder }) => void;
  onReset?: () => void;
  onOpenCreate?: () => void;
  className?: string;
  'data-testid'?: string;
}
```

### UX Behavior
- Контролы синхронизируются с query params.
- На mobile фильтры открываются как full-screen sheet.

---

## 4) `AlertsTable`

### Role
Таблица алертов c row actions и bulk-операциями.

### Props
```ts
export type AlertRowStatus = 'active' | 'paused' | 'triggered' | 'failed';

export interface AlertRow {
  id: string;
  marketId: string;
  marketLabel: string;
  conditionLabel: string;
  channels: Array<'telegram' | 'in_app' | 'email'>;
  status: AlertRowStatus;
  triggerCount: number;
  lastTriggeredAt?: number;
  telegramChannelState?: TelegramLinkState;
}

export interface AlertsTableProps {
  rows: AlertRow[];
  selectedIds?: string[];
  loading?: boolean;
  error?: string | null;
  onSelectionChange?: (ids: string[]) => void;
  onEdit?: (id: string) => void;
  onPause?: (id: string) => void;
  onResume?: (id: string) => void;
  onDelete?: (id: string) => void;
  onBulkPause?: (ids: string[]) => void;
  onBulkDelete?: (ids: string[]) => void;
  onOpenTelegramLinking?: () => void;
  className?: string;
  'data-testid'?: string;
}
```

### UX Behavior
- Если `telegramChannelState === 'not_linked'`, row показывает action `Link Telegram`.
- `onOpenTelegramLinking` вызывается из channel chip/action.
- При `rows.length > 100` обязателен virtualization режим.

### Accessibility
- Явные `aria-label` для row actions с названием рынка.

---

## 5) `TelegramLinkStatusCard`

### Role
Верхняя карточка статуса интеграции на `/dashboard/alerts/telegram-linking`.

### Props
```ts
export interface TelegramLinkStatusCardProps {
  state: TelegramLinkState;
  account?: TelegramAccountMeta | null;
  errorCode?: TelegramLinkErrorCode;
  errorMessage?: string;
  loading?: boolean;
  onConnect?: () => void;
  onDisconnect?: () => void;
  onRetry?: () => void;
  className?: string;
  'data-testid'?: string;
}
```

### UX Behavior
- `not_linked`: CTA `Connect Telegram`.
- `pending_verification`: warning state + описание next step.
- `linked`: success state + username + `linkedAt`.
- `failed`: error copy + `Try again`.
- `disconnecting`: disabled actions + inline spinner.

---

## 6) `TelegramLinkStepper`

### Role
Визуализация прогресса linking flow.

### Props
```ts
export type TelegramLinkStep = 'open_bot' | 'enter_code' | 'confirm_test_message';

export interface TelegramLinkStepperProps {
  current: TelegramLinkStep;
  completed?: TelegramLinkStep[];
  disabled?: boolean;
  orientation?: 'horizontal' | 'vertical';
  onStepClick?: (step: TelegramLinkStep) => void;
  className?: string;
  'data-testid'?: string;
}
```

### UX Behavior
- На desktop: horizontal.
- На mobile: horizontal-scroll.
- Будущие шаги не кликабельны без выполнения предыдущих.

---

## 7) `TelegramCodeVerificationForm`

### Role
Ввод и подтверждение одноразового кода.

### Props
```ts
export interface TelegramCodeVerificationFormProps {
  codeLength?: number; // default 6
  value?: string;
  expiresAt?: number; // unix ms
  submitting?: boolean;
  canResend?: boolean;
  error?: string | null;
  onChange?: (next: string) => void;
  onSubmit: (code: string) => Promise<void> | void;
  onResend?: () => Promise<void> | void;
  onOpenBot?: () => void;
  className?: string;
  'data-testid'?: string;
}
```

### UX Behavior
- При вставке полного кода он распределяется по 6 ячейкам.
- Разрешены только алфавитно-цифровые символы, регистр не важен.
- `Submit` disabled, пока код неполный или форма `submitting`.
- По истечении `expiresAt` форма блокируется и активируется `Resend code`.

### Validation
- Длина кода строго 6.
- Пустой или невалидный код: inline error + summary сверху формы.

### Accessibility
- Ячейки кода должны иметь осмысленные labels (`Code character 1..6`).
- Ошибка привязана через `aria-describedby`.

---

## 8) `TelegramInstructionsPanel`

### Role
Левая колонка с инструкциями, безопасностью и troubleshooting.

### Props
```ts
export interface TelegramInstructionsPanelProps {
  currentStep: TelegramLinkStep;
  state: TelegramLinkState;
  className?: string;
  'data-testid'?: string;
}
```

### UX Behavior
- Контент меняется по текущему шагу.
- Troubleshooting отображается в accordion.

---

## 9) `TelegramDeliveryActivityList`

### Role
Лента последних событий доставки и верификации.

### Props
```ts
export interface TelegramDeliveryActivityListProps {
  items: TelegramActivityItem[];
  loading?: boolean;
  error?: string | null;
  onRetry?: () => void;
  className?: string;
  'data-testid'?: string;
}
```

### UX Behavior
- Сортировка по `ts desc`.
- На mobile: card list.
- На desktop: compact table/list.

### States
- Empty: `No recent Telegram activity`.
- Error: inline banner + retry.

---

## 10) `DisconnectTelegramModal`

### Role
Подтверждение отключения Telegram канала.

### Props
```ts
export interface DisconnectTelegramModalProps {
  open: boolean;
  alertCountUsingTelegram: number;
  submitting?: boolean;
  onConfirm: () => Promise<void> | void;
  onCancel: () => void;
  className?: string;
  'data-testid'?: string;
}
```

### UX Behavior
- Показывает impact copy: сколько алертов потеряют Telegram delivery.
- Confirm action destructive и требует явного фокуса на кнопке `Disconnect`.

---

## Next.js Integration Contract

### Route Structure
```txt
app/
  dashboard/
    page.tsx
    alerts/
      page.tsx
      telegram-linking/
        page.tsx
```

### Server/Client Split
1. `page.tsx` получает initial data на сервере.
2. Интерактивные блоки (`AlertsTable`, `TelegramCodeVerificationForm`, `DisconnectTelegramModal`) реализуются как client components.
3. URL фильтров управляется через `useSearchParams` и `router.replace`.

### State Boundaries
- Сервер: initial fetch, SEO/metadata.
- Клиент: форма кода, таймеры, локальный step-state, optimistic row updates.

### Error Strategy
- Recoverable ошибки показываются inline рядом с блоком.
- Критичные ошибки интеграции дублируются в `TelegramLinkStatusCard`.
- Toast только для transient-success событий (`Code resent`, `Test message sent`).

## QA Checklist
1. Все компоненты покрывают `loading/empty/error`.
2. Keyboard-only сценарий linking flow проходит end-to-end.
3. Статусы Telegram консистентны между `/dashboard`, `/dashboard/alerts`, `/dashboard/alerts/telegram-linking`.
4. URL фильтры алертов восстанавливаются после refresh.
5. Нет лишних ререндеров списка при обновлении одной строки.
