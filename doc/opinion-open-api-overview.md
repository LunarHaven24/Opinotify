# Opinion Open API: Overview

## Назначение

Единая точка входа по Open API: базовые URL, аутентификация, лимиты, пагинация, формат ответов и коды ошибок.

## Ключевые концепции

- Open API покрывает market data и пользовательские торговые данные.
- Используется API key в заголовке `apikey`.
- Ответы возвращаются в унифицированной обертке.
- Пагинация стандартная: `page` + `limit`.

## Auth / Limits / Errors

### Auth

| Контекст | Значение | Описание |
| --- | --- | --- |
| HTTP header | `apikey: <API_KEY>` | Обязательный заголовок для доступа к Open API. |

### Limits

| Контекст | Значение | Описание |
| --- | --- | --- |
| Request rate | `15 req/s` | Базовый лимит запросов. |
| Pagination | `page`, `limit` (`limit <= 20`) | Стандартные параметры пагинации. |

### Error Codes

| Code | Где | Описание |
| --- | --- | --- |
| `0` | API envelope | Успешный ответ. |
| `400` | HTTP/API envelope | Некорректный запрос. |
| `401` | HTTP/API envelope | Неавторизованный запрос. |
| `404` | HTTP/API envelope | Ресурс не найден. |
| `429` | HTTP/API envelope | Превышен rate limit. |
| `500` | HTTP/API envelope | Внутренняя ошибка сервера. |

## Endpoint / Channel / Methods

### Base URLs

- Документация: `https://openapi.opinion.trade/openapi/...`
- Примеры/прокси: `https://proxy.opinion.trade:8443/openapi/...`

### Разделы endpoint-ов

- Market: `GET /market`, `GET /market/{marketId}`, `GET /market/categorical/{marketId}`
- Token: `GET /token/latest-price`, `GET /token/orderbook`, `GET /token/price-history`
- QuoteToken: `GET /quoteToken`
- Position: `GET /positions/user/{walletAddress}`
- Trade: `GET /trade/user/{walletAddress}`
- Order: `GET /order`, `GET /order/{orderId}`

## Параметры

| Контекст | Параметр | Где | Тип | Required | Описание |
| --- | --- | --- | --- | --- | --- |
| Все endpoint-ы | `apikey` | header | string | Yes | API key для авторизации. |
| Листинговые endpoint-ы | `page` | query | number | Optional | Номер страницы. |
| Листинговые endpoint-ы | `limit` | query | number | Optional | Размер страницы, максимум `20`. |
| Market/Order detail | `marketId` / `orderId` | path | string/number | Depends | Идентификатор ресурса в detail-запросе. |
| User endpoint-ы | `walletAddress` | path | string | Yes (для user endpoint-ов) | Адрес кошелька пользователя. |

## Ответы

### Generic response envelope

```json
{
  "code": 0,
  "msg": "success",
  "result": {}
}
```

## Примеры

```bash
curl -sS 'https://proxy.opinion.trade:8443/openapi/market?page=1&limit=20' \
  -H 'apikey: <API_KEY>'
```

```bash
curl -sS 'https://proxy.opinion.trade:8443/openapi/order/{orderId}' \
  -H 'apikey: <API_KEY>'
```

## Caveats

- Точные схемы `result` зависят от конкретного endpoint.
- При превышении лимита использовать retry/backoff для `429`.
- Входные данные не включают полный перечень фильтров для всех endpoint.

## Source Links

- https://docs.opinion.trade/developer-guide/opinion-open-api/overview
- https://openapi.opinion.trade/openapi/
- https://proxy.opinion.trade:8443/openapi/
