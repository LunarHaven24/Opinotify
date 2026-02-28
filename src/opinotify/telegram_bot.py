from __future__ import annotations

import asyncio
import json
import logging
from collections.abc import Awaitable, Callable
from typing import Any
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from .config import Settings
from .models import MarketSummary, User
from .openapi import OpinionOpenAPIClient
from .store import SQLiteStore

logger = logging.getLogger(__name__)

RulesChangedCallback = Callable[[], Awaitable[None]]

SESSION_ADD_RULE_MARKET = "add_rule_market"
SESSION_ADD_RULE_OUTCOME = "add_rule_outcome"
SESSION_ADD_RULE_TIMEFRAME = "add_rule_timeframe"
SESSION_ADD_RULE_THRESHOLD = "add_rule_threshold"
SESSION_ADD_RULE_DIRECTION = "add_rule_direction"
SESSION_ADD_RULE_COOLDOWN = "add_rule_cooldown"
SESSION_ADD_RULE_NAME_INPUT = "add_rule_name_input"
SESSION_EDIT_RULE_MENU = "edit_rule_menu"
SESSION_EDIT_RULE_CUSTOM_INPUT = "edit_rule_custom_input"
SESSION_FIND_MARKET_BROWSE = "find_market_browse"
SESSION_RULE_NAME_INPUT = "rule_name_input"
ADD_RULE_STATES = {
    SESSION_ADD_RULE_MARKET,
    SESSION_ADD_RULE_OUTCOME,
    SESSION_ADD_RULE_TIMEFRAME,
    SESSION_ADD_RULE_THRESHOLD,
    SESSION_ADD_RULE_DIRECTION,
    SESSION_ADD_RULE_COOLDOWN,
    SESSION_ADD_RULE_NAME_INPUT,
}

BTN_ADD_RULE = "➕ New Rule"
BTN_RULES = "📋 My Rules"
BTN_FIND_MARKET = "🔎 Markets"
BTN_STATUS = "📊 Status"
BTN_HELP = "❓ Help"
BTN_CANCEL = "✖️ Cancel Wizard"


class TelegramBotService:
    def __init__(
        self,
        settings: Settings,
        store: SQLiteStore,
        on_rules_changed: RulesChangedCallback | None = None,
    ) -> None:
        if not settings.telegram_bot_token:
            raise ValueError("telegram bot token is required")
        self._settings = settings
        self._store = store
        self._openapi = OpinionOpenAPIClient(settings)
        self._token = settings.telegram_bot_token
        self._api_base = settings.telegram_api_base.rstrip("/")
        self._on_rules_changed = on_rules_changed
        self._stop = asyncio.Event()
        self._offset: int | None = None
        self._active_callback_message_ids: dict[str, int] = {}
        self._bot_username: str | None = None

    async def run_forever(self) -> None:
        backoff = self._settings.telegram_retry_min_sec
        while not self._stop.is_set():
            try:
                updates = await asyncio.to_thread(self._get_updates_sync, self._offset)
                for update in updates:
                    update_id = update.get("update_id")
                    if isinstance(update_id, int):
                        self._offset = update_id + 1
                    try:
                        await self._handle_update(update)
                    except Exception:
                        logger.exception("Failed to process Telegram update")
                backoff = self._settings.telegram_retry_min_sec
            except asyncio.CancelledError:
                raise
            except Exception:
                logger.exception("Telegram polling failed")
                await asyncio.sleep(backoff)
                backoff = min(backoff * 2, self._settings.telegram_retry_max_sec)

    async def stop(self) -> None:
        self._stop.set()

    def _get_updates_sync(self, offset: int | None) -> list[dict[str, Any]]:
        payload: dict[str, Any] = {
            "timeout": int(self._settings.telegram_poll_timeout_sec),
            "allowed_updates": ["message", "callback_query", "inline_query"],
        }
        if offset is not None:
            payload["offset"] = offset
        response = self._api_call_sync("getUpdates", payload)
        result = response.get("result")
        if isinstance(result, list):
            return [item for item in result if isinstance(item, dict)]
        return []

    def _api_call_sync(self, method: str, payload: dict[str, Any]) -> dict[str, Any]:
        url = f"{self._api_base}/bot{self._token}/{method}"
        data = json.dumps(payload).encode("utf-8")
        request = Request(
            url,
            method="POST",
            data=data,
            headers={"content-type": "application/json", "accept": "application/json"},
        )
        timeout = max(10, int(self._settings.telegram_poll_timeout_sec) + 5)
        try:
            with urlopen(request, timeout=timeout) as response:
                parsed = json.loads(response.read().decode("utf-8"))
        except HTTPError as exc:
            details = ""
            try:
                body = exc.read().decode("utf-8", errors="replace")
                if body:
                    details = f" body={body}"
            except Exception:
                details = ""
            raise RuntimeError(f"Telegram API {method} HTTP {exc.code}:{details}") from exc
        if not isinstance(parsed, dict):
            raise RuntimeError(f"Unexpected Telegram response type: {type(parsed).__name__}")
        if not parsed.get("ok"):
            raise RuntimeError(f"Telegram API {method} failed: {parsed!r}")
        return parsed

    async def _send_text(self, chat_id: str, text: str, reply_markup: dict[str, Any] | None = None) -> None:
        chunks = self._split_chunks(text, 4000)
        if len(chunks) == 1 and await self._try_edit_active_message(chat_id, chunks[0], reply_markup):
            return
        for index, chunk in enumerate(chunks):
            payload: dict[str, Any] = {
                "chat_id": chat_id,
                "text": chunk,
                "disable_web_page_preview": True,
            }
            if reply_markup is not None and index == 0:
                payload["reply_markup"] = reply_markup
            await asyncio.to_thread(self._api_call_sync, "sendMessage", payload)

    async def _send_photo(
        self,
        chat_id: str,
        photo_url: str,
        caption: str,
        reply_markup: dict[str, Any] | None = None,
    ) -> None:
        payload: dict[str, Any] = {
            "chat_id": chat_id,
            "photo": photo_url,
            "caption": caption[:1024],
        }
        if reply_markup is not None:
            payload["reply_markup"] = reply_markup
        await asyncio.to_thread(self._api_call_sync, "sendPhoto", payload)

    async def _answer_callback(self, callback_query_id: str, text: str | None = None) -> None:
        payload: dict[str, Any] = {"callback_query_id": callback_query_id}
        if text:
            payload["text"] = text
            payload["show_alert"] = False
        await asyncio.to_thread(self._api_call_sync, "answerCallbackQuery", payload)

    @staticmethod
    def _split_chunks(text: str, max_len: int) -> list[str]:
        if len(text) <= max_len:
            return [text]
        chunks: list[str] = []
        start = 0
        while start < len(text):
            end = min(start + max_len, len(text))
            chunks.append(text[start:end])
            start = end
        return chunks

    async def _try_edit_active_message(
        self,
        chat_id: str,
        text: str,
        reply_markup: dict[str, Any] | None,
    ) -> bool:
        message_id = self._active_callback_message_ids.get(chat_id)
        if message_id is None:
            return False

        if reply_markup is not None:
            is_inline = isinstance(reply_markup, dict) and "inline_keyboard" in reply_markup and "keyboard" not in reply_markup
            if not is_inline:
                return False

        payload: dict[str, Any] = {
            "chat_id": chat_id,
            "message_id": message_id,
            "text": text,
            "disable_web_page_preview": True,
        }
        if reply_markup is not None:
            payload["reply_markup"] = reply_markup

        try:
            await asyncio.to_thread(self._api_call_sync, "editMessageText", payload)
            return True
        except Exception as exc:
            if self._is_message_not_modified_error(exc):
                return True
            logger.debug(
                "Failed to edit message in-place chat_id=%s message_id=%s",
                chat_id,
                message_id,
                exc_info=True,
            )
            return False

    @staticmethod
    def _is_message_not_modified_error(exc: Exception) -> bool:
        return "message is not modified" in str(exc).lower()

    async def _handle_update(self, update: dict[str, Any]) -> None:
        inline_query = update.get("inline_query")
        if isinstance(inline_query, dict):
            await self._handle_inline_query(inline_query)
            return

        callback_query = update.get("callback_query")
        if isinstance(callback_query, dict):
            await self._handle_callback_query(callback_query)
            return

        message = update.get("message")
        if not isinstance(message, dict):
            return

        chat = message.get("chat")
        if not isinstance(chat, dict):
            return

        chat_id_value = chat.get("id")
        if chat_id_value is None:
            return
        chat_id = str(chat_id_value)

        await self._ensure_user(chat_id)

        text = message.get("text")
        if not isinstance(text, str):
            return
        text = text.strip()

        if text.startswith("/"):
            command, args = self._parse_command(text)
            if not command:
                return
            await self._handle_command(chat_id, command, args)
            return

        if await self._handle_menu_button(chat_id, text):
            return

        if await self._handle_session_input(chat_id, text):
            return

    async def _handle_inline_query(self, inline_query: dict[str, Any]) -> None:
        inline_query_id = inline_query.get("id")
        if not isinstance(inline_query_id, str):
            return

        query_raw = inline_query.get("query")
        query = query_raw.strip() if isinstance(query_raw, str) else ""

        offset_raw = inline_query.get("offset")
        try:
            offset = max(0, int(offset_raw)) if isinstance(offset_raw, str) and offset_raw.strip() else 0
        except ValueError:
            offset = 0

        page_size = 10

        if not query:
            matches = await self._store.list_market_index(limit=page_size + 1, offset=offset)
        elif len(query) < 2:
            await self._answer_inline_query(
                inline_query_id=inline_query_id,
                results=[],
                next_offset="",
                switch_pm_text="Type at least 2 characters",
                switch_pm_parameter="find",
            )
            return
        else:
            matches = await self._search_markets(query=query, limit=page_size + 1, offset=offset)
        has_next = len(matches) > page_size
        items = matches[:page_size]
        next_offset = str(offset + page_size) if has_next else ""
        bot_username = await self._get_bot_username()

        results = [self._build_inline_market_result(item, bot_username) for item in items]
        await self._answer_inline_query(
            inline_query_id=inline_query_id,
            results=results,
            next_offset=next_offset,
        )

    async def _answer_inline_query(
        self,
        inline_query_id: str,
        results: list[dict[str, Any]],
        next_offset: str = "",
        switch_pm_text: str | None = None,
        switch_pm_parameter: str | None = None,
    ) -> None:
        payload: dict[str, Any] = {
            "inline_query_id": inline_query_id,
            "results": results,
            "cache_time": 1,
            "is_personal": True,
            "next_offset": next_offset,
        }
        if switch_pm_text and switch_pm_parameter:
            payload["switch_pm_text"] = switch_pm_text
            payload["switch_pm_parameter"] = switch_pm_parameter
        await asyncio.to_thread(self._api_call_sync, "answerInlineQuery", payload)

    async def _get_bot_username(self) -> str | None:
        if self._bot_username:
            return self._bot_username
        try:
            response = await asyncio.to_thread(self._api_call_sync, "getMe", {})
        except Exception:
            logger.exception("Failed to fetch bot username via getMe")
            return None

        result = response.get("result")
        if not isinstance(result, dict):
            return None
        username = result.get("username")
        if isinstance(username, str) and username.strip():
            self._bot_username = username.strip()
            return self._bot_username
        return None

    async def _handle_callback_query(self, callback_query: dict[str, Any]) -> None:
        callback_id = callback_query.get("id")
        data = callback_query.get("data")
        message = callback_query.get("message")
        if not isinstance(callback_id, str) or not isinstance(data, str) or not isinstance(message, dict):
            return

        chat = message.get("chat")
        if not isinstance(chat, dict):
            return

        chat_id_value = chat.get("id")
        if chat_id_value is None:
            return
        chat_id = str(chat_id_value)
        callback_message_id = message.get("message_id")
        if isinstance(callback_message_id, int):
            self._active_callback_message_ids[chat_id] = callback_message_id

        try:
            await self._ensure_user(chat_id)

            if data.startswith("ar:"):
                await self._handle_add_rule_callback(chat_id, data)
                await self._answer_callback(callback_id, "✅ Done")
                return
            if data.startswith("rr:"):
                await self._handle_rules_callback(chat_id, data)
                await self._answer_callback(callback_id, "✅ Done")
                return
            if data.startswith("er:"):
                await self._handle_edit_rule_callback(chat_id, data)
                await self._answer_callback(callback_id, "✅ Done")
                return
            if data.startswith("fm:"):
                callback_text = await self._handle_find_market_callback(chat_id, data)
                await self._answer_callback(callback_id, callback_text or "✅ Done")
                return

            await self._answer_callback(callback_id, "Unknown action")
        finally:
            if isinstance(callback_message_id, int):
                current = self._active_callback_message_ids.get(chat_id)
                if current == callback_message_id:
                    self._active_callback_message_ids.pop(chat_id, None)

    async def _handle_command(self, chat_id: str, command: str, args: list[str]) -> None:
        if command == "/start":
            await self._cmd_start(chat_id, args)
            return
        if command == "/help":
            await self._cmd_help(chat_id)
            return
        if command == "/rules":
            await self._cmd_rules(chat_id)
            return
        if command == "/find_market":
            await self._cmd_find_market(chat_id, args)
            return
        if command == "/find":
            await self._cmd_find_market(chat_id, args)
            return
        if command == "/add_rule":
            await self._cmd_add_rule(chat_id, args)
            return
        if command == "/delete_rule":
            await self._cmd_delete_rule(chat_id, args)
            return
        if command == "/name_rule":
            await self._cmd_name_rule(chat_id, args)
            return
        if command == "/activate_rule":
            await self._cmd_set_rule_active(chat_id, args, active=True)
            return
        if command == "/deactivate_rule":
            await self._cmd_set_rule_active(chat_id, args, active=False)
            return
        if command == "/status":
            await self._cmd_status(chat_id)
            return
        if command == "/cancel":
            await self._store.clear_bot_session(chat_id)
            await self._send_text(chat_id, "Wizard cancelled", reply_markup=self._main_menu_keyboard())
            return

        await self._send_text(chat_id, "Unknown command. Use /help", reply_markup=self._main_menu_keyboard())

    @staticmethod
    def _parse_command(text: str) -> tuple[str, list[str]]:
        parts = text.split()
        if not parts:
            return "", []
        command = parts[0].split("@", 1)[0].lower()
        return command, parts[1:]

    async def _ensure_user(self, chat_id: str) -> None:
        await self._store.upsert_user(User(user_id=chat_id, telegram_chat_id=chat_id, timezone="UTC"))

    @staticmethod
    def _main_menu_keyboard() -> dict[str, Any]:
        return {
            "keyboard": [
                [{"text": BTN_RULES}, {"text": BTN_ADD_RULE}],
                [{"text": BTN_FIND_MARKET}],
                [{"text": BTN_STATUS}, {"text": BTN_HELP}],
                [{"text": BTN_CANCEL}],
            ],
            "resize_keyboard": True,
            "is_persistent": True,
        }

    async def _handle_menu_button(self, chat_id: str, text: str) -> bool:
        if text == BTN_ADD_RULE:
            await self._store.clear_bot_session(chat_id)
            await self._cmd_add_rule(chat_id, [])
            return True
        if text == BTN_RULES:
            await self._store.clear_bot_session(chat_id)
            await self._cmd_rules(chat_id)
            return True
        if text == BTN_FIND_MARKET:
            await self._store.clear_bot_session(chat_id)
            await self._send_find_market_entry_card(chat_id)
            return True
        if text == BTN_STATUS:
            await self._store.clear_bot_session(chat_id)
            await self._cmd_status(chat_id)
            return True
        if text == BTN_HELP:
            await self._store.clear_bot_session(chat_id)
            await self._cmd_help(chat_id)
            return True
        if text == BTN_CANCEL:
            await self._store.clear_bot_session(chat_id)
            await self._send_text(chat_id, "Cancelled")
            return True
        return False

    async def _send_find_market_entry_card(self, chat_id: str, query: str = "") -> None:
        await self._store.clear_bot_session(chat_id)
        prepared_query = query.strip()
        card_text = "Find markets\nChoose how to discover markets."
        if prepared_query:
            card_text = (
                "Find markets\n"
                f"Prepared query: {prepared_query}\n"
                "Tap search to open inline results with image previews."
            )
        await self._send_text(
            chat_id,
            card_text,
            reply_markup={
                "inline_keyboard": [
                    [{"text": "🔎 Search in this chat", "switch_inline_query_current_chat": prepared_query}],
                    [{"text": "📚 Browse markets", "callback_data": "fm:browse:0"}],
                    [{"text": "✖️ Close", "callback_data": "fm:close:1"}],
                ]
            },
        )

    async def _cmd_start(self, chat_id: str, args: list[str] | None = None) -> None:
        market_id: int | None = None
        if args:
            market_id = self._parse_start_market_payload(args[0])

        if market_id is not None:
            await self._store.clear_bot_session(chat_id)
            await self._open_add_rule_after_market_selected(chat_id, {}, market_id)
            return

        await self._send_text(
            chat_id,
            (
                "Opinotify is ready.\n"
                "Create rules and get alerts when market prices move.\n\n"
                "Use the menu below or /help."
            ),
            reply_markup=self._main_menu_keyboard(),
        )

    async def _cmd_help(self, chat_id: str) -> None:
        bot_username = await self._get_bot_username()
        inline_trigger = f"@{bot_username} <query>" if bot_username else "@<bot_username> <query>"
        await self._send_text(
            chat_id,
            (
                "MAIN COMMANDS\n"
                "• /start\n"
                "• /help\n"
                "• /status\n"
                "• /rules\n"
                "• /find [text]\n"
                "• /find_market [text]\n"
                "• /add_rule\n"
                "• /add_rule <market_id[:outcome_id]|all> <timeframe_min> <threshold_pct> <direction> [cooldown_min] [name]\n"
                "• /cancel\n"
                "\n"
                "RULE MANAGEMENT\n"
                "• /delete_rule <number|id:<rule_id>>\n"
                "• /name_rule <number|id:<rule_id>> <name>\n"
                "• /activate_rule <number|id:<rule_id>>\n"
                "• /deactivate_rule <number|id:<rule_id>>\n"
                "• <number> = index from /rules\n"
                "\n"
                "INLINE SEARCH\n"
                f"• {inline_trigger}\n"
                "• or use /find or /find_market\n"
                "• select market -> '➕ Add alert in DM'\n"
                "• in wizard, after market selection you can pick specific outcome\n"
                "\n"
                "PARAMETERS\n"
                "• market_id:outcome_id tracks a specific outcome in a multi-outcome market\n"
                "• direction: up | down | both\n"
                "• cooldown_min: 0 disables cooldown"
            ),
            reply_markup=self._main_menu_keyboard(),
        )

    async def _cmd_rules(self, chat_id: str) -> None:
        rules = await self._store.list_rules_for_user(chat_id)
        if not rules:
            await self._send_text(chat_id, "No rules yet. Use /add_rule")
            return

        await self._send_rules_card(chat_id, rules)

    async def _cmd_find_market(self, chat_id: str, args: list[str]) -> None:
        if not args:
            await self._send_find_market_entry_card(chat_id)
            return
        query = " ".join(args).strip()
        if len(query) < 2:
            await self._send_text(chat_id, "Query is too short")
            return
        await self._send_find_market_entry_card(chat_id, query=query)

    async def _cmd_add_rule(self, chat_id: str, args: list[str]) -> None:
        if not args:
            await self._store.set_bot_session(chat_id, SESSION_ADD_RULE_MARKET, {}, ttl_sec=900)
            await self._send_add_rule_market_card(chat_id)
            return

        if len(args) < 4:
            await self._send_text(
                chat_id,
                "Usage: /add_rule <market_id[:outcome_id]|all> <timeframe_min> <threshold_pct> <direction> [cooldown_min] [name]",
            )
            return

        market_raw, timeframe_raw, threshold_raw, direction_raw = args[:4]
        cooldown_raw = "5"
        name_raw = ""
        if len(args) >= 5:
            try:
                int(args[4])
            except ValueError:
                name_raw = " ".join(args[4:])
            else:
                cooldown_raw = args[4]
                if len(args) >= 6:
                    name_raw = " ".join(args[5:])

        market_id, outcome_id, market_parse_error = self._parse_market_scope_token(market_raw)
        if market_parse_error is not None:
            await self._send_text(chat_id, market_parse_error)
            return
        try:
            timeframe_min = int(timeframe_raw)
            timeframe_sec = timeframe_min * 60
            threshold_pct = float(threshold_raw)
            direction = direction_raw.lower()
            cooldown_min = int(cooldown_raw)
            cooldown_sec = cooldown_min * 60
        except ValueError:
            await self._send_text(chat_id, "Invalid numeric value. Check command format in /help")
            return

        validation_error = self._validate_rule_input(
            market_id=market_id,
            outcome_id=outcome_id,
            timeframe_sec=timeframe_sec,
            threshold_pct=threshold_pct,
            direction=direction,
            cooldown_sec=cooldown_sec,
        )
        if validation_error:
            await self._send_text(chat_id, validation_error)
            return

        name = self._normalize_rule_name(name_raw)
        if name_raw and name is None:
            await self._send_text(chat_id, "name must be 1..80 characters")
            return

        await self._create_rule(
            chat_id=chat_id,
            market_id=market_id,
            outcome_id=outcome_id,
            timeframe_sec=timeframe_sec,
            threshold_pct=threshold_pct,
            direction=direction,
            cooldown_sec=cooldown_sec,
            name=name,
        )

    async def _handle_session_input(self, chat_id: str, text: str) -> bool:
        session = await self._store.get_bot_session(chat_id)
        if session is None:
            return False

        state, payload = session

        if state == SESSION_ADD_RULE_NAME_INPUT:
            parsed = self._parse_rule_payload_with_cooldown(payload)
            if parsed is None:
                await self._store.clear_bot_session(chat_id)
                await self._send_text(chat_id, "Wizard state incomplete, restart with /add_rule")
                return True

            market_id, outcome_id, timeframe_sec, threshold_pct, direction, cooldown_sec = parsed
            raw_name = text.strip()
            if raw_name.lower() in {"-", "skip", "none"}:
                name = None
            else:
                name = self._normalize_rule_name(raw_name)
                if name is None:
                    await self._send_text(chat_id, "Name must be 1..80 characters. Send again or /cancel.")
                    return True

            await self._store.clear_bot_session(chat_id)
            await self._create_rule(
                chat_id=chat_id,
                market_id=market_id,
                outcome_id=outcome_id,
                timeframe_sec=timeframe_sec,
                threshold_pct=threshold_pct,
                direction=direction,
                cooldown_sec=cooldown_sec,
                name=name,
            )
            return True

        if state == SESSION_RULE_NAME_INPUT:
            rule_id_raw = payload.get("rule_id")
            try:
                rule_id = int(rule_id_raw)
            except (TypeError, ValueError):
                await self._store.clear_bot_session(chat_id)
                await self._send_text(chat_id, "Rename session invalid. Open /rules again.")
                return True

            if not await self._is_user_rule(chat_id, rule_id):
                await self._store.clear_bot_session(chat_id)
                await self._send_text(chat_id, f"Rule #{rule_id} not found")
                return True

            raw_name = text.strip()
            if raw_name.lower() in {"-", "clear", "none"}:
                name = None
            else:
                name = self._normalize_rule_name(raw_name)
                if name is None:
                    await self._send_text(chat_id, "Name must be 1..80 characters. Send again or /cancel.")
                    return True

            await self._store.set_rule_name(rule_id, name)
            await self._store.clear_bot_session(chat_id)
            index_map = await self._get_user_rule_index_map(chat_id)
            display_number = index_map.get(rule_id, rule_id)
            await self._send_text(chat_id, f"Rule #{display_number} name updated")
            await self._cmd_rules(chat_id)
            return True

        if state == SESSION_EDIT_RULE_CUSTOM_INPUT:
            parsed = self._parse_edit_payload(payload)
            if parsed is None:
                await self._store.clear_bot_session(chat_id)
                await self._send_text(chat_id, "Edit session invalid. Open /rules and press Edit")
                return True

            custom_field = str(payload.get("custom_field", "")).strip().lower()
            rule_id, market_id, outcome_id, timeframe_sec, threshold_pct, direction, cooldown_sec, is_active = parsed
            raw_value = text.strip().replace(",", ".")

            if custom_field == "tf":
                try:
                    timeframe_min = int(raw_value)
                except ValueError:
                    await self._send_text(chat_id, self._custom_edit_prompt("tf"))
                    return True
                timeframe_sec = timeframe_min * 60
            elif custom_field == "th":
                try:
                    threshold_pct = float(raw_value)
                except ValueError:
                    await self._send_text(chat_id, self._custom_edit_prompt("th"))
                    return True
            elif custom_field == "cd":
                try:
                    cooldown_min = int(raw_value)
                except ValueError:
                    await self._send_text(chat_id, self._custom_edit_prompt("cd"))
                    return True
                cooldown_sec = cooldown_min * 60
            else:
                await self._store.clear_bot_session(chat_id)
                await self._send_text(chat_id, "Edit session invalid. Open /rules and press Edit")
                return True

            validation_error = self._validate_rule_input(
                market_id=market_id,
                outcome_id=outcome_id,
                timeframe_sec=timeframe_sec,
                threshold_pct=threshold_pct,
                direction=direction,
                cooldown_sec=cooldown_sec,
            )
            if validation_error:
                await self._send_text(chat_id, f"{validation_error}\n{self._custom_edit_prompt(custom_field)}")
                return True

            next_payload = {
                "rule_id": rule_id,
                "market_id": market_id,
                "outcome_id": outcome_id,
                "timeframe_sec": timeframe_sec,
                "threshold_pct": threshold_pct,
                "direction": direction,
                "cooldown_sec": cooldown_sec,
                "is_active": is_active,
            }
            await self._save_edited_rule(next_payload)
            await self._store.set_bot_session(chat_id, SESSION_EDIT_RULE_MENU, next_payload, ttl_sec=900)
            await self._send_edit_rule_card(chat_id, next_payload)
            return True

        if state == SESSION_EDIT_RULE_MENU:
            await self._send_text(chat_id, "Use edit buttons (including ⌨️ Custom), or /cancel to exit")
            return True

        await self._store.clear_bot_session(chat_id)
        return False

    async def _handle_rules_callback(self, chat_id: str, data: str) -> None:
        parts = data.split(":")
        if len(parts) != 3:
            return
        _, action, rule_id_raw = parts

        try:
            rule_id = int(rule_id_raw)
        except ValueError:
            return

        rule = await self._store.get_rule_for_user(chat_id, rule_id)
        if rule is None:
            await self._send_text(chat_id, f"Rule #{rule_id} not found")
            return

        if action == "toggle":
            await self._store.set_rule_active(rule_id, not rule.is_active)
            await self._notify_rules_changed()
            await self._cmd_rules(chat_id)
            return

        if action == "del":
            await self._store.delete_rule(rule_id)
            await self._notify_rules_changed()
            await self._cmd_rules(chat_id)
            return

        if action == "edit":
            payload = {
                "rule_id": rule.rule_id,
                "market_id": rule.market_id,
                "outcome_id": rule.outcome_id,
                "timeframe_sec": rule.timeframe_sec,
                "threshold_pct": rule.threshold_pct,
                "direction": rule.direction,
                "cooldown_sec": rule.cooldown_sec,
                "is_active": rule.is_active,
            }
            await self._store.set_bot_session(chat_id, SESSION_EDIT_RULE_MENU, payload, ttl_sec=900)
            await self._send_edit_rule_card(chat_id, payload)
            return

        if action == "name":
            await self._store.set_bot_session(chat_id, SESSION_RULE_NAME_INPUT, {"rule_id": rule.rule_id}, ttl_sec=900)
            current = rule.name if rule.name else "(empty)"
            index_map = await self._get_user_rule_index_map(chat_id)
            display_number = index_map.get(rule.rule_id, rule.rule_id)
            await self._send_text(
                chat_id,
                f"Send new name for rule #{display_number}.\nCurrent: {current}\nSend '-' to clear the name.",
            )
            return

    async def _handle_edit_rule_callback(self, chat_id: str, data: str) -> None:
        parts = data.split(":")
        if len(parts) != 3:
            return
        _, key, value = parts

        session = await self._store.get_bot_session(chat_id)
        if session is None:
            await self._send_text(chat_id, "No active edit session. Open /rules and press Edit")
            return
        _, payload = session

        parsed = self._parse_edit_payload(payload)
        if parsed is None:
            await self._send_text(chat_id, "Edit session invalid. Open /rules and press Edit")
            await self._store.clear_bot_session(chat_id)
            return

        rule_id, market_id, outcome_id, timeframe_sec, threshold_pct, direction, cooldown_sec, is_active = parsed

        if key == "cancel":
            await self._store.clear_bot_session(chat_id)
            await self._send_text(chat_id, "Edit cancelled")
            return

        if key == "done":
            await self._store.clear_bot_session(chat_id)
            await self._cmd_rules(chat_id)
            return

        if key == "custom":
            if value not in {"tf", "th", "cd"}:
                return
            next_payload = {
                "rule_id": rule_id,
                "market_id": market_id,
                "outcome_id": outcome_id,
                "timeframe_sec": timeframe_sec,
                "threshold_pct": threshold_pct,
                "direction": direction,
                "cooldown_sec": cooldown_sec,
                "is_active": is_active,
                "custom_field": value,
            }
            await self._store.set_bot_session(chat_id, SESSION_EDIT_RULE_CUSTOM_INPUT, next_payload, ttl_sec=900)
            await self._send_text(chat_id, self._custom_edit_prompt(value))
            return

        if key == "market":
            if value == "all":
                market_id = None
                outcome_id = None
            elif value == "browse":
                await self._store.set_bot_session(chat_id, SESSION_EDIT_RULE_MENU, payload, ttl_sec=900)
                await self._send_market_browse_card(chat_id, prefix="er", offset=0)
                return
            else:
                return
        elif key == "mk":
            try:
                market_id = int(value)
            except ValueError:
                return
            if market_id <= 0:
                return
            outcome_id = None
        elif key == "mb":
            try:
                offset = int(value)
            except ValueError:
                return
            await self._store.set_bot_session(chat_id, SESSION_EDIT_RULE_MENU, payload, ttl_sec=900)
            await self._send_market_browse_card(chat_id, prefix="er", offset=offset)
            return
        elif key == "tf":
            try:
                timeframe_sec = int(value)
            except ValueError:
                return
        elif key == "th":
            try:
                threshold_pct = float(value)
            except ValueError:
                return
        elif key == "dir":
            if value not in {"up", "down", "both"}:
                return
            direction = value
        elif key == "cd":
            try:
                cooldown_sec = int(value)
            except ValueError:
                return
        else:
            return

        validation_error = self._validate_rule_input(
            market_id=market_id,
            outcome_id=outcome_id,
            timeframe_sec=timeframe_sec,
            threshold_pct=threshold_pct,
            direction=direction,
            cooldown_sec=cooldown_sec,
        )
        if validation_error:
            await self._send_text(chat_id, validation_error)
            return

        next_payload = {
            "rule_id": rule_id,
            "market_id": market_id,
            "outcome_id": outcome_id,
            "timeframe_sec": timeframe_sec,
            "threshold_pct": threshold_pct,
            "direction": direction,
            "cooldown_sec": cooldown_sec,
            "is_active": is_active,
        }
        await self._save_edited_rule(next_payload)
        await self._store.set_bot_session(chat_id, SESSION_EDIT_RULE_MENU, next_payload, ttl_sec=900)
        await self._send_edit_rule_card(chat_id, next_payload)

    async def _handle_find_market_callback(self, chat_id: str, data: str) -> str | None:
        parts = data.split(":")
        if len(parts) != 3:
            return "⚠️ Invalid action"
        _, key, value = parts

        if key == "close":
            await self._store.clear_bot_session(chat_id)
            await self._send_text(chat_id, "Find mode closed", reply_markup=self._main_menu_keyboard())
            return "Closed"

        if key == "new":
            await self._send_find_market_entry_card(chat_id)
            return "Opened"

        if key == "browse":
            await self._store.set_bot_session(
                chat_id,
                SESSION_FIND_MARKET_BROWSE,
                {"query": "*", "offset": 0},
                ttl_sec=900,
            )
            await self._send_find_market_results_card(chat_id, query="*", offset=0)
            return None

        session = await self._store.get_bot_session(chat_id)
        if session is None:
            await self._send_text(chat_id, "Search session expired. Use /find <text> again.")
            return "Session expired"
        state, payload = session
        if state != SESSION_FIND_MARKET_BROWSE:
            await self._send_text(chat_id, "Find mode is not active. Use /find <text>.")
            return "Find inactive"

        query_raw = payload.get("query")
        query = str(query_raw).strip() if query_raw is not None else ""
        if query != "*" and len(query) < 2:
            await self._store.clear_bot_session(chat_id)
            await self._send_text(chat_id, "Search session is invalid. Use /find <text> again.")
            return "Session invalid"

        current_offset_raw = payload.get("offset", 0)
        try:
            current_offset = max(0, int(current_offset_raw))
        except (TypeError, ValueError):
            current_offset = 0

        if key == "pg":
            try:
                offset = max(0, int(value))
            except ValueError:
                return "⚠️ Invalid page"
            payload["offset"] = offset
            await self._store.set_bot_session(chat_id, SESSION_FIND_MARKET_BROWSE, payload, ttl_sec=900)
            await self._send_find_market_results_card(chat_id, query=query, offset=offset)
            return None

        if key == "mk":
            try:
                market_id = int(value)
            except ValueError:
                return "⚠️ Invalid market"
            if market_id <= 0:
                return "⚠️ Invalid market"

            summaries = await self._store.get_market_summaries([market_id])
            summary = summaries.get(market_id)
            title = summary.title if summary is not None else f"Market #{market_id}"
            market_url = self._build_market_url(market_id, summary.slug if summary is not None else None)
            text = (
                f"Selected market\n"
                f"• Title: {title}\n"
                f"• Link: {market_url}"
            )
            reply_markup = {
                "inline_keyboard": [
                    [{"text": "➕ Add alert for this market", "callback_data": f"ar:mk:{market_id}"}],
                    [{"text": "⬅️ Back to results", "callback_data": f"fm:pg:{current_offset}"}],
                    [{"text": "✖️ Close", "callback_data": "fm:close:1"}],
                ]
            }
            thumbnail_url = summary.thumbnail_url if summary is not None else None
            if thumbnail_url:
                try:
                    await self._send_photo(chat_id, thumbnail_url, text, reply_markup=reply_markup)
                except Exception:
                    logger.warning("sendPhoto failed for market_id=%s, fallback to text", market_id, exc_info=True)
                    await self._send_text(chat_id, text, reply_markup=reply_markup)
            else:
                await self._send_text(chat_id, text, reply_markup=reply_markup)
            return f"#{market_id}"

        return "⚠️ Unknown action"

    async def _handle_add_rule_callback(self, chat_id: str, data: str) -> None:
        parts = data.split(":")
        if len(parts) != 3:
            return
        _, key, value = parts

        if key == "cancel":
            await self._store.clear_bot_session(chat_id)
            await self._send_text(chat_id, "Wizard cancelled")
            return

        session = await self._store.get_bot_session(chat_id)
        if session is None:
            await self._send_text(chat_id, "Add-rule session expired. Restart with /add_rule")
            return
        state, payload = session

        # Explicit bridge from find-market card to add-rule wizard with fixed market scope.
        if state == SESSION_FIND_MARKET_BROWSE and key == "mk":
            try:
                market_id = int(value)
            except ValueError:
                return
            if market_id <= 0:
                return
            next_payload = {"market_id": market_id}
            await self._open_add_rule_after_market_selected(chat_id, next_payload, market_id)
            return

        if state not in ADD_RULE_STATES:
            await self._send_text(chat_id, "Add-rule session expired. Restart with /add_rule")
            return

        allowed_keys_by_state: dict[str, set[str]] = {
            SESSION_ADD_RULE_MARKET: {"market", "mk", "mb"},
            SESSION_ADD_RULE_OUTCOME: {"oc"},
            SESSION_ADD_RULE_TIMEFRAME: {"tf"},
            SESSION_ADD_RULE_THRESHOLD: {"th"},
            SESSION_ADD_RULE_DIRECTION: {"dir"},
            SESSION_ADD_RULE_COOLDOWN: {"cd"},
            SESSION_ADD_RULE_NAME_INPUT: {"name"},
        }
        allowed_keys = allowed_keys_by_state.get(state, set())
        if key not in allowed_keys:
            await self._send_text(chat_id, "This button is stale. Restart with /add_rule")
            return

        if not self._is_add_rule_payload_valid_for_state(state, payload):
            await self._store.clear_bot_session(chat_id)
            await self._send_text(chat_id, "Add-rule session expired. Restart with /add_rule")
            return

        if key == "market":
            if value == "all":
                payload["market_id"] = None
                payload.pop("outcome_id", None)
                await self._store.set_bot_session(chat_id, SESSION_ADD_RULE_TIMEFRAME, payload, ttl_sec=900)
                await self._send_add_rule_timeframe_card(chat_id)
                return
            if value == "browse":
                await self._store.set_bot_session(chat_id, SESSION_ADD_RULE_MARKET, payload, ttl_sec=900)
                await self._send_market_browse_card(chat_id, prefix="ar", offset=0)
                return
            if value == "find":
                await self._send_find_market_entry_card(chat_id)
                return
            return

        if key == "mk":
            try:
                market_id = int(value)
            except ValueError:
                return
            if market_id <= 0:
                return
            payload["market_id"] = market_id
            payload.pop("outcome_id", None)
            await self._open_add_rule_after_market_selected(chat_id, payload, market_id)
            return

        if key == "mb":
            try:
                offset = int(value)
            except ValueError:
                return
            await self._store.set_bot_session(chat_id, SESSION_ADD_RULE_MARKET, payload, ttl_sec=900)
            await self._send_market_browse_card(chat_id, prefix="ar", offset=offset)
            return

        if key == "oc":
            options_raw = payload.get("outcome_options")
            options = options_raw if isinstance(options_raw, list) else []
            if value == "any":
                payload["outcome_id"] = None
            else:
                try:
                    option_idx = int(value)
                except ValueError:
                    return
                if option_idx <= 0 or option_idx > len(options):
                    await self._send_text(chat_id, "Outcome choice is stale. Pick market again.")
                    await self._store.clear_bot_session(chat_id)
                    return
                selected = options[option_idx - 1]
                if not isinstance(selected, dict):
                    await self._send_text(chat_id, "Outcome choice is invalid. Pick market again.")
                    await self._store.clear_bot_session(chat_id)
                    return
                outcome_id = str(selected.get("id", "")).strip()
                if not outcome_id:
                    await self._send_text(chat_id, "Outcome choice is invalid. Pick market again.")
                    await self._store.clear_bot_session(chat_id)
                    return
                payload["outcome_id"] = outcome_id
            payload.pop("outcome_options", None)
            await self._store.set_bot_session(chat_id, SESSION_ADD_RULE_TIMEFRAME, payload, ttl_sec=900)
            await self._send_add_rule_timeframe_card(
                chat_id,
                market_id=payload.get("market_id"),
                outcome_id=payload.get("outcome_id"),
            )
            return

        if key == "tf":
            try:
                timeframe_sec = int(value)
            except ValueError:
                return
            if timeframe_sec < 60 or timeframe_sec > self._settings.max_rule_timeframe_sec:
                return
            payload["timeframe_sec"] = timeframe_sec
            await self._store.set_bot_session(chat_id, SESSION_ADD_RULE_THRESHOLD, payload, ttl_sec=900)
            await self._send_add_rule_threshold_card(chat_id)
            return

        if key == "th":
            try:
                threshold_pct = float(value)
            except ValueError:
                return
            if threshold_pct <= 0 or threshold_pct > 100:
                return
            payload["threshold_pct"] = threshold_pct
            await self._store.set_bot_session(chat_id, SESSION_ADD_RULE_DIRECTION, payload, ttl_sec=900)
            await self._send_add_rule_direction_card(chat_id)
            return

        if key == "dir":
            if value not in {"up", "down", "both"}:
                return
            payload["direction"] = value
            await self._store.set_bot_session(chat_id, SESSION_ADD_RULE_COOLDOWN, payload, ttl_sec=900)
            await self._send_add_rule_cooldown_card(chat_id)
            return

        if key == "cd":
            try:
                cooldown_sec = int(value)
            except ValueError:
                return
            if cooldown_sec < 0:
                return

            parsed = self._parse_rule_payload(payload)
            if parsed is None:
                await self._send_text(chat_id, "Wizard state incomplete, restart with /add_rule")
                await self._store.clear_bot_session(chat_id)
                return
            payload["cooldown_sec"] = cooldown_sec
            await self._store.set_bot_session(chat_id, SESSION_ADD_RULE_NAME_INPUT, payload, ttl_sec=900)
            await self._send_add_rule_name_card(chat_id)
            return

        if key == "name" and value == "skip":
            parsed = self._parse_rule_payload_with_cooldown(payload)
            if parsed is None:
                await self._send_text(chat_id, "Wizard state incomplete, restart with /add_rule")
                await self._store.clear_bot_session(chat_id)
                return
            market_id, outcome_id, timeframe_sec, threshold_pct, direction, cooldown_sec = parsed
            await self._store.clear_bot_session(chat_id)
            await self._create_rule(
                chat_id=chat_id,
                market_id=market_id,
                outcome_id=outcome_id,
                timeframe_sec=timeframe_sec,
                threshold_pct=threshold_pct,
                direction=direction,
                cooldown_sec=cooldown_sec,
                name=None,
            )

    async def _open_add_rule_after_market_selected(self, chat_id: str, payload: dict[str, Any], market_id: int) -> None:
        options = await self._load_outcome_options_for_market(market_id)
        payload["market_id"] = market_id
        payload.pop("outcome_id", None)
        payload.pop("outcome_options", None)

        if options:
            payload["outcome_options"] = options
            await self._store.set_bot_session(chat_id, SESSION_ADD_RULE_OUTCOME, payload, ttl_sec=900)
            await self._send_add_rule_outcome_card(chat_id, market_id, options)
            return

        await self._store.set_bot_session(chat_id, SESSION_ADD_RULE_TIMEFRAME, payload, ttl_sec=900)
        await self._send_add_rule_timeframe_card(chat_id, market_id=market_id)

    async def _load_outcome_options_for_market(self, market_id: int, limit: int = 20) -> list[dict[str, str]]:
        outcomes = await self._store.list_market_outcomes(market_id, limit=limit)
        if not outcomes:
            try:
                fetched = await self._openapi.fetch_market_outcomes(market_id)
            except Exception:
                logger.warning("Failed to fetch market outcomes for market_id=%s", market_id, exc_info=True)
                fetched = []
            if fetched:
                await self._store.upsert_market_outcomes(fetched)
                outcomes = await self._store.list_market_outcomes(market_id, limit=limit)

        options: list[dict[str, str]] = []
        seen_ids: set[str] = set()
        for outcome in outcomes:
            outcome_id = str(outcome.outcome_id).strip()
            outcome_name = str(outcome.name).strip() or outcome_id
            if not outcome_id or outcome_id in seen_ids:
                continue
            seen_ids.add(outcome_id)
            options.append({"id": outcome_id, "name": outcome_name})
            if len(options) >= max(1, int(limit)):
                break
        return options

    async def _send_add_rule_outcome_card(self, chat_id: str, market_id: int, options: list[dict[str, str]]) -> None:
        title_map = await self._store.get_market_titles([market_id])
        title = title_map.get(market_id)
        market_label = f"{self._short_title(title, 64)} (#{market_id})" if title else f"Market #{market_id}"

        keyboard_rows: list[list[dict[str, str]]] = [
            [{"text": "🎯 Any outcome", "callback_data": "ar:oc:any"}],
        ]
        for idx, option in enumerate(options, start=1):
            label = option.get("name", "").strip() or option.get("id", "").strip() or f"Outcome {idx}"
            keyboard_rows.append([{"text": self._short_title(label, 56), "callback_data": f"ar:oc:{idx}"}])
        keyboard_rows.append([{"text": "✖️ Cancel", "callback_data": "ar:cancel:1"}])

        await self._send_text(
            chat_id,
            (
                "Step 2/7 · Outcome\n"
                f"Market: {market_label}\n"
                "Pick a specific outcome or track any outcome."
            ),
            reply_markup={"inline_keyboard": keyboard_rows},
        )

    async def _send_add_rule_market_card(self, chat_id: str) -> None:
        await self._send_text(
            chat_id,
            "Step 1/6 · Market scope\nChoose where to track price moves.",
            reply_markup={
                "inline_keyboard": [
                    [{"text": "🌐 All markets", "callback_data": "ar:market:all"}],
                    [{"text": "📚 Browse markets", "callback_data": "ar:market:browse"}],
                    [{"text": "🔎 Search in this chat", "switch_inline_query_current_chat": ""}],
                    [{"text": "✖️ Cancel", "callback_data": "ar:cancel:1"}],
                ]
            },
        )

    async def _send_add_rule_timeframe_card(
        self,
        chat_id: str,
        market_id: int | None = None,
        outcome_id: str | None = None,
    ) -> None:
        text = "Step 2/6 · Timeframe\nHow quickly should the move happen?"
        if market_id is not None:
            outcome_line = ""
            if outcome_id is not None:
                resolved = await self._store.get_market_outcome_name(market_id, outcome_id)
                if resolved and resolved != outcome_id:
                    outcome_line = f"Outcome: {resolved} ({outcome_id})\n"
                else:
                    outcome_line = f"Outcome: {outcome_id}\n"
            text = (
                "Step 2/6 · Timeframe\n"
                f"Market: #{market_id}\n"
                f"{outcome_line}"
                "How quickly should the move happen?"
            )
        await self._send_text(
            chat_id,
            text,
            reply_markup={
                "inline_keyboard": [
                    [
                        {"text": "⏱ 1m", "callback_data": "ar:tf:60"},
                        {"text": "⏱ 5m", "callback_data": "ar:tf:300"},
                        {"text": "⏱ 15m", "callback_data": "ar:tf:900"},
                    ],
                    [
                        {"text": "⏱ 60m", "callback_data": "ar:tf:3600"},
                        {"text": "⏱ 240m", "callback_data": "ar:tf:14400"},
                    ],
                    [{"text": "✖️ Cancel", "callback_data": "ar:cancel:1"}],
                ]
            },
        )

    async def _send_add_rule_threshold_card(self, chat_id: str) -> None:
        await self._send_text(
            chat_id,
            "Step 3/6 · Threshold\nSet required percentage move.",
            reply_markup={
                "inline_keyboard": [
                    [
                        {"text": "📊 1%", "callback_data": "ar:th:1"},
                        {"text": "📊 3%", "callback_data": "ar:th:3"},
                        {"text": "📊 5%", "callback_data": "ar:th:5"},
                    ],
                    [
                        {"text": "📊 10%", "callback_data": "ar:th:10"},
                        {"text": "📊 20%", "callback_data": "ar:th:20"},
                    ],
                    [{"text": "✖️ Cancel", "callback_data": "ar:cancel:1"}],
                ]
            },
        )

    async def _send_add_rule_direction_card(self, chat_id: str) -> None:
        await self._send_text(
            chat_id,
            "Step 4/6 · Direction\nSelect move direction.",
            reply_markup={
                "inline_keyboard": [
                    [
                        {"text": "📈 Up", "callback_data": "ar:dir:up"},
                        {"text": "📉 Down", "callback_data": "ar:dir:down"},
                        {"text": "↕️ Both", "callback_data": "ar:dir:both"},
                    ],
                    [{"text": "✖️ Cancel", "callback_data": "ar:cancel:1"}],
                ]
            },
        )

    async def _send_add_rule_cooldown_card(self, chat_id: str) -> None:
        await self._send_text(
            chat_id,
            "Step 5/6 · Cooldown\nHow long to wait before repeating alert?",
            reply_markup={
                "inline_keyboard": [
                    [
                        {"text": "🚀 0m", "callback_data": "ar:cd:0"},
                        {"text": "1m", "callback_data": "ar:cd:60"},
                        {"text": "5m", "callback_data": "ar:cd:300"},
                    ],
                    [
                        {"text": "15m", "callback_data": "ar:cd:900"},
                        {"text": "30m", "callback_data": "ar:cd:1800"},
                        {"text": "60m", "callback_data": "ar:cd:3600"},
                    ],
                    [{"text": "✖️ Cancel", "callback_data": "ar:cancel:1"}],
                ]
            },
        )

    async def _send_add_rule_name_card(self, chat_id: str) -> None:
        await self._send_text(
            chat_id,
            (
                "Step 6/6 · Rule name (optional)\n"
                "Send rule name as text, or skip this step."
            ),
            reply_markup={
                "inline_keyboard": [
                    [{"text": "⏭ Skip name", "callback_data": "ar:name:skip"}],
                    [{"text": "✖️ Cancel", "callback_data": "ar:cancel:1"}],
                ]
            },
        )

    async def _send_rules_card(self, chat_id: str, rules: list[Any]) -> None:
        max_rules = 20
        truncated = rules[:max_rules]
        lines = [f"Your rules ({len(rules)} total):"]
        keyboard_rows: list[list[dict[str, str]]] = []
        market_ids = [rule.market_id for rule in truncated if rule.market_id is not None]
        market_titles = await self._store.get_market_titles(market_ids)
        outcome_pairs = [
            (rule.market_id, rule.outcome_id)
            for rule in truncated
            if rule.market_id is not None and rule.outcome_id is not None
        ]
        outcome_names = await self._store.get_market_outcome_names(
            [(market_id, outcome_id) for market_id, outcome_id in outcome_pairs if market_id is not None and outcome_id is not None]
        )
        for display_number, rule in enumerate(truncated, start=1):
            status = "🟢 ON" if rule.is_active else "⚪ OFF"
            rule_name = self._rule_name_label(display_number, rule.name)
            if rule.market_id is None:
                market_label = "All markets"
            else:
                title = market_titles.get(rule.market_id)
                if title:
                    market_label = f"{self._short_title(title, 48)} (#{rule.market_id})"
                else:
                    market_label = f"Market #{rule.market_id}"
            outcome_label = ""
            if rule.market_id is not None and rule.outcome_id is not None:
                resolved = outcome_names.get((rule.market_id, rule.outcome_id))
                if resolved and resolved != rule.outcome_id:
                    outcome_label = f" | outcome {resolved} ({rule.outcome_id})"
                else:
                    outcome_label = f" | outcome {rule.outcome_id}"
            lines.append(
                (
                    f"{rule_name} [{status}] {market_label}{outcome_label} | "
                    f"{rule.threshold_pct:g}% in {self._format_timeframe(rule.timeframe_sec)} | "
                    f"{self._direction_label(rule.direction)} | cd {self._format_timeframe(rule.cooldown_sec)}"
                )
            )
            keyboard_rows.append(
                [
                    {
                        "text": "🟢 ON" if rule.is_active else "⚪ OFF",
                        "callback_data": f"rr:toggle:{rule.rule_id}",
                    },
                    {
                        "text": "✏️ Edit",
                        "callback_data": f"rr:edit:{rule.rule_id}",
                    },
                    {
                        "text": "🏷 Name",
                        "callback_data": f"rr:name:{rule.rule_id}",
                    },
                    {
                        "text": "🗑 Delete",
                        "callback_data": f"rr:del:{rule.rule_id}",
                    },
                ]
            )
        if len(rules) > max_rules:
            lines.append(f"... and {len(rules) - max_rules} more rules")

        await self._send_text(
            chat_id,
            "\n".join(lines),
            reply_markup={"inline_keyboard": keyboard_rows},
        )

    async def _send_edit_rule_card(self, chat_id: str, payload: dict[str, Any]) -> None:
        parsed = self._parse_edit_payload(payload)
        if parsed is None:
            await self._send_text(chat_id, "Edit session invalid. Open /rules and press Edit")
            return
        rule_id, market_id, outcome_id, timeframe_sec, threshold_pct, direction, cooldown_sec, is_active = parsed
        current_rule = await self._store.get_rule_for_user(chat_id, rule_id)
        index_map = await self._get_user_rule_index_map(chat_id)
        display_number = index_map.get(rule_id, rule_id)
        rule_name = self._rule_name_label(display_number, current_rule.name if current_rule is not None else None)
        if market_id is None:
            market_label = "All markets"
        else:
            title_map = await self._store.get_market_titles([market_id])
            title = title_map.get(market_id)
            market_label = f"{self._short_title(title, 64)} (#{market_id})" if title else f"Market #{market_id}"
        outcome_label = "Any outcome"
        if market_id is not None and outcome_id is not None:
            resolved = await self._store.get_market_outcome_name(market_id, outcome_id)
            if resolved and resolved != outcome_id:
                outcome_label = f"{resolved} ({outcome_id})"
            else:
                outcome_label = outcome_id
        text = (
            f"Editing {rule_name}\n"
            f"• Market: {market_label}\n"
            f"• Outcome: {outcome_label}\n"
            f"• Timeframe: {self._format_timeframe(timeframe_sec)}\n"
            f"• Threshold: {threshold_pct:g}%\n"
            f"• Direction: {self._direction_label(direction)}\n"
            f"• Cooldown: {self._format_timeframe(cooldown_sec)}\n"
            f"• Active: {'ON' if is_active else 'OFF'}"
        )
        keyboard = {
            "inline_keyboard": [
                [
                    {
                        "text": self._choice_label("🌐 All markets", market_id is None),
                        "callback_data": "er:market:all",
                    },
                    {"text": "📚 Browse", "callback_data": "er:market:browse"},
                ],
                [
                    {"text": "🔎 Search in this chat", "switch_inline_query_current_chat": ""},
                ],
                [
                    {
                        "text": self._choice_label("⏱ 1m", timeframe_sec == 60),
                        "callback_data": "er:tf:60",
                    },
                    {
                        "text": self._choice_label("⏱ 5m", timeframe_sec == 300),
                        "callback_data": "er:tf:300",
                    },
                    {
                        "text": self._choice_label("⏱ 15m", timeframe_sec == 900),
                        "callback_data": "er:tf:900",
                    },
                ],
                [
                    {
                        "text": self._choice_label("⏱ 60m", timeframe_sec == 3600),
                        "callback_data": "er:tf:3600",
                    },
                    {
                        "text": self._choice_label("⏱ 240m", timeframe_sec == 14400),
                        "callback_data": "er:tf:14400",
                    },
                ],
                [
                    {
                        "text": self._choice_label("📊 1%", self._float_equals(threshold_pct, 1.0)),
                        "callback_data": "er:th:1",
                    },
                    {
                        "text": self._choice_label("📊 3%", self._float_equals(threshold_pct, 3.0)),
                        "callback_data": "er:th:3",
                    },
                    {
                        "text": self._choice_label("📊 5%", self._float_equals(threshold_pct, 5.0)),
                        "callback_data": "er:th:5",
                    },
                ],
                [
                    {
                        "text": self._choice_label("📊 10%", self._float_equals(threshold_pct, 10.0)),
                        "callback_data": "er:th:10",
                    },
                    {
                        "text": self._choice_label("📊 20%", self._float_equals(threshold_pct, 20.0)),
                        "callback_data": "er:th:20",
                    },
                ],
                [
                    {
                        "text": self._choice_label("📈 Up", direction == "up"),
                        "callback_data": "er:dir:up",
                    },
                    {
                        "text": self._choice_label("📉 Down", direction == "down"),
                        "callback_data": "er:dir:down",
                    },
                    {
                        "text": self._choice_label("↕️ Both", direction == "both"),
                        "callback_data": "er:dir:both",
                    },
                ],
                [
                    {
                        "text": self._choice_label("🚀 CD 0m", cooldown_sec == 0),
                        "callback_data": "er:cd:0",
                    },
                    {
                        "text": self._choice_label("CD 5m", cooldown_sec == 300),
                        "callback_data": "er:cd:300",
                    },
                    {
                        "text": self._choice_label("CD 15m", cooldown_sec == 900),
                        "callback_data": "er:cd:900",
                    },
                ],
                [
                    {
                        "text": self._choice_label("CD 30m", cooldown_sec == 1800),
                        "callback_data": "er:cd:1800",
                    },
                    {
                        "text": self._choice_label("CD 60m", cooldown_sec == 3600),
                        "callback_data": "er:cd:3600",
                    },
                ],
                [
                    {"text": "⌨️ Custom TF", "callback_data": "er:custom:tf"},
                    {"text": "⌨️ Custom %", "callback_data": "er:custom:th"},
                    {"text": "⌨️ Custom CD", "callback_data": "er:custom:cd"},
                ],
                [
                    {"text": "✅ Done", "callback_data": "er:done:1"},
                    {"text": "✖️ Cancel", "callback_data": "er:cancel:1"},
                ],
            ]
        }
        await self._send_text(chat_id, text, reply_markup=keyboard)

    async def _send_find_market_results_card(
        self,
        chat_id: str,
        query: str,
        offset: int,
        page_size: int = 8,
    ) -> None:
        safe_offset = max(0, int(offset))
        if query == "*":
            matches = await self._store.list_market_index(limit=page_size + 1, offset=safe_offset)
            mode_title = "Markets catalog"
        else:
            matches = await self._search_markets(query=query, limit=page_size + 1, offset=safe_offset)
            mode_title = f"Markets for '{query}'"
        has_next = len(matches) > page_size
        items = matches[:page_size]

        if not items:
            if query == "*":
                text = "No markets in local index yet."
            else:
                text = f"No markets found for '{query}'." if safe_offset == 0 else "No more results on this page."
            keyboard_rows: list[list[dict[str, str]]] = []
            if safe_offset > 0:
                prev_offset = max(0, safe_offset - page_size)
                keyboard_rows.append([{"text": "◀️ Prev", "callback_data": f"fm:pg:{prev_offset}"}])
            keyboard_rows.append([{"text": "🔎 Search in this chat", "switch_inline_query_current_chat": ""}])
            keyboard_rows.append([{"text": "📚 Browse markets", "callback_data": "fm:browse:0"}])
            keyboard_rows.append([{"text": "✖️ Close", "callback_data": "fm:close:1"}])
            await self._send_text(chat_id, text, reply_markup={"inline_keyboard": keyboard_rows})
            return

        lines = [f"{mode_title} · page {safe_offset // page_size + 1}:"]
        keyboard_rows = []
        for item in items:
            lines.append(f"{item.market_id}: {self._short_title(item.title, 64)}")
            keyboard_rows.append(
                [
                    {
                        "text": f"#{item.market_id} · {self._short_title(item.title, 30)}",
                        "callback_data": f"fm:mk:{item.market_id}",
                    }
                ]
            )

        nav_row: list[dict[str, str]] = []
        if safe_offset > 0:
            prev_offset = max(0, safe_offset - page_size)
            nav_row.append({"text": "◀️ Prev", "callback_data": f"fm:pg:{prev_offset}"})
        if has_next:
            next_offset = safe_offset + page_size
            nav_row.append({"text": "Next ▶️", "callback_data": f"fm:pg:{next_offset}"})
        if nav_row:
            keyboard_rows.append(nav_row)
        keyboard_rows.append([{"text": "🔎 Search in this chat", "switch_inline_query_current_chat": ""}])
        if query != "*":
            keyboard_rows.append([{"text": "📚 Browse markets", "callback_data": "fm:browse:0"}])
        else:
            keyboard_rows.append([{"text": "🧭 Find menu", "callback_data": "fm:new:1"}])
        keyboard_rows.append([{"text": "✖️ Close", "callback_data": "fm:close:1"}])

        await self._send_text(chat_id, "\n".join(lines), reply_markup={"inline_keyboard": keyboard_rows})

    async def _send_market_browse_card(self, chat_id: str, prefix: str, offset: int, page_size: int = 8) -> None:
        safe_offset = max(0, int(offset))
        page = await self._store.list_market_index(limit=page_size + 1, offset=safe_offset)
        has_next = len(page) > page_size
        items = page[:page_size]
        if not items:
            await self._send_text(chat_id, "No markets in local index yet")
            return

        lines = [f"Markets · page {safe_offset // page_size + 1}:"]
        keyboard_rows: list[list[dict[str, str]]] = []
        for item in items:
            lines.append(f"{item.market_id}: {self._short_title(item.title, 64)}")
            keyboard_rows.append(
                [
                    {
                        "text": f"✅ #{item.market_id} · {self._short_title(item.title, 26)}",
                        "callback_data": f"{prefix}:mk:{item.market_id}",
                    }
                ]
            )

        nav_row: list[dict[str, str]] = []
        if safe_offset > 0:
            prev_offset = max(0, safe_offset - page_size)
            nav_row.append({"text": "◀️ Prev", "callback_data": f"{prefix}:mb:{prev_offset}"})
        if has_next:
            next_offset = safe_offset + page_size
            nav_row.append({"text": "Next ▶️", "callback_data": f"{prefix}:mb:{next_offset}"})
        if nav_row:
            keyboard_rows.append(nav_row)

        if prefix == "ar":
            keyboard_rows.append([{"text": "🌐 All markets", "callback_data": "ar:market:all"}])
            keyboard_rows.append([{"text": "🔎 Search in this chat", "switch_inline_query_current_chat": ""}])
            keyboard_rows.append([{"text": "✖️ Cancel", "callback_data": "ar:cancel:1"}])
        elif prefix == "er":
            keyboard_rows.append([{"text": "🌐 All markets", "callback_data": "er:market:all"}])
            keyboard_rows.append([{"text": "🔎 Search in this chat", "switch_inline_query_current_chat": ""}])
            keyboard_rows.append([{"text": "✖️ Cancel", "callback_data": "er:cancel:1"}])

        await self._send_text(chat_id, "\n".join(lines), reply_markup={"inline_keyboard": keyboard_rows})

    async def _search_markets(self, query: str, limit: int = 8, offset: int = 0) -> list[MarketSummary]:
        try:
            return await self._store.search_market_index(query=query, limit=limit, offset=offset)
        except Exception:
            logger.exception("Local market search failed")
            return []

    def _build_inline_market_result(
        self,
        item: MarketSummary,
        bot_username: str | None = None,
    ) -> dict[str, Any]:
        market_url = self._build_market_url(item.market_id, item.slug)
        message_text = (
            f"Market: {item.title}\n"
            f"Link: {market_url}"
        )
        keyboard_rows: list[list[dict[str, str]]] = [
            [{"text": "Open market", "url": market_url}],
        ]
        if bot_username:
            deep_link = f"https://t.me/{bot_username}?start=addm_{item.market_id}"
            keyboard_rows.append([{"text": "➕ Add alert in DM", "url": deep_link}])

        title = f"#{item.market_id} {self._short_title(item.title, 56)}"
        description = self._short_title(item.title, 96)
        result: dict[str, Any] = {
            "type": "article",
            "id": f"market-{item.market_id}",
            "title": title,
            "description": description,
            "input_message_content": {
                "message_text": message_text,
                "disable_web_page_preview": True,
            },
            "reply_markup": {
                "inline_keyboard": keyboard_rows
            },
        }
        if item.thumbnail_url:
            result["thumbnail_url"] = item.thumbnail_url
        return result

    @staticmethod
    def _parse_start_market_payload(raw: str) -> int | None:
        token = raw.strip().lower()
        prefix = "addm_"
        if not token.startswith(prefix):
            return None
        market_raw = token[len(prefix) :]
        if not market_raw.isdigit():
            return None
        market_id = int(market_raw)
        return market_id if market_id > 0 else None

    def _build_market_url(self, market_id: int, slug: str | None = None) -> str:
        base = self._settings.market_web_base_url.rstrip("/")
        if slug:
            normalized = slug.strip()
            if normalized.startswith("http://") or normalized.startswith("https://"):
                return normalized
            normalized = normalized.lstrip("/")
            if normalized.startswith("market/"):
                normalized = normalized[len("market/") :]
            normalized = normalized.strip("/")
            if normalized:
                return f"{base}/{normalized}"
        return f"{base}/{market_id}"

    @staticmethod
    def _short_title(title: str, max_len: int) -> str:
        if len(title) <= max_len:
            return title
        return title[: max_len - 1].rstrip() + "…"

    @staticmethod
    def _choice_label(label: str, selected: bool) -> str:
        return f"✅ {label}" if selected else label

    @staticmethod
    def _float_equals(value: float, expected: float) -> bool:
        return abs(value - expected) < 1e-9

    @staticmethod
    def _normalize_rule_name(raw: str) -> str | None:
        trimmed = raw.strip()
        if not trimmed:
            return None
        if len(trimmed) > 80:
            return None
        return trimmed

    @staticmethod
    def _rule_name_label(rule_id: int, name: str | None) -> str:
        cleaned = (name or "").strip()
        return f"#{rule_id} {cleaned}" if cleaned else f"#{rule_id}"

    @staticmethod
    def _direction_label(direction: str) -> str:
        mapping = {
            "up": "Up",
            "down": "Down",
            "both": "Both",
        }
        return mapping.get(direction, direction)

    def _custom_edit_prompt(self, field: str) -> str:
        if field == "tf":
            return f"Send custom timeframe in minutes (1..{self._settings.max_rule_timeframe_sec // 60})."
        if field == "th":
            return "Send custom threshold in percent, for example: 2.5"
        if field == "cd":
            return "Send custom cooldown in minutes (>= 0, where 0 disables cooldown)."
        return "Send value"

    @staticmethod
    def _format_timeframe(seconds: int) -> str:
        minutes = seconds / 60
        if seconds % 60 == 0:
            return f"{int(minutes)}m"
        return f"{minutes:.1f}m"

    @staticmethod
    def _parse_market_scope_token(raw: str) -> tuple[int | None, str | None, str | None]:
        token = raw.strip()
        if not token:
            return None, None, "market_id is required"
        if token.lower() == "all":
            return None, None, None
        if ":" in token:
            market_part, outcome_part = token.split(":", 1)
            try:
                market_id = int(market_part.strip())
            except ValueError:
                return None, None, "market_id must be an integer or 'all'"
            if market_id <= 0:
                return None, None, "market_id must be positive"
            outcome_id = outcome_part.strip()
            if not outcome_id:
                return None, None, "outcome_id cannot be empty after ':'"
            if len(outcome_id) > 128:
                return None, None, "outcome_id is too long (max 128)"
            return market_id, outcome_id, None
        try:
            market_id = int(token)
        except ValueError:
            return None, None, "market_id must be an integer or 'all'"
        if market_id <= 0:
            return None, None, "market_id must be positive"
        return market_id, None, None

    def _validate_rule_input(
        self,
        market_id: int | None,
        outcome_id: str | None,
        timeframe_sec: int,
        threshold_pct: float,
        direction: str,
        cooldown_sec: int,
    ) -> str | None:
        if market_id is not None and market_id <= 0:
            return "market_id must be positive or 'all'"
        if outcome_id is not None and market_id is None:
            return "outcome_id requires a concrete market_id"
        if outcome_id is not None and len(outcome_id) > 128:
            return "outcome_id is too long (max 128)"
        if timeframe_sec < 60 or timeframe_sec > self._settings.max_rule_timeframe_sec:
            return f"timeframe_min must be in range 1..{self._settings.max_rule_timeframe_sec // 60}"
        if threshold_pct <= 0 or threshold_pct > 100:
            return "threshold_pct must be in range (0, 100]"
        if direction not in {"up", "down", "both"}:
            return "direction must be one of: up, down, both"
        if cooldown_sec < 0:
            return "cooldown_min must be >= 0 (0 disables cooldown)"
        return None

    @staticmethod
    def _parse_rule_payload(payload: dict[str, Any]) -> tuple[int | None, str | None, int, float, str] | None:
        if "market_id" not in payload or "timeframe_sec" not in payload or "threshold_pct" not in payload or "direction" not in payload:
            return None
        try:
            market_id_raw = payload["market_id"]
            market_id = None if market_id_raw is None else int(market_id_raw)
            outcome_id_raw = payload.get("outcome_id")
            outcome_id = str(outcome_id_raw).strip() if outcome_id_raw is not None else None
            if outcome_id == "":
                outcome_id = None
            timeframe_sec = int(payload["timeframe_sec"])
            threshold_pct = float(payload["threshold_pct"])
            direction = str(payload["direction"]).lower()
        except (TypeError, ValueError):
            return None
        if direction not in {"up", "down", "both"}:
            return None
        return market_id, outcome_id, timeframe_sec, threshold_pct, direction

    @staticmethod
    def _is_add_rule_payload_valid_for_state(state: str, payload: dict[str, Any]) -> bool:
        if state == SESSION_ADD_RULE_MARKET:
            return True
        if "market_id" not in payload:
            return False
        if state == SESSION_ADD_RULE_OUTCOME:
            market_id_raw = payload.get("market_id")
            try:
                market_id = int(market_id_raw) if market_id_raw is not None else None
            except (TypeError, ValueError):
                return False
            return market_id is not None and market_id > 0
        if state == SESSION_ADD_RULE_TIMEFRAME:
            return True
        if "timeframe_sec" not in payload:
            return False
        if state == SESSION_ADD_RULE_THRESHOLD:
            return True
        if "threshold_pct" not in payload:
            return False
        if state == SESSION_ADD_RULE_DIRECTION:
            return True
        if "direction" not in payload:
            return False
        if state == SESSION_ADD_RULE_COOLDOWN:
            return True
        if state == SESSION_ADD_RULE_NAME_INPUT:
            return "cooldown_sec" in payload
        return False

    @staticmethod
    def _parse_rule_payload_with_cooldown(payload: dict[str, Any]) -> tuple[int | None, str | None, int, float, str, int] | None:
        parsed = TelegramBotService._parse_rule_payload(payload)
        if parsed is None:
            return None
        market_id, outcome_id, timeframe_sec, threshold_pct, direction = parsed
        try:
            cooldown_sec = int(payload["cooldown_sec"])
        except (KeyError, TypeError, ValueError):
            return None
        if cooldown_sec < 0:
            return None
        return market_id, outcome_id, timeframe_sec, threshold_pct, direction, cooldown_sec

    @staticmethod
    def _parse_edit_payload(payload: dict[str, Any]) -> tuple[int, int | None, str | None, int, float, str, int, bool] | None:
        if (
            "rule_id" not in payload
            or "timeframe_sec" not in payload
            or "threshold_pct" not in payload
            or "direction" not in payload
            or "cooldown_sec" not in payload
            or "is_active" not in payload
        ):
            return None
        try:
            rule_id = int(payload["rule_id"])
            market_id_raw = payload.get("market_id")
            market_id = None if market_id_raw is None else int(market_id_raw)
            outcome_id_raw = payload.get("outcome_id")
            outcome_id = str(outcome_id_raw).strip() if outcome_id_raw is not None else None
            if outcome_id == "":
                outcome_id = None
            timeframe_sec = int(payload["timeframe_sec"])
            threshold_pct = float(payload["threshold_pct"])
            direction = str(payload["direction"]).lower()
            cooldown_sec = int(payload["cooldown_sec"])
            is_active = bool(payload["is_active"])
        except (TypeError, ValueError):
            return None
        if direction not in {"up", "down", "both"}:
            return None
        return rule_id, market_id, outcome_id, timeframe_sec, threshold_pct, direction, cooldown_sec, is_active

    async def _create_rule(
        self,
        chat_id: str,
        market_id: int | None,
        outcome_id: str | None,
        timeframe_sec: int,
        threshold_pct: float,
        direction: str,
        cooldown_sec: int,
        name: str | None = None,
    ) -> None:
        rule_id = await self._store.add_rule(
            user_id=chat_id,
            market_id=market_id,
            outcome_id=outcome_id,
            timeframe_sec=timeframe_sec,
            threshold_pct=threshold_pct,
            direction=direction,
            cooldown_sec=cooldown_sec,
            name=name,
            is_active=True,
        )
        await self._notify_rules_changed()
        index_map = await self._get_user_rule_index_map(chat_id)
        display_number = index_map.get(rule_id, rule_id)
        created_label = self._rule_name_label(display_number, name)
        outcome_suffix = f" (outcome {outcome_id})" if outcome_id is not None else ""
        await self._send_text(chat_id, f"Rule created: {created_label}{outcome_suffix}")

    async def _save_edited_rule(self, payload: dict[str, Any]) -> None:
        parsed = self._parse_edit_payload(payload)
        if parsed is None:
            raise ValueError("invalid edit payload")
        rule_id, market_id, outcome_id, timeframe_sec, threshold_pct, direction, cooldown_sec, is_active = parsed
        await self._store.update_rule(
            rule_id=rule_id,
            market_id=market_id,
            outcome_id=outcome_id,
            timeframe_sec=timeframe_sec,
            threshold_pct=threshold_pct,
            direction=direction,
            cooldown_sec=cooldown_sec,
            is_active=is_active,
        )
        await self._notify_rules_changed()

    async def _cmd_delete_rule(self, chat_id: str, args: list[str]) -> None:
        if len(args) != 1:
            await self._send_text(chat_id, "Usage: /delete_rule <number|id:<rule_id>>")
            return

        rule_id = await self._resolve_user_rule_id(chat_id, args[0])
        if rule_id is None:
            await self._send_text(chat_id, f"Rule '{args[0]}' not found")
            return

        await self._store.delete_rule(rule_id)
        await self._notify_rules_changed()
        await self._send_text(chat_id, "Rule deleted")

    async def _cmd_name_rule(self, chat_id: str, args: list[str]) -> None:
        if len(args) < 2:
            await self._send_text(chat_id, "Usage: /name_rule <number|id:<rule_id>> <name>")
            return
        rule_id = await self._resolve_user_rule_id(chat_id, args[0])
        if rule_id is None:
            await self._send_text(chat_id, f"Rule '{args[0]}' not found")
            return

        raw_name = " ".join(args[1:]).strip()
        if raw_name.lower() in {"-", "clear", "none"}:
            name = None
        else:
            name = self._normalize_rule_name(raw_name)
            if name is None:
                await self._send_text(chat_id, "name must be 1..80 characters")
                return

        await self._store.set_rule_name(rule_id, name)
        index_map = await self._get_user_rule_index_map(chat_id)
        display_number = index_map.get(rule_id, rule_id)
        await self._send_text(chat_id, f"Rule #{display_number} name updated")

    async def _cmd_set_rule_active(self, chat_id: str, args: list[str], active: bool) -> None:
        if len(args) != 1:
            cmd = "/activate_rule" if active else "/deactivate_rule"
            await self._send_text(chat_id, f"Usage: {cmd} <number|id:<rule_id>>")
            return

        rule_id = await self._resolve_user_rule_id(chat_id, args[0])
        if rule_id is None:
            await self._send_text(chat_id, f"Rule '{args[0]}' not found")
            return

        await self._store.set_rule_active(rule_id, active)
        await self._notify_rules_changed()
        index_map = await self._get_user_rule_index_map(chat_id)
        display_number = index_map.get(rule_id, rule_id)
        await self._send_text(chat_id, f"Rule #{display_number} active={int(active)}")

    async def _cmd_status(self, chat_id: str) -> None:
        rules = await self._store.list_rules_for_user(chat_id)
        active_rules = sum(1 for rule in rules if rule.is_active)

        await self._send_text(
            chat_id,
            (
                f"Status:\n"
                f"Rules total: {len(rules)}\n"
                f"Rules active: {active_rules}"
            ),
        )

    async def _get_user_rule_index_map(self, chat_id: str) -> dict[int, int]:
        rules = await self._store.list_rules_for_user(chat_id)
        return {rule.rule_id: index for index, rule in enumerate(rules, start=1)}

    async def _resolve_user_rule_id(self, chat_id: str, raw_rule_ref: str) -> int | None:
        token = raw_rule_ref.strip().lower()
        if not token:
            return None

        mode = "number"
        if token.startswith("id:"):
            mode = "id"
            token = token[len("id:") :].strip()
        elif token.startswith("n:"):
            token = token[len("n:") :].strip()
        elif token.startswith("num:"):
            token = token[len("num:") :].strip()
        elif token.startswith("#"):
            token = token[1:].strip()

        if not token.isdigit():
            return None
        candidate = int(token)
        if candidate <= 0:
            return None

        rules = await self._store.list_rules_for_user(chat_id)
        if mode == "number":
            if candidate <= len(rules):
                return rules[candidate - 1].rule_id
            return None

        for rule in rules:
            if rule.rule_id == candidate:
                return rule.rule_id
        return None

    async def _is_user_rule(self, chat_id: str, rule_id: int) -> bool:
        return (await self._store.get_rule_for_user(chat_id, rule_id)) is not None

    async def _notify_rules_changed(self) -> None:
        if self._on_rules_changed is None:
            return
        try:
            await self._on_rules_changed()
        except Exception:
            logger.exception("Failed to refresh rules after bot update")
