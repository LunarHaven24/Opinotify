# Opinion WebSocket: User Channels

## Назначение

Документирует пользовательские WS-каналы для событий по ордерам и трейдам.

## Ключевые концепции

- Каналы user scope обычно используются для личных обновлений аккаунта.
- Подписка выполняется через общий `SUBSCRIBE` протокол.

## Auth / Limits / Errors

### Auth

| Контекст | Значение | Описание |
| --- | --- | --- |
| WebSocket URL | `wss://ws.opinion.trade?apikey={API_KEY}` | API key передается в query string. |

### Limits

| Контекст | Значение | Описание |
| --- | --- | --- |
| User channels | N/A | Лимиты WS-каналов во входных данных не детализированы. |

### Error Codes

| Code | Где | Описание |
| --- | --- | --- |
| N/A | User channels | Формат WS-ошибок не предоставлен. |

## Endpoint / Channel / Methods

### Channels

- `trade.order.update` — обновления ордеров пользователя
- `trade.record.new` — новые пользовательские сделки

### Subscribe methods

- Binary market context: `{"action":"SUBSCRIBE","channel":"trade.order.update","marketId":123}`
- Categorical root context: `{"action":"SUBSCRIBE","channel":"trade.record.new","rootMarketId":61}`

## Параметры

| Контекст | Параметр | Где | Тип | Required | Описание |
| --- | --- | --- | --- | --- | --- |
| `SUBSCRIBE` | `channel` | WS payload | string | Yes | Один из user channels. |
| `SUBSCRIBE` | `marketId` | WS payload | number | Conditional | Контекст бинарного рынка. |
| `SUBSCRIBE` | `rootMarketId` | WS payload | number | Conditional | Контекст категориального root-рынка. |

## Ответы

- `trade.order.update`: payload с изменением статуса/атрибутов ордера.
- `trade.record.new`: payload с новым trade record.
- Точные поля не раскрыты во входных данных.

## Примеры

```javascript
ws.send(
  JSON.stringify({
    action: 'SUBSCRIBE',
    channel: 'trade.order.update',
    marketId: 123,
  })
);

ws.send(
  JSON.stringify({
    action: 'SUBSCRIBE',
    channel: 'trade.record.new',
    rootMarketId: 61,
  })
);
```

## Caveats

- Входные данные не содержат полных схем событий и versioning payload.
- Для критичных торговых процессов нужна идемпотентная обработка дубликатов и reorder событий.

## Source Links

- https://docs.opinion.trade/developer-guide/opinion-websocket/user-channels
- wss://ws.opinion.trade
