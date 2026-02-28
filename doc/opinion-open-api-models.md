# Opinion Open API: Models

## Назначение

Сводка ключевых моделей Open API для типизации клиентских интеграций.

## Ключевые концепции

- Общая обертка ответа: `APIBaseResponse`.
- Доменные модели: `MarketData`, `OrderData` и другие специализированные сущности.
- Реальные payload-структуры зависят от endpoint.

## Auth / Limits / Errors

### Auth

| Контекст | Значение | Описание |
| --- | --- | --- |
| Models reference | N/A | Модельный раздел напрямую auth не определяет. |

### Limits

| Контекст | Значение | Описание |
| --- | --- | --- |
| Models reference | N/A | Rate limits задаются на уровне endpoint, а не моделей. |

### Error Codes

| Code | Где | Описание |
| --- | --- | --- |
| `code` + `msg` | API envelope | Ошибки возвращаются в envelope и через HTTP status. Детализация зависит от endpoint. |

## Endpoint / Channel / Methods

- Endpoint-ы модели не определяют; модели используются всеми Open API endpoint-ами.

## Параметры

| Контекст | Параметр | Где | Тип | Required | Описание |
| --- | --- | --- | --- | --- | --- |
| `APIBaseResponse` | `code` | response body | number | Yes | Код результата запроса. |
| `APIBaseResponse` | `msg` | response body | string | Yes | Текстовый статус ответа. |
| `APIBaseResponse` | `result` | response body | object/array/primitive | Yes | Полезные данные endpoint-а. |
| `MarketData` | high-level fields | response body | object | Depends | Идентификаторы рынка, статусы, ценовые поля, метаданные. |
| `OrderData` | high-level fields | response body | object | Depends | `orderId`, параметры ордера, статус, timestamps. |

## Ответы

Пример минимального envelope:

```json
{
  "code": 0,
  "msg": "success",
  "result": {}
}
```

Пример ошибки:

```json
{
  "code": 401,
  "msg": "unauthorized",
  "result": null
}
```

## Примеры

```text
Рекомендация по типизации:
- сначала типизировать APIBaseResponse<T>
- затем задавать T как MarketData | OrderData | ...
```

## Caveats

- Полные схемы всех моделей не были предоставлены в исходном наборе.
- Для строго типизированного SDK требуется выгрузка официальных schema definitions.

## Source Links

- https://docs.opinion.trade/developer-guide/opinion-open-api/models
- https://openapi.opinion.trade/openapi/
