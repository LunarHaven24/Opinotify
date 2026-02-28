# Opinion Open API: Token

## Назначение

Доступ к данным токенов: последняя цена, стакан, исторические цены.

## Ключевые концепции

- Token API покрывает read-only market data по токенам.
- Для realtime предпочтителен WebSocket; REST удобен для snapshot/history.

## Auth / Limits / Errors

### Auth

| Контекст | Значение | Описание |
| --- | --- | --- |
| HTTP header | `apikey: <API_KEY>` | Обязательный заголовок для вызовов Token API. |

### Limits

| Контекст | Значение | Описание |
| --- | --- | --- |
| Request rate | `15 req/s` | Базовый лимит Open API. |
| Pagination (если поддерживается endpoint) | `page`, `limit` (`<=20`) | Используется при поддержке конкретного endpoint. |

### Error Codes

| Code | Где | Описание |
| --- | --- | --- |
| `400` | HTTP/API envelope | Некорректные параметры запроса. |
| `401` | HTTP/API envelope | Неавторизованный запрос. |
| `404` | HTTP/API envelope | Ресурс не найден. |
| `429` | HTTP/API envelope | Превышен rate limit. |
| `500` | HTTP/API envelope | Внутренняя ошибка сервера. |

## Endpoint / Channel / Methods

- `GET /token/latest-price`
- `GET /token/orderbook`
- `GET /token/price-history`

## Параметры

| Контекст | Параметр | Где | Тип | Required | Описание |
| --- | --- | --- | --- | --- | --- |
| Token endpoint-ы | идентификаторы `market/token` | query | N/A | Depends | Query-параметры зависят от endpoint; точный список не предоставлен. |
| `GET /token/price-history` | параметры диапазона/интервала | query | N/A | Depends | Ожидаются фильтры периода/интервала, но точный список не указан. |

## Ответы

- Формат: `APIBaseResponse`
- `result`: данные цены/стакана/истории

```json
{
  "code": 0,
  "msg": "success",
  "result": {
    "data": []
  }
}
```

## Примеры

```bash
curl -sS 'https://proxy.opinion.trade:8443/openapi/token/latest-price' \
  -H 'apikey: <API_KEY>'
```

```bash
curl -sS 'https://proxy.opinion.trade:8443/openapi/token/orderbook' \
  -H 'apikey: <API_KEY>'
```

```bash
curl -sS 'https://proxy.opinion.trade:8443/openapi/token/price-history' \
  -H 'apikey: <API_KEY>'
```

## Caveats

- В предоставленных данных нет точных query-параметров каждого token endpoint.
- Для высокочастотного обновления цены REST может уступать WS по задержке.

## Source Links

- https://docs.opinion.trade/developer-guide/opinion-open-api/token
- https://openapi.opinion.trade/openapi/
