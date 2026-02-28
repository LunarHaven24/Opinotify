# Source Gaps (Недоступные страницы)

## Назначение

Фиксация недоступных страниц документации и влияния этих пробелов на полноту Developer Guide.

## Ключевые концепции

- Gaps влияют на разделы Support/FAQ/Troubleshooting и частично на Core Concepts.
- Текущий пакет документации остается работоспособным для базовой интеграции, но без части operational guidance.

## Auth / Limits / Errors

### Auth

| Контекст | Значение | Описание |
| --- | --- | --- |
| Gap-tracking document | N/A | Документ не описывает auth-контракт. |

### Limits

| Контекст | Значение | Описание |
| --- | --- | --- |
| Gap-tracking document | N/A | Лимиты API/WS не определяются в этом документе. |

### Error Codes

| Code | Где | Описание |
| --- | --- | --- |
| N/A | Gap-tracking document | Коды ошибок endpoint-уровня не применимы. |

## Endpoint / Channel / Methods

- Не применимо напрямую.

## Параметры

| Контекст | Параметр | Где | Тип | Required | Описание |
| --- | --- | --- | --- | --- | --- |
| Gap-tracking document | N/A | N/A | N/A | N/A | Параметры запроса/подписки не применимы. |

## Ответы

- Не применимо.

## Примеры

Ниже список страниц, которые были отмечены как недоступные:

1. https://docs.opinion.trade/developer-guide/opinion-clob-python-sdk/support/faq
2. https://docs.opinion.trade/developer-guide/opinion-clob-python-sdk/support/troubleshooting
3. https://docs.opinion.trade/developer-guide/opinion-clob-typescript-sdk/core-concepts/gas-operations
4. https://docs.opinion.trade/developer-guide/opinion-clob-typescript-sdk/support/troubleshooting
5. https://docs.opinion.trade/developer-guide/support/faq
6. https://docs.opinion.trade/developer-guide/support/troubleshooting

## Caveats

- Отсутствуют официальные FAQ/Troubleshooting практики и edge-case рекомендации.
- Для раздела TypeScript gas operations требуется дополнительное подтверждение механики и best practices.

## Source Links

- https://docs.opinion.trade/developer-guide/
- Входные данные исследовательского агента (перечень gaps выше)
