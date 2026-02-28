from __future__ import annotations

import argparse
import asyncio
import json
from typing import Any

from .config import load_settings
from .models import User
from .openapi import OpinionOpenAPIClient
from .parsing import extract_market_id
from .store import SQLiteStore


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="opinotify-cli")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("init-db")

    p_user = sub.add_parser("upsert-user")
    p_user.add_argument("--user-id", required=True)
    p_user.add_argument("--chat-id", default=None)
    p_user.add_argument("--timezone", default="UTC")

    p_add_rule = sub.add_parser("add-rule")
    p_add_rule.add_argument("--user-id", required=True)
    p_add_rule.add_argument("--market-id", type=int, default=None)
    p_add_rule.add_argument("--outcome-id", default=None)
    p_add_rule.add_argument("--timeframe-sec", type=int, required=True)
    p_add_rule.add_argument("--threshold-pct", type=float, required=True)
    p_add_rule.add_argument("--direction", choices=["up", "down", "both"], required=True)
    p_add_rule.add_argument("--cooldown-sec", type=int, default=300)
    p_add_rule.add_argument("--name", default=None)
    p_add_rule.add_argument("--inactive", action="store_true")

    p_list_rules = sub.add_parser("list-rules")
    p_list_rules.add_argument("--user-id", required=True)

    p_set_rule = sub.add_parser("set-rule-active")
    p_set_rule.add_argument("--rule-id", type=int, required=True)
    p_set_rule.add_argument("--active", type=int, choices=[0, 1], required=True)

    p_delete_rule = sub.add_parser("delete-rule")
    p_delete_rule.add_argument("--rule-id", type=int, required=True)

    p_inspect = sub.add_parser("inspect-market-data")
    p_inspect.add_argument("--page", type=int, default=1)
    p_inspect.add_argument("--limit", type=int, default=20)
    p_inspect.add_argument("--market-id", type=int, default=None)
    p_inspect.add_argument("--max-chars", type=int, default=12000)
    p_inspect.add_argument("--full-page-json", action="store_true")

    sub.add_parser("list-active-rules")
    return parser


def _as_market_list(result: Any) -> list[dict[str, Any]]:
    if isinstance(result, list):
        return [item for item in result if isinstance(item, dict)]
    if isinstance(result, dict):
        for key in ("markets", "items", "list", "rows", "data"):
            value = result.get(key)
            if isinstance(value, list):
                return [item for item in value if isinstance(item, dict)]
    return []


def _print_json(label: str, payload: Any, max_chars: int) -> None:
    print(label)
    rendered = json.dumps(payload, indent=2, ensure_ascii=False)
    if max_chars > 0 and len(rendered) > max_chars:
        print(rendered[:max_chars])
        print(f"... truncated {len(rendered) - max_chars} chars")
        return
    print(rendered)


async def run_command(args: argparse.Namespace) -> int:
    settings = load_settings()

    if args.command == "inspect-market-data":
        client = OpinionOpenAPIClient(settings)
        page_payload = await client.fetch_market_page_payload(page=args.page, limit=args.limit)
        result = page_payload.get("result")
        markets = _as_market_list(result)

        print(f"page={args.page} limit={args.limit} markets_in_page={len(markets)}")
        if isinstance(page_payload, dict):
            print(f"top_level_keys={sorted(page_payload.keys())}")

        if args.full_page_json:
            _print_json("PAGE_JSON", page_payload, args.max_chars)

        chosen_market_id = args.market_id
        if chosen_market_id is None and markets:
            chosen_market_id = extract_market_id(markets[0])

        if markets:
            _print_json("FIRST_MARKET", markets[0], args.max_chars)
            print(f"first_market_keys={sorted(markets[0].keys())}")

        if chosen_market_id is None:
            print("market_id not detected, pass --market-id explicitly")
            return 0

        detail_payload = await client.fetch_market_detail_payload(chosen_market_id)
        print(f"detail_market_id={chosen_market_id}")
        _print_json("DETAIL_JSON", detail_payload, args.max_chars)
        return 0

    store = SQLiteStore(settings.db_path)
    await store.initialize()

    if args.command == "init-db":
        print(f"db initialized at {settings.db_path}")
        return 0

    if args.command == "upsert-user":
        await store.upsert_user(User(user_id=args.user_id, telegram_chat_id=args.chat_id, timezone=args.timezone))
        print(f"user upserted: {args.user_id}")
        return 0

    if args.command == "add-rule":
        rule_id = await store.add_rule(
            user_id=args.user_id,
            market_id=args.market_id,
            outcome_id=args.outcome_id,
            timeframe_sec=args.timeframe_sec,
            threshold_pct=args.threshold_pct,
            direction=args.direction,
            cooldown_sec=args.cooldown_sec,
            name=args.name,
            is_active=not args.inactive,
        )
        print(f"rule created: {rule_id}")
        return 0

    if args.command == "list-rules":
        rules = await store.list_rules_for_user(args.user_id)
        if not rules:
            print("no rules")
            return 0
        for rule in rules:
            print(
                f"rule_id={rule.rule_id} name={rule.name!r} user={rule.user_id} market={rule.market_id} outcome={rule.outcome_id} "
                f"timeframe={rule.timeframe_sec}s threshold={rule.threshold_pct}% "
                f"direction={rule.direction} cooldown={rule.cooldown_sec}s active={int(rule.is_active)}"
            )
        return 0

    if args.command == "set-rule-active":
        await store.set_rule_active(args.rule_id, bool(args.active))
        print(f"rule {args.rule_id} active={args.active}")
        return 0

    if args.command == "delete-rule":
        await store.delete_rule(args.rule_id)
        print(f"rule deleted: {args.rule_id}")
        return 0

    if args.command == "list-active-rules":
        rules = await store.list_active_rules()
        if not rules:
            print("no active rules")
            return 0
        for rule in rules:
            print(
                f"rule_id={rule.rule_id} name={rule.name!r} user={rule.user_id} market={rule.market_id} outcome={rule.outcome_id} "
                f"timeframe={rule.timeframe_sec}s threshold={rule.threshold_pct}% "
                f"direction={rule.direction} cooldown={rule.cooldown_sec}s"
            )
        return 0

    raise RuntimeError(f"unknown command {args.command}")


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    asyncio.run(run_command(args))


if __name__ == "__main__":
    main()
