# Opinion CLOB Python SDK: Overview

## Назначение

Вводный раздел по `opinion_clob_sdk`: установка, быстрый старт, конфигурация и архитектурные принципы.

## Ключевые концепции

- Пакет: `opinion_clob_sdk`
- Install: `pip install opinion_clob_sdk`
- Поддержка BNB Chain (`chain_id=56`)
- EIP-712 signing
- Единый клиент для Data + Trading + on-chain операций
- Встроенные оптимизации (включая caching)

## Auth / Limits / Errors

### Auth

| Контекст | Значение | Описание |
| --- | --- | --- |
| SDK client config | API key | API-вызовы используют API key через контракт Open API. |

### Limits

| Контекст | Значение | Описание |
| --- | --- | --- |
| REST-вызовы через SDK | `15 req/s` | Лимиты наследуются от Open API при обращении к REST-слою. |

### Error Codes

| Code | Где | Описание |
| --- | --- | --- |
| `InvalidParamError` | SDK | Ошибка валидации входных параметров. |
| `OpenApiError` | SDK/Open API | Ошибка ответа Open API. |
| `BalanceNotEnough` | SDK | Недостаточный баланс для операции. |
| `NoPositionsToRedeem` | SDK | Нет позиций для redeem. |
| `InsufficientGasBalance` | SDK | Недостаточно газа для on-chain операции. |

## Endpoint / Channel / Methods

### Getting started

```bash
pip install opinion_clob_sdk
```

### High-level method groups

- Market Data
- Trading
- User Data
- Smart Contract ops

## Параметры

| Контекст | Параметр | Где | Тип | Required | Описание |
| --- | --- | --- | --- | --- | --- |
| Client init | `api_key` | Client config | string | Yes | API key для запросов к Open API. |
| Client init | `chain_id` | Client config | number | Yes (для BNB Chain) | Для BNB Chain используется `56`. |
| Client init | `signer` / `account` | Client config | object | Depends | Контекст подписи/аккаунта для торговых и on-chain операций. |

## Ответы

- Методы data/trading возвращают типизированные модели SDK или envelope Open API (в зависимости от вызова).
- On-chain операции возвращают tx-related результаты/статусы.

## Примеры

```python
from opinion_clob_sdk import OpinionClient

client = OpinionClient(api_key="<API_KEY>", chain_id=56)
markets = client.get_markets(page=1, limit=20)
```

## Caveats

- Полный API конструктора клиента и конфигурации не был предоставлен во входных данных.
- Разделы FAQ/Troubleshooting частично недоступны (см. `source-gaps.md`).

## Source Links

- https://docs.opinion.trade/developer-guide/opinion-clob-python-sdk/overview
- https://docs.opinion.trade/developer-guide/opinion-clob-python-sdk/getting-started
- https://pypi.org/
