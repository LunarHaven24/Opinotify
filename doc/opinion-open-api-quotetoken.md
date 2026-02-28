# Opinion Open API: QuoteToken

## Назначение

Получение списка доступных quote-токенов, используемых в торговых операциях.

## Ключевые концепции

- QuoteToken определяет котируемую валюту/единицу для ордеров и расчетов.
- Используется как справочник для валидации торговых параметров.

## Auth / Limits / Errors

### Auth

| Контекст | Значение | Описание |
| --- | --- | --- |
| HTTP header | `apikey: <API_KEY>` | Обязательный заголовок для запросов к QuoteToken API. |

### Limits

| Контекст | Значение | Описание |
| --- | --- | --- |
| Request rate | `15 req/s` | Базовый лимит Open API. |

### Error Codes

| Code | Где | Описание |
| --- | --- | --- |
| `400` | HTTP/API envelope | Некорректный запрос. |
| `401` | HTTP/API envelope | Неавторизованный запрос. |
| `404` | HTTP/API envelope | Ресурс не найден. |
| `429` | HTTP/API envelope | Превышен rate limit. |
| `500` | HTTP/API envelope | Внутренняя ошибка сервера. |

## Endpoint / Channel / Methods

- `GET /quoteToken`

## Параметры

| Контекст | Параметр | Где | Тип | Required | Описание |
| --- | --- | --- | --- | --- | --- |
| `GET /quoteToken` | N/A | N/A | N/A | N/A | Дополнительные параметры в предоставленных данных не указаны. |

## Ответы

- Формат: `APIBaseResponse`
- `result`: список quote tokens

```json
{
  "code": 0,
  "msg": "success",
  "result": []
}
```

## Примеры

```bash
curl -sS 'https://proxy.opinion.trade:8443/openapi/quoteToken' \
  -H 'apikey: <API_KEY>'
```

## Caveats

- Схема объекта quote token не детализирована во входных данных.
- Следует синхронизировать с SDK model definitions перед строгой типизацией.

## Source Links

- https://docs.opinion.trade/developer-guide/opinion-open-api/quotetoken
- https://openapi.opinion.trade/openapi/
