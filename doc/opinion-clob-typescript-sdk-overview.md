# Opinion CLOB TypeScript SDK: Overview

## Назначение

Вводный обзор `@opinion-labs/opinion-clob-sdk`: требования окружения, setup, core concepts и зоны применения.

## Ключевые концепции

- Package: `@opinion-labs/opinion-clob-sdk`
- Требования: Node.js `18+`
- Runtime format: `ESM-only`
- Единый SDK для market data, trading, user data, smart contract ops и WS helpers.

## Auth / Limits / Errors

### Auth

| Контекст | Значение | Описание |
| --- | --- | --- |
| SDK client config | API key + контекст клиента/подписи | Auth основан на API key и параметрах клиента. |

### Limits

| Контекст | Значение | Описание |
| --- | --- | --- |
| REST-вызовы через SDK | `15 req/s` | Лимиты REST наследуются от Open API. |

### Error Codes

| Code | Где | Описание |
| --- | --- | --- |
| N/A | TypeScript SDK | Ошибки типизируются на уровне SDK/HTTP; детальные имена во входных данных не предоставлены. |

## Endpoint / Channel / Methods

### Getting started

```bash
npm install @opinion-labs/opinion-clob-sdk
```

### Core blocks

- Overview / Getting Started
- Core Concepts
- API References (Methods/Models)
- Support

## Параметры

| Контекст | Параметр | Где | Тип | Required | Описание |
| --- | --- | --- | --- | --- | --- |
| Client init | `apiKey` | client config | string | Yes | API key для вызовов REST/WS через SDK. |
| Runtime | Node.js version | environment | string | Yes | Минимум Node.js `18+`. |
| Runtime | ESM support | environment | boolean | Yes | Пакет работает в `ESM-only` режиме. |
| Client init | chain/account/signer context | client config | object | Depends | Контекст для торговых и on-chain операций. |

## Ответы

- Методы возвращают типизированные структуры SDK.
- WS helper-ы создают подписки и stream callbacks.

## Примеры

```ts
import { OpinionClient } from '@opinion-labs/opinion-clob-sdk';

const client = new OpinionClient({
  apiKey: process.env.OPINION_API_KEY,
});

const markets = await client.getMarkets({ page: 1, limit: 20 });
```

## Caveats

- ESM-only: CommonJS проекты требуют адаптации (dynamic import / transpile strategy).
- Часть support-страниц недоступна (см. `source-gaps.md`).

## Source Links

- https://docs.opinion.trade/developer-guide/opinion-clob-typescript-sdk/overview
- https://docs.opinion.trade/developer-guide/opinion-clob-typescript-sdk/getting-started
- https://www.npmjs.com/package/@opinion-labs/opinion-clob-sdk
