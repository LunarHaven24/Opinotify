# Opinion CLOB Python SDK: Models

## Назначение

Описание ключевых моделей, enum-ов и helper utilities Python SDK.

## Ключевые концепции

- Модели покрывают market/trading/user data.
- Enum-ы типизируют статусы и направления ордеров.
- Вспомогательные функции помогают корректно конвертировать amount/precision.

## Auth / Limits / Errors

### Auth

| Контекст | Значение | Описание |
| --- | --- | --- |
| Model layer | N/A | Auth на уровне моделей не задается. |

### Limits

| Контекст | Значение | Описание |
| --- | --- | --- |
| Model layer | N/A | Rate limits не определяются на уровне моделей. |

### Error Codes

| Code | Где | Описание |
| --- | --- | --- |
| `InvalidParamError` | SDK model validation | Ошибки валидации моделей маппятся на `InvalidParamError` и related exceptions. |

## Endpoint / Channel / Methods

- Не применимо: раздел моделей.
- Связан со всеми методами SDK.

## Параметры

| Контекст | Параметр | Где | Тип | Required | Описание |
| --- | --- | --- | --- | --- | --- |
| Enums | `TopicType` | model enum | enum | Depends | Тип темы/рынка. |
| Enums | `TopicStatus` | model enum | enum | Depends | Статус темы/рынка. |
| Enums | `OrderSide` | model enum | enum | Depends | Направление ордера. |
| Input model | `PlaceOrderDataInput` | trading input | object | Yes (для `place_order`) | Базовая входная модель для постановки ордера. |
| Helpers | `safe_amount_to_wei` | helper function | function | Depends | Безопасная конвертация суммы в wei-формат. |

## Ответы

- Модели используются как return types/DTO в методах клиента.

## Примеры

```python
wei_amount = safe_amount_to_wei("1.25", decimals=18)
```

```python
order_input = {
    "marketId": 123,
    "tokenId": 456,
    "side": "BUY",
    "orderType": "LIMIT",
    "price": "0.45",
    "makerAmountInQuoteToken": "100",
}
```

## Caveats

- Полные dataclass/pydantic поля не были предоставлены.
- Для строгой IDE-типизации требуется сверка с реальным package source.

## Source Links

- https://docs.opinion.trade/developer-guide/opinion-clob-python-sdk/api-references/models
- https://docs.opinion.trade/developer-guide/opinion-clob-python-sdk/core-concepts
