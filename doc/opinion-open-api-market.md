# Opinion Open API: Market

## Назначение

Получение рыночных данных по бинарным и категориальным рынкам.

## Ключевые концепции

- Market endpoint-ы отдают список рынков и детали по конкретному marketId.
- Для категориальных рынков используется отдельный endpoint.

## Auth / Limits / Errors

### Auth

| Контекст | Значение | Описание |
| --- | --- | --- |
| HTTP header | `apikey: <API_KEY>` | Обязательный заголовок для запросов к Market API. |

### Limits

| Контекст | Значение | Описание |
| --- | --- | --- |
| Request rate | `15 req/s` | Базовый лимит запросов Open API. |
| `GET /market` pagination | `page`, `limit` (`limit <= 20`) | Пагинация для листингового запроса. |

### Error Codes

| Code | Где | Описание |
| --- | --- | --- |
| `400` | HTTP/API envelope | Некорректные параметры запроса. |
| `401` | HTTP/API envelope | Неавторизованный запрос. |
| `404` | HTTP/API envelope | Рынок не найден. |
| `429` | HTTP/API envelope | Превышен rate limit. |
| `500` | HTTP/API envelope | Внутренняя ошибка сервера. |

## Endpoint / Channel / Methods

- `GET /market`
- `GET /market/{marketId}`
- `GET /market/categorical/{marketId}`

## Параметры

| Контекст | Параметр | Где | Тип | Required | Описание |
| --- | --- | --- | --- | --- | --- |
| `GET /market` | `page` | query | number | Optional | Номер страницы списка рынков. |
| `GET /market` | `limit` | query | number | Optional | Размер страницы, максимум `20`. |
| `GET /market/{marketId}` | `marketId` | path | string/number | Yes | Идентификатор рынка. |
| `GET /market/categorical/{marketId}` | `marketId` | path | string/number | Yes | Идентификатор категориального рынка. |

## Ответы

- Формат: `APIBaseResponse`
- `result`: данные рынка (`MarketData` и связанные модели)

```json
{
  "code": 0,
  "msg": "success",
  "result": {
    "marketId": 123
  }
}
```

## Примеры

```bash
curl -sS 'https://proxy.opinion.trade:8443/openapi/market?page=1&limit=20' \
  -H 'apikey: <API_KEY>'
```

```bash
curl -sS 'https://proxy.opinion.trade:8443/openapi/market/123' \
  -H 'apikey: <API_KEY>'
```

```bash
curl -sS 'https://proxy.opinion.trade:8443/openapi/market/categorical/61' \
  -H 'apikey: <API_KEY>'
```

## Caveats

- Точные поля `MarketData` зависят от версии схемы Open API.
- Для категориальных рынков важно отличать `marketId` и root-структуру.

## Source Links

- https://docs.opinion.trade/developer-guide/opinion-open-api/market
- https://openapi.opinion.trade/openapi/
