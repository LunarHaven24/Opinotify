# Opinion Developer Guide (Documentation Pack)

Этот каталог содержит структурированную документацию по Opinion Developer Guide, разбитую по отдельным разделам.

## Оглавление

- [Opinion Builders Program](./opinion-builders-program.md)
- [Opinion Open API: Overview](./opinion-open-api-overview.md)
- [Opinion Open API: Market](./opinion-open-api-market.md)
- [Opinion Open API: Token](./opinion-open-api-token.md)
- [Opinion Open API: QuoteToken](./opinion-open-api-quotetoken.md)
- [Opinion Open API: Position](./opinion-open-api-position.md)
- [Opinion Open API: Trade](./opinion-open-api-trade.md)
- [Opinion Open API: Order](./opinion-open-api-order.md)
- [Opinion Open API: Models](./opinion-open-api-models.md)
- [Opinion WebSocket: Overview](./opinion-websocket-overview.md)
- [Opinion WebSocket: User Channels](./opinion-websocket-user-channels.md)
- [Opinion WebSocket: Market Channels](./opinion-websocket-market-channels.md)
- [Opinion CLOB Python SDK: Overview](./opinion-clob-python-sdk-overview.md)
- [Opinion CLOB Python SDK: Methods](./opinion-clob-python-sdk-methods.md)
- [Opinion CLOB Python SDK: Models](./opinion-clob-python-sdk-models.md)
- [Opinion CLOB TypeScript SDK: Overview](./opinion-clob-typescript-sdk-overview.md)
- [Opinion CLOB TypeScript SDK: Methods](./opinion-clob-typescript-sdk-methods.md)
- [Opinion CLOB TypeScript SDK: Models](./opinion-clob-typescript-sdk-models.md)
- [Source Gaps](./source-gaps.md)

## Scope

Документация собрана из данных исследовательского агента и ориентирована на практическую интеграцию Open API, WebSocket и CLOB SDK.

## Format Standard

Для всех тематических `.md` (кроме `README.md`) используется единый порядок секций:
`Назначение` → `Ключевые концепции` → `Auth / Limits / Errors` → `Endpoint / Channel / Methods` → `Параметры` → `Ответы` → `Примеры` → `Caveats` → `Source Links`.

Дополнительно:
- В `Auth / Limits / Errors` применяются подзаголовки `### Auth`, `### Limits`, `### Error Codes` с таблицами.
- В `Параметры` используется таблица формата `Контекст / Параметр / Где / Тип / Required / Описание`.
- В `Примеры` используется единый стиль: `curl -sS ... -H 'apikey: <API_KEY>'`, WS-примеры на JS с `JSON.stringify(...)`, SDK-примеры короткими рабочими сниппетами.
- При отсутствии подтвержденных данных ставится `N/A` или `Не применимо`.

## Notes

- Базовые URL и лимиты вынесены в `opinion-open-api-overview.md`.
- Контракты WS-каналов вынесены в отдельные файлы по типам каналов.
- Неполные или недоступные страницы зафиксированы в `source-gaps.md`.
