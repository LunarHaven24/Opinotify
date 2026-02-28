# Opinion Open API: Order

## Назначение

Получение данных ордеров: список ордеров и деталь конкретного ордера.

## Ключевые концепции

- Order API покрывает ордерные данные в read-only режиме.
- Детальный запрос по `orderId` используется для сверки статуса.

## Auth / Limits / Errors

### Auth

| Контекст | Значение | Описание |
| --- | --- | --- |
| HTTP header | `apikey: <API_KEY>` | Обязательный заголовок для запросов к Order API. |

### Limits

| Контекст | Значение | Описание |
| --- | --- | --- |
| Request rate | `15 req/s` | Базовый лимит Open API. |
| `GET /order` pagination | `page`, `limit` (`limit <= 20`) | Пагинация для списка ордеров. |

### Error Codes

| Code | Где | Описание |
| --- | --- | --- |
| `400` | HTTP/API envelope | Некорректный запрос. |
| `401` | HTTP/API envelope | Неавторизованный запрос. |
| `404` | HTTP/API envelope | Ресурс не найден. |
| `429` | HTTP/API envelope | Превышен rate limit. |
| `500` | HTTP/API envelope | Внутренняя ошибка сервера. |

## Endpoint / Channel / Methods

- `GET /order`
- `GET /order/{orderId}`

## Параметры

| Контекст | Параметр | Где | Тип | Required | Описание |
| --- | --- | --- | --- | --- | --- |
| `GET /order` | `page` | query | number | Optional | Номер страницы. |
| `GET /order` | `limit` | query | number | Optional | Размер страницы (`<=20`). |
| `GET /order` | filters | query | N/A | Optional | Дополнительные фильтры не детализированы во входных данных. |
| `GET /order/{orderId}` | `orderId` | path | string | Yes | Идентификатор ордера. |

## Ответы

- Формат: `APIBaseResponse`
- `result`: `OrderData` или список `OrderData`

```json
{
  "code": 0,
  "msg": "success",
  "result": {
    "orderId": "12345"
  }
}
```

## Примеры

```bash
curl -sS 'https://proxy.opinion.trade:8443/openapi/order?page=1&limit=20' \
  -H 'apikey: <API_KEY>'
```

```bash
curl -sS 'https://proxy.opinion.trade:8443/openapi/order/12345' \
  -H 'apikey: <API_KEY>'
```

## Caveats

- Не все фильтры/сортировки раскрыты во входных данных.
- Для актуального статуса ордера может быть полезно дополнять WS-каналом `trade.order.update`.

## Source Links

- https://docs.opinion.trade/developer-guide/opinion-open-api/order
- https://openapi.opinion.trade/openapi/
