# Opinion Open API: Trade

## Назначение

Получение пользовательской истории сделок.

## Ключевые концепции

- Trade endpoint возвращает execution records по `walletAddress`.
- Используется для истории операций, PnL-аналитики и аудита.

## Auth / Limits / Errors

### Auth

| Контекст | Значение | Описание |
| --- | --- | --- |
| HTTP header | `apikey: <API_KEY>` | Обязательный заголовок для запросов к Trade API. |

### Limits

| Контекст | Значение | Описание |
| --- | --- | --- |
| Request rate | `15 req/s` | Базовый лимит Open API. |
| Pagination (если поддерживается endpoint) | `page`, `limit` (`max 20`) | Используется для постраничного чтения истории. |

### Error Codes

| Code | Где | Описание |
| --- | --- | --- |
| `400` | HTTP/API envelope | Некорректный запрос. |
| `401` | HTTP/API envelope | Неавторизованный запрос. |
| `404` | HTTP/API envelope | Ресурс не найден. |
| `429` | HTTP/API envelope | Превышен rate limit. |
| `500` | HTTP/API envelope | Внутренняя ошибка сервера. |

## Endpoint / Channel / Methods

- `GET /trade/user/{walletAddress}`

## Параметры

| Контекст | Параметр | Где | Тип | Required | Описание |
| --- | --- | --- | --- | --- | --- |
| `GET /trade/user/{walletAddress}` | `walletAddress` | path | string | Yes | Адрес пользователя. |
| `GET /trade/user/{walletAddress}` | `page` | query | number | Optional | Параметр пагинации (при наличии). |
| `GET /trade/user/{walletAddress}` | `limit` | query | number | Optional | Параметр пагинации (при наличии). |

## Ответы

- Формат: `APIBaseResponse`
- `result`: список трейдов пользователя

```json
{
  "code": 0,
  "msg": "success",
  "result": {
    "trades": []
  }
}
```

## Примеры

```bash
curl -sS 'https://proxy.opinion.trade:8443/openapi/trade/user/0xYourWallet?page=1&limit=20' \
  -H 'apikey: <API_KEY>'
```

## Caveats

- Фильтры периода/рынка не раскрыты во входных данных.
- При больших объемах истории может потребоваться пагинация и инкрементальная синхронизация.

## Source Links

- https://docs.opinion.trade/developer-guide/opinion-open-api/trade
- https://openapi.opinion.trade/openapi/
