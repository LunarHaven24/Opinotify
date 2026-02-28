# Opinion CLOB TypeScript SDK: Models

## Назначение

Справочник по ключевым enum-ам и входным моделям TypeScript SDK.

## Ключевые концепции

- Enum-ы определяют торговую семантику и фильтрацию.
- `PlaceOrderDataInput` — базовая структура для постановки ордера.

## Auth / Limits / Errors

### Auth

| Контекст | Значение | Описание |
| --- | --- | --- |
| Model layer | N/A | На уровне моделей auth не определяется. |

### Limits

| Контекст | Значение | Описание |
| --- | --- | --- |
| Model layer | N/A | Лимиты запросов относятся к API/SDK, а не к моделям. |

### Error Codes

| Code | Где | Описание |
| --- | --- | --- |
| N/A | TypeScript SDK models | Ошибки валидации проявляются в runtime validation/SDK exceptions; именованные коды не предоставлены. |

## Endpoint / Channel / Methods

- Не применимо как endpoint-level раздел; используется всеми method groups.

## Параметры

| Контекст | Параметр | Где | Тип | Required | Описание |
| --- | --- | --- | --- | --- | --- |
| Enum | `TopicType` | model enum | enum | Depends | `BINARY = 0`, `CATEGORICAL = 1`, `ALL = 2`. |
| Enum | `TopicStatus` | model enum | enum | Depends | Статус темы/рынка. |
| Enum | `TopicStatusFilter` | model enum | enum | Depends | Фильтр статусов темы/рынка. |
| Enum | `OrderSide` | model enum | enum | Depends | Направление ордера. |
| Enum | `OrderType` | model enum | enum | Depends | Тип ордера. |
| Enum | `TopicSortType` | model enum | enum | Depends | Поле/правило сортировки тем. |
| Input model | `PlaceOrderDataInput` | method input | object | Yes (для `placeOrder`) | Входная модель торгового запроса. |

## Ответы

- Модели используются как типы входов/выходов API SDK.

## Примеры

```ts
const input: PlaceOrderDataInput = {
  marketId: 123,
  tokenId: 456,
  side: OrderSide.BUY,
  orderType: OrderType.LIMIT,
  price: '0.45',
  makerAmountInQuoteToken: '100',
};
```

```ts
const topicType = TopicType.CATEGORICAL;
```

## Caveats

- Точный shape некоторых моделей не раскрыт во входных данных.
- Перед production-интеграцией желательно сверить типы с текущей версией пакета.

## Source Links

- https://docs.opinion.trade/developer-guide/opinion-clob-typescript-sdk/api-references/models
- https://docs.opinion.trade/developer-guide/opinion-clob-typescript-sdk/core-concepts
