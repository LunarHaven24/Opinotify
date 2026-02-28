# Opinion Open API: Position

## Назначение

Получение пользовательских позиций по адресу кошелька.

## Ключевые концепции

- Позиции привязаны к `walletAddress`.
- Endpoint ориентирован на user-specific portfolio view.

## Auth / Limits / Errors

### Auth

| Контекст | Значение | Описание |
| --- | --- | --- |
| HTTP header | `apikey: <API_KEY>` | Обязательный заголовок для запросов к Position API. |

### Limits

| Контекст | Значение | Описание |
| --- | --- | --- |
| Request rate | `15 req/s` | Базовый лимит Open API. |
| Pagination (если поддерживается endpoint) | `page`, `limit` | Пагинация может поддерживаться в зависимости от реализации. |

### Error Codes

| Code | Где | Описание |
| --- | --- | --- |
| `400` | HTTP/API envelope | Некорректный запрос. |
| `401` | HTTP/API envelope | Неавторизованный запрос. |
| `404` | HTTP/API envelope | Ресурс не найден. |
| `429` | HTTP/API envelope | Превышен rate limit. |
| `500` | HTTP/API envelope | Внутренняя ошибка сервера. |

## Endpoint / Channel / Methods

- `GET /positions/user/{walletAddress}`

## Параметры

| Контекст | Параметр | Где | Тип | Required | Описание |
| --- | --- | --- | --- | --- | --- |
| `GET /positions/user/{walletAddress}` | `walletAddress` | path | string | Yes | Адрес пользователя. |
| `GET /positions/user/{walletAddress}` | `page` | query | number | Optional | Параметр пагинации (если поддерживается endpoint). |
| `GET /positions/user/{walletAddress}` | `limit` | query | number | Optional | Параметр пагинации (если поддерживается endpoint). |

## Ответы

- Формат: `APIBaseResponse`
- `result`: список/объекты позиций пользователя

```json
{
  "code": 0,
  "msg": "success",
  "result": {
    "positions": []
  }
}
```

## Примеры

```bash
curl -sS 'https://proxy.opinion.trade:8443/openapi/positions/user/0xYourWallet' \
  -H 'apikey: <API_KEY>'
```

## Caveats

- Точные поля позиции не детализированы в входном наборе.
- Нужно учитывать checksum/формат wallet address на стороне клиента.

## Source Links

- https://docs.opinion.trade/developer-guide/opinion-open-api/position
- https://openapi.opinion.trade/openapi/
