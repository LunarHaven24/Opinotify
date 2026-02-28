# Opinion WebSocket: Market Channels

## Назначение

Документирует рыночные WS-каналы для глубины стакана, последней цены и последней сделки.

## Ключевые концепции

- Market channels используются для realtime market data.
- Разделение на diff-глубину и last trade/price события.

## Auth / Limits / Errors

### Auth

| Контекст | Значение | Описание |
| --- | --- | --- |
| WebSocket URL | `wss://ws.opinion.trade?apikey={API_KEY}` | API key передается в query string. |

### Limits

| Контекст | Значение | Описание |
| --- | --- | --- |
| Market channels | N/A | Лимиты WS-каналов во входных данных не детализированы. |

### Error Codes

| Code | Где | Описание |
| --- | --- | --- |
| N/A | Market channels | Формат WS-ошибок не предоставлен. |

## Endpoint / Channel / Methods

### Channels

- `market.depth.diff`
- `market.last.price`
- `market.last.trade`

### Subscribe methods

- Binary: `{"action":"SUBSCRIBE","channel":"market.last.price","marketId":123}`
- Categorical root: `{"action":"SUBSCRIBE","channel":"market.last.trade","rootMarketId":61}`

## Параметры

| Контекст | Параметр | Где | Тип | Required | Описание |
| --- | --- | --- | --- | --- | --- |
| `SUBSCRIBE` | `channel` | WS payload | string | Yes | Один из market channels. |
| `SUBSCRIBE` | `marketId` | WS payload | number | Conditional | Контекст бинарного рынка. |
| `SUBSCRIBE` | `rootMarketId` | WS payload | number | Conditional | Контекст категориального root-рынка. |

## Ответы

- `market.depth.diff`: инкрементальные изменения стакана.
- `market.last.price`: последнее значение цены.
- `market.last.trade`: последняя совершенная сделка.
- Точная структура payload не детализирована.

## Примеры

```javascript
ws.send(
  JSON.stringify({
    action: 'SUBSCRIBE',
    channel: 'market.depth.diff',
    marketId: 123,
  })
);

ws.send(
  JSON.stringify({
    action: 'SUBSCRIBE',
    channel: 'market.last.price',
    marketId: 123,
  })
);
```

## Caveats

- Для `market.depth.diff` требуется локальный orderbook engine с применением diff в правильном порядке.
- Без snapshot/bootstrap-логики возможна рассинхронизация книги заявок.

## Source Links

- https://docs.opinion.trade/developer-guide/opinion-websocket/market-channels
- wss://ws.opinion.trade
