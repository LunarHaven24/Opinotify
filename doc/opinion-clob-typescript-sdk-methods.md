# Opinion CLOB TypeScript SDK: Methods

## Назначение

Практический справочник по методам TypeScript SDK.

## Ключевые концепции

- API разделен на блоки: Market Data, Trading, User Data, Smart Contract, WebSocket helpers.
- Методы типизированы под SDK models и входные DTO.

## Auth / Limits / Errors

### Auth

| Контекст | Значение | Описание |
| --- | --- | --- |
| SDK client | API key + client config | Auth-контекст для методов SDK. |

### Limits

| Контекст | Значение | Описание |
| --- | --- | --- |
| REST-oriented методы | `15 req/s` | Ограничения наследуются от Open API. |

### Error Codes

| Code | Где | Описание |
| --- | --- | --- |
| N/A | TypeScript SDK | Используются типизированные исключения/HTTP errors; детальные имена во входных данных не предоставлены. |

## Endpoint / Channel / Methods

### Market Data

- `getMarkets`
- `getMarket`
- `getCategoricalMarket`
- `getQuoteTokens`
- `getOrderbook`
- `getLatestPrice`
- `getPriceHistory`
- `getFeeRates`

### Trading

- `placeOrder`
- `placeOrdersBatch`
- `cancelOrder`
- `cancelOrdersBatch`
- `cancelAllOrders`

### User Data

- `getMyOrders`
- `getOrderById`
- `getMyBalances`
- `getMyPositions`
- `getMyTrades`
- `getUserAuth`

### Smart Contract

- `enableTrading`
- `split`
- `merge`
- `redeem`

### WS helpers

- `createWebSocketClient`
- `subscribeMarketLastPrice`
- `subscribeMarketLastTrade`
- `subscribeTradeOrderUpdate`

## Параметры

| Контекст | Параметр | Где | Тип | Required | Описание |
| --- | --- | --- | --- | --- | --- |
| `placeOrder` | `PlaceOrderDataInput` | method input | object | Yes | Входная модель для постановки ордера. |
| Batch методы | input array | method input | array | Yes | Массивы входных DTO для batch-операций. |
| WS helpers | `marketId` / user scope | subscribe input | number/object | Depends | Контекст канала подписки. |
| WS helpers | callback | subscribe input | function | Yes | Обработчик входящих stream-событий. |

## Ответы

- Data методы: market/token/fee datasets.
- Trading методы: результат размещения/отмены ордеров.
- WS helpers: подписка и обработка stream событий.

## Примеры

```ts
await client.placeOrder({
  marketId: 123,
  tokenId: 456,
  side: 'BUY',
  orderType: 'LIMIT',
  price: '0.45',
  makerAmountInQuoteToken: '100',
});

await client.cancelAllOrders({ marketId: 123 });
```

```ts
const wsClient = createWebSocketClient({ apiKey: process.env.OPINION_API_KEY! });
subscribeMarketLastPrice(wsClient, { marketId: 123 }, (event) => {
  console.log(event);
});
```

## Caveats

- Для `placeOrder` требуется строгая валидация входных полей и precision.
- Поведение WS helper-ов при reconnect/backoff нужно проверять на версии SDK.

## Source Links

- https://docs.opinion.trade/developer-guide/opinion-clob-typescript-sdk/api-references/methods
- https://docs.opinion.trade/developer-guide/opinion-websocket/
