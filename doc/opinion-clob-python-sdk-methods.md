# Opinion CLOB Python SDK: Methods

## Назначение

Справочник по методам Python SDK, сгруппированным по функциональным блокам.

## Ключевые концепции

- Один клиент покрывает market data, trading, user data и smart contract операции.
- Trading методы используют строгие входные структуры (например, `PlaceOrderDataInput`).

## Auth / Limits / Errors

### Auth

| Контекст | Значение | Описание |
| --- | --- | --- |
| SDK client | API key + подписанный контекст клиента | Используется для REST и связанных торговых операций. |

### Limits

| Контекст | Значение | Описание |
| --- | --- | --- |
| REST-вызовы через SDK | `15 req/s` | Лимиты наследуются от Open API. |

### Error Codes

| Code | Где | Описание |
| --- | --- | --- |
| `InvalidParamError` | SDK | Некорректные параметры метода/модели. |
| `OpenApiError` | SDK/Open API | Ошибка ответа Open API. |
| `BalanceNotEnough` | SDK | Недостаточный баланс. |
| `NoPositionsToRedeem` | SDK | Нет позиций для redeem. |
| `InsufficientGasBalance` | SDK | Недостаточно газа. |

## Endpoint / Channel / Methods

### Market Data

- `get_markets`
- `get_market`
- `get_categorical_market`
- `get_quote_tokens`
- `get_orderbook`
- `get_latest_price`
- `get_price_history`
- `get_fee_rates`

### Trading

- `place_order`
- `place_orders_batch`
- `cancel_order`
- `cancel_orders_batch`
- `cancel_all_orders`
- `get_my_orders`
- `get_order_by_id`

### User Data

- `get_my_balances`
- `get_my_positions`
- `get_my_trades`

### Smart Contract

- `enable_trading`
- `split`
- `merge`
- `redeem`

## Параметры

| Контекст | Параметр | Где | Тип | Required | Описание |
| --- | --- | --- | --- | --- | --- |
| `place_order` | `marketId` | body (`PlaceOrderDataInput`) | number | Yes | Идентификатор рынка. |
| `place_order` | `tokenId` | body (`PlaceOrderDataInput`) | number | Yes | Идентификатор токена. |
| `place_order` | `side` | body (`PlaceOrderDataInput`) | enum/string | Yes | Направление ордера (`BUY`/`SELL`). |
| `place_order` | `orderType` | body (`PlaceOrderDataInput`) | enum/string | Yes | Тип ордера (например, `LIMIT`). |
| `place_order` | `price` | body (`PlaceOrderDataInput`) | string/number | Yes | Цена ордера. |
| `place_order` | `makerAmountInQuoteToken` | body (`PlaceOrderDataInput`) | string/number | Conditional | Заполняется ровно одно из двух makerAmount-полей. |
| `place_order` | `makerAmountInBaseToken` | body (`PlaceOrderDataInput`) | string/number | Conditional | Заполняется ровно одно из двух makerAmount-полей. |

## Ответы

- Data/user методы: коллекции/объекты доменных сущностей.
- Trading методы: статус размещения/отмены ордера.
- Smart contract методы: tx status/result.

## Примеры

```python
order_input = {
    "marketId": 123,
    "tokenId": 456,
    "side": "BUY",
    "orderType": "LIMIT",
    "price": "0.45",
    "makerAmountInQuoteToken": "100",
}
result = client.place_order(order_input)
```

```python
client.cancel_all_orders(market_id=123)
positions = client.get_my_positions()
```

## Caveats

- Валидация "exactly one" между `makerAmountInQuoteToken` и `makerAmountInBaseToken` обязательна.
- Для on-chain методов нужно заранее проверить gas balance.

## Source Links

- https://docs.opinion.trade/developer-guide/opinion-clob-python-sdk/api-references/methods
- https://docs.opinion.trade/developer-guide/opinion-open-api/
