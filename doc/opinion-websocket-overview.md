# Opinion WebSocket: Overview

## Назначение

Документирует realtime-подключение к Opinion WebSocket: URL, heartbeat, подписки и базовый quickstart.

## Ключевые концепции

- Подключение с API key в query string.
- Каналы разделены на user и market группы.
- Для стабильности требуется heartbeat.

## Auth / Limits / Errors

### Auth

| Контекст | Значение | Описание |
| --- | --- | --- |
| WebSocket URL | `wss://ws.opinion.trade?apikey={API_KEY}` | API key передается в query string при подключении. |

### Limits

| Контекст | Значение | Описание |
| --- | --- | --- |
| WS messages | N/A | Явные лимиты WS-сообщений во входных данных не предоставлены. |

### Error Codes

| Code | Где | Описание |
| --- | --- | --- |
| N/A | WebSocket | Формат WS-ошибок не детализирован во входных данных. |

## Endpoint / Channel / Methods

### WebSocket endpoint

- `wss://ws.opinion.trade?apikey={API_KEY}`

### Базовые action-сообщения

- Heartbeat: `{"action":"HEARTBEAT"}`
- Subscribe (binary): `{"action":"SUBSCRIBE","channel":"{CHANNEL}","marketId":123}`
- Subscribe (categorical root): `{"action":"SUBSCRIBE","channel":"{CHANNEL}","rootMarketId":61}`

### Каналы

- User: `trade.order.update`, `trade.record.new`
- Market: `market.depth.diff`, `market.last.price`, `market.last.trade`

## Параметры

| Контекст | Параметр | Где | Тип | Required | Описание |
| --- | --- | --- | --- | --- | --- |
| Connection | `apikey` | query string | string | Yes | API key при WS-подключении. |
| Message | `action` | WS payload | string | Yes | `HEARTBEAT` или `SUBSCRIBE`. |
| Message | `channel` | WS payload | string | Yes (для `SUBSCRIBE`) | Имя канала подписки. |
| Message | `marketId` | WS payload | number | Conditional | Контекст бинарного рынка. |
| Message | `rootMarketId` | WS payload | number | Conditional | Контекст категориального root-рынка. |

## Ответы

- Форматы payload по каналам различаются; детальные схемы вынесены в channel-specific docs.

## Примеры

```javascript
const ws = new WebSocket('wss://ws.opinion.trade?apikey=<API_KEY>');

ws.onopen = () => {
  ws.send(JSON.stringify({ action: 'HEARTBEAT' }));
  ws.send(
    JSON.stringify({
      action: 'SUBSCRIBE',
      channel: 'market.last.price',
      marketId: 123,
    })
  );
};
```

```javascript
ws.send(
  JSON.stringify({
    action: 'SUBSCRIBE',
    channel: 'market.last.trade',
    rootMarketId: 61,
  })
);
```

## Caveats

- Во входных данных нет SLA по reconnect/backpressure.
- Нужно реализовать heartbeat-таймер и auto-reconnect на клиенте.
- Для продакшена важно валидировать channel payload по внутренним схемам.

## Source Links

- https://docs.opinion.trade/developer-guide/opinion-websocket/overview
- https://docs.opinion.trade/developer-guide/opinion-websocket/quickstart
- wss://ws.opinion.trade
