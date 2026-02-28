# Dashboard Alerts Telegram Linking UI Style Guide

## Scope
Документ описывает production-ready визуальную систему для маршрутов:
- `/dashboard`
- `/dashboard/alerts`
- `/dashboard/alerts/telegram-linking`

Цель: единый, быстрый и предсказуемый UX для мониторинга алертов и привязки Telegram-канала доставки.

## UI Direction
**Концепт: Control Room Ledger**
- База: плотный нейтральный dark-интерфейс для длительной работы.
- Акценты: только для действий, статусов и рисков (`primary`, `success`, `danger`, `warning`).
- Композиция: высокая информационная плотность, чистая иерархия, минимум декоративного шума.
- Визуальная подпись: моноширинные метрики + статусные чипы + stepper для linking flow.

## Design Principles
1. Статус интеграции всегда виден без скролла.
2. Любой критичный state читается не только цветом (иконка + текст).
3. Формы линковки дают мгновенную валидацию и ясный recovery path.
4. Все размеры, цвета, состояния и motion выражены токенами.
5. Компоненты не кодируют бизнес-логику и готовы к повторному использованию.

## Design Tokens

### Colors
#### Base
| Token | Value | Usage |
|---|---|---|
| `--bg-canvas` | `#0A0F17` | Фон приложения |
| `--bg-surface-1` | `#121A26` | Основные панели |
| `--bg-surface-2` | `#182334` | Secondary зоны (таблицы, формы) |
| `--bg-elevated` | `#1F2C40` | Drawer, popover, sticky-панели |
| `--border-subtle` | `#2A3A53` | Контуры по умолчанию |
| `--border-strong` | `#3C5578` | Активные границы |
| `--text-primary` | `#EAF1FC` | Основной текст |
| `--text-secondary` | `#B4C3DA` | Вторичный текст |
| `--text-muted` | `#8395B2` | Подписи и helper text |
| `--text-inverse` | `#0A0F17` | Текст на ярких плашках |

#### Semantic
| Token | Value | Usage |
|---|---|---|
| `--accent-primary` | `#3FA0FF` | Primary CTA, active tab |
| `--accent-primary-strong` | `#2187E8` | Pressed state |
| `--accent-primary-soft` | `rgba(63, 160, 255, 0.18)` | Hover background |
| `--state-success` | `#2CCB95` | Linked, success action |
| `--state-danger` | `#FF5F7A` | Disconnect risk, errors |
| `--state-warning` | `#F4B357` | Expiring code, delayed sync |
| `--state-info` | `#5EC8FF` | Informational status |
| `--state-neutral` | `#8FA1BE` | Disabled / idle |
| `--focus-ring` | `#92CCFF` | Keyboard focus outline |
| `--overlay-scrim` | `rgba(7, 11, 17, 0.74)` | Modal overlay |

#### Telegram-specific
| Token | Value | Usage |
|---|---|---|
| `--tg-brand` | `#229ED9` | Bot link badge/icon accent |
| `--tg-brand-soft` | `rgba(34, 158, 217, 0.16)` | Telegram card highlight |
| `--code-bg` | `#101A2A` | One-time code input background |
| `--code-border-active` | `#6EC6FF` | Active code input outline |

### Typography
#### Font Families
- Display headings: `Sora` (600, 700)
- Body/UI: `IBM Plex Sans` (400, 500, 600)
- Data/code/time: `JetBrains Mono` (500, 600)

#### Type Scale
| Token | Font | Size/Line | Weight | Usage |
|---|---|---|---|---|
| `--type-page-title` | Sora | `30/36` | 700 | Заголовки экранов |
| `--type-section-title` | Sora | `22/28` | 600 | Заголовки секций |
| `--type-panel-title` | IBM Plex Sans | `18/24` | 600 | Заголовки карточек |
| `--type-body-md` | IBM Plex Sans | `14/20` | 400 | Основной текст |
| `--type-body-sm` | IBM Plex Sans | `13/18` | 400 | Вторичный текст |
| `--type-label-xs` | IBM Plex Sans | `11/14` | 500 | Meta labels |
| `--type-number-md` | JetBrains Mono | `14/20` | 500 | Метрики и threshold |
| `--type-number-lg` | JetBrains Mono | `20/24` | 600 | Ключевые значения |

#### Rules
- `label-xs` всегда uppercase, `letter-spacing: 0.04em`.
- Внутри одной панели максимум 3 активных размера шрифта.
- Временные метки и коды подтверждения всегда моноширинные.

### Spacing, Radius, Shadow
#### Spacing (4pt base)
| Token | Value |
|---|---|
| `--space-1` | `4px` |
| `--space-2` | `8px` |
| `--space-3` | `12px` |
| `--space-4` | `16px` |
| `--space-5` | `20px` |
| `--space-6` | `24px` |
| `--space-8` | `32px` |
| `--space-10` | `40px` |
| `--space-12` | `48px` |

#### Radius
| Token | Value | Usage |
|---|---|---|
| `--radius-sm` | `8px` | Input, chips |
| `--radius-md` | `12px` | Cards |
| `--radius-lg` | `16px` | Panels, sheets |
| `--radius-pill` | `999px` | Badges |

#### Elevation
| Token | Value |
|---|---|
| `--shadow-1` | `0 1px 2px rgba(0,0,0,.35)` |
| `--shadow-2` | `0 10px 26px rgba(0,0,0,.36)` |
| `--shadow-focus` | `0 0 0 3px color-mix(in srgb, var(--focus-ring) 42%, transparent)` |

### Breakpoints & Grid
| Breakpoint | Width | Grid |
|---|---|---|
| `mobile` | `0-767` | 4 columns, 12px gutter, 16px padding |
| `tablet` | `768-1023` | 8 columns, 16px gutter, 20px padding |
| `desktop` | `1024-1439` | 12 columns, 20px gutter, 24px padding |
| `wide` | `1440+` | 12 columns, 24px gutter, max-width 1360px |

## Interaction States
| State | Rule |
|---|---|
| Default | `bg-surface-*`, `border-subtle` |
| Hover | `accent-primary-soft` 6-10% или `border-strong` |
| Pressed | затемнение фона 8% + `accent-primary-strong` |
| Focus-visible | `2px` outline `focus-ring` + `shadow-focus` |
| Disabled | `opacity: 0.45`, `pointer-events: none` |
| Loading | skeleton shimmer `1200ms linear infinite` |
| Success | icon + text + `state-success` badge |
| Error | inline error block + retry action |

### Telegram Linking State Map
| Business State | Visual |
|---|---|
| `not_linked` | neutral chip + primary CTA `Connect Telegram` |
| `pending_verification` | warning chip + code timer + `Resend code` |
| `linked` | success chip + username + linked timestamp |
| `failed` | danger chip + error details + `Try again` |
| `disconnecting` | disabled controls + spinner in CTA |

## Motion Tokens
| Token | Value |
|---|---|
| `--motion-fast` | `120ms` |
| `--motion-base` | `180ms` |
| `--motion-slow` | `280ms` |
| `--ease-standard` | `cubic-bezier(0.2, 0, 0, 1)` |
| `--ease-emphasis` | `cubic-bezier(0.2, 0.8, 0.2, 1)` |

Rules:
- Разрешены: reveal панелей, hover/focus feedback, смена step states.
- Запрещены: layout-shift анимации в таблицах алертов и в кодовом инпуте.

## Accessibility Baseline
- Контраст текста минимум `4.5:1`.
- Все статусы содержат иконку + текст.
- Все интерактивные элементы достижимы через keyboard и имеют `focus-visible`.
- Ошибки формы линковки дублируются в summary-блоке с фокусом.
- Таймер кода не должен быть единственным способом передачи статуса (добавлять текст `Code expires in ...`).

## Next.js Implementation Notes
1. Шрифты подключать через `next/font/google` с CSS variables (`--font-display`, `--font-body`, `--font-mono`).
2. Токены хранить в `app/globals.css` на `:root[data-theme='dark']`.
3. UI state-классы стандартизировать через data-атрибуты (`data-state='linked'`, `data-invalid='true'`).
4. Компоненты не задают внешние отступы; layout управляется страницей/section containers.
5. Для shared-token доступа в TS добавить типизированный `theme.ts` для semantic state mapping.
