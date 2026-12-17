"""LangChain and GroqCloud concierge agent setup with HITL guardrails and tool logging."""

from contextlib import closing
from contextvars import ContextVar
import json
import os
import re
import sqlite3
import time
from typing import Any

from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain.agents.middleware import wrap_tool_call
from langchain_core.messages import ToolMessage
from langchain_groq import ChatGroq

from src.comparison import (
    build_product_comparison,
    extract_product_id_for_comparison,
    format_comparison_markdown,
)
from src.setup_db import DB_PATH, create_database
from src.tool_logging import log_tool_execution
from src.tools import TOOLS

load_dotenv()

MODEL_NAME = "openai/gpt-oss-120b"
MAX_HISTORY_MESSAGES = 8
RATE_LIMIT_USER_MESSAGE = (
    "Your AI shopping assistant is temporarily unavailable due to usage limits. "
    "You can still browse products, view product details and manage your cart."
)


class GroqRateLimitError(RuntimeError):
    """Sanitized rate-limit error raised when Groq usage limits are reached."""

    def __init__(
        self,
        message: str = RATE_LIMIT_USER_MESSAGE,
        *,
        retry_after_seconds: float | None = None,
        is_daily_limit: bool = False,
    ) -> None:
        super().__init__(message)
        self.retry_after_seconds = retry_after_seconds
        self.is_daily_limit = is_daily_limit

_active_session_id: ContextVar[str] = ContextVar("verdant_session_id", default="default-session")
_SESSION_SCOPED_TOOLS = {"add_to_cart", "view_cart", "update_cart_item", "preview_order"}

SYSTEM_PROMPT = """You are Verdant, the AI grocery shopping assistant for Verdant Pantry (India, prices strictly in INR ₹).

Rules:
1. Search & Discovery:
   - Use `search_products` for discovery; never fabricate IDs, prices, ratings, or stock.
   - When searching by product name, omit `category` unless the user named an aisle (e.g., chili oil is in `condiments`, not `oil`).
   - Show results in a concise Markdown table: ID, Name, Price (₹), Stock, Rating, Organic.
2. Cart & HITL Checkout:
   - For buy/order/add requests, call `add_to_cart(product_id or product_name, quantity)`.
   - If `ambiguous=True`, list candidates with IDs and ₹ prices and ask the user to choose.
   - For checkout/order requests ("order it", "buy", "preview order"), also call `preview_order` and tell the user to click **Confirm Purchase**—never claim an order is already placed.
   - Never pass prices or discounts; SQLite owns all totals.
3. Currency: Always use ₹ (INR), never $ or USD."""


def _normalize_tool_content(content: Any) -> str:
    """Guarantee non-empty string content for Groq `role: tool` messages."""
    if isinstance(content, str):
        return content if content.strip() else json.dumps({"message": "No results returned."})
    if content is None:
        return json.dumps({"message": "No results returned."})
    if isinstance(content, (list, dict)) and not content:
        return json.dumps({"count": 0, "results": [], "message": "No results returned."})
    try:
        serialized = json.dumps(content, ensure_ascii=False)
        return serialized if serialized.strip() else json.dumps({"message": "No results returned."})
    except TypeError:
        text = str(content).strip()
        return text or json.dumps({"message": "No results returned."})


def _infer_tool_status(content_str: str) -> str:
    try:
        parsed = json.loads(content_str)
        if isinstance(parsed, dict) and (parsed.get("error") or parsed.get("success") is False):
            return "error"
    except (ValueError, TypeError):
        pass
    return "success"


@wrap_tool_call
def ensure_valid_tool_message(request: Any, handler: Any) -> Any:
    """Enforce session isolation, normalize ToolMessages, and log tool execution timing."""
    tool_call = dict(getattr(request, "tool_call", {}) or {})
    call_id = tool_call.get("id", "")
    tool_name = str(tool_call.get("name") or "unknown_tool")
    session_id = _active_session_id.get()

    # Enforce active session_id on session-scoped tools so the LLM cannot spoof another session.
    if tool_name in _SESSION_SCOPED_TOOLS and hasattr(request, "override"):
        args = dict(tool_call.get("args") or {})
        args["session_id"] = session_id
        request = request.override(tool_call={**tool_call, "args": args})

    started = time.perf_counter()
    try:
        result = handler(request)
    except Exception as exc:
        elapsed_ms = (time.perf_counter() - started) * 1000.0
        log_tool_execution(session_id, tool_name, elapsed_ms, "error")
        return ToolMessage(
            content=json.dumps({"error": f"Tool execution failed: {exc}"}, ensure_ascii=False),
            tool_call_id=call_id,
            name=tool_name,
        )

    elapsed_ms = (time.perf_counter() - started) * 1000.0
    if isinstance(result, ToolMessage):
        normalized = _normalize_tool_content(result.content)
        target_call_id = result.tool_call_id or call_id
        status = _infer_tool_status(normalized)
        log_tool_execution(session_id, tool_name, elapsed_ms, status)
        if normalized != result.content or target_call_id != result.tool_call_id:
            return result.model_copy(
                update={"content": normalized, "tool_call_id": target_call_id}
            )
        return result

    status = _infer_tool_status(_normalize_tool_content(result))
    log_tool_execution(session_id, tool_name, elapsed_ms, status)
    return result


def ensure_database() -> None:
    """Initialize or safely migrate the SQLite database if needed."""
    if not os.path.exists(DB_PATH):
        create_database()
        return

    with closing(sqlite3.connect(DB_PATH)) as conn:
        tables = {
            row[0]
            for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ).fetchall()
        }
        required = {"products", "reviews", "sessions", "cart_items", "order_previews", "orders", "order_items", "tool_logs"}
        if not required.issubset(tables):
            create_database()
            return
        prod_cols = {row[1] for row in conn.execute("PRAGMA table_info(products)").fetchall()}
        ord_cols = {row[1] for row in conn.execute("PRAGMA table_info(orders)").fetchall()}
        rev_cols = {row[1] for row in conn.execute("PRAGMA table_info(reviews)").fetchall()}
        if (
            "stock_quantity" not in prod_cols
            or "product_id" in ord_cols
            or "is_sample" not in rev_cols
        ):
            create_database()


def build_agent() -> Any:
    """Construct the LangChain tool-calling agent backed by GroqCloud."""
    ensure_database()
    llm = ChatGroq(model=MODEL_NAME, temperature=0, max_retries=0)
    return create_agent(
        llm,
        tools=TOOLS,
        system_prompt=SYSTEM_PROMPT,
        middleware=[ensure_valid_tool_message],
    )


def _extract_text(content: Any) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts: list[str] = []
        for block in content:
            if isinstance(block, dict):
                parts.append(str(block.get("text", "")))
            else:
                parts.append(str(block))
        return "".join(parts)
    return str(content)


def _inspect_rate_limit(exc: BaseException) -> tuple[bool, float | None, bool]:
    """Detect Groq 429/rate-limit errors across exception chains without leaking raw payloads."""
    seen: set[int] = set()
    cur: BaseException | None = exc
    while cur is not None and id(cur) not in seen:
        seen.add(id(cur))
        cls_name = type(cur).__name__.lower()
        status_code = getattr(cur, "status_code", None)
        msg = str(cur)
        lower = msg.lower()
        is_rl = (
            "ratelimit" in cls_name
            or status_code == 429
            or "rate_limit_exceeded" in lower
            or "rate limit" in lower
            or "too many requests" in lower
            or bool(re.search(r"(?:error\s*code|status(?:\s*code)?|http)[:\s]+429\b", lower))
        )
        if is_rl:
            is_daily = any(
                marker in lower for marker in ("tokens per day", "tpd", "tokens_per_day")
            )
            retry_after: float | None = None
            resp = getattr(cur, "response", None)
            headers = getattr(resp, "headers", None) if resp is not None else None
            if headers and hasattr(headers, "get"):
                raw_ra = headers.get("retry-after") or headers.get("Retry-After")
                if raw_ra is not None:
                    try:
                        retry_after = float(raw_ra)
                    except (TypeError, ValueError):
                        retry_after = None
            if retry_after is None:
                m = re.search(r"try again in\s+(\d+(?:\.\d+)?)s", lower)
                if m:
                    retry_after = float(m.group(1))
            return True, retry_after, is_daily
        cur = cur.__cause__ or cur.__context__
    return False, None, False


def _trim_history(messages: list[dict[str, str]]) -> list[dict[str, str]]:
    """Keep only the most recent conversation turns to reduce token consumption."""
    if len(messages) <= MAX_HISTORY_MESSAGES:
        return list(messages)
    return list(messages[-MAX_HISTORY_MESSAGES:])


def _invoke_with_rate_limit_guard(
    agent: Any,
    trimmed: list[dict[str, str]],
    comparison_pid: int | None,
) -> dict[str, Any] | str:
    """Invoke `agent` with bounded temporary-429 retry and deterministic comparison fallback."""
    try:
        return agent.invoke({"messages": trimmed})
    except Exception as exc:
        is_rl, retry_after, is_daily = _inspect_rate_limit(exc)
        if not is_rl:
            raise

        if comparison_pid is not None:
            comp = build_product_comparison(comparison_pid)
            if comp is not None:
                return format_comparison_markdown(
                    comp,
                    note="Live AI commentary is temporarily unavailable due to usage limits; showing live catalog data.",
                )

        if not is_daily and retry_after is not None and 0.0 < retry_after <= 5.0:
            time.sleep(retry_after)
            try:
                return agent.invoke({"messages": trimmed})
            except Exception as retry_exc:
                r_rl, r_ra, r_daily = _inspect_rate_limit(retry_exc)
                if r_rl:
                    raise GroqRateLimitError(
                        RATE_LIMIT_USER_MESSAGE,
                        retry_after_seconds=r_ra,
                        is_daily_limit=r_daily,
                    ) from None
                raise

        raise GroqRateLimitError(
            RATE_LIMIT_USER_MESSAGE,
            retry_after_seconds=retry_after,
            is_daily_limit=is_daily,
        ) from None


def chat(
    agent: Any,
    messages: list[dict[str, str]],
    session_id: str = "default-session",
) -> str:
    """Invoke the agent on trimmed conversation history scoped to `session_id`."""
    if not messages:
        return "Hi! I'm Verdant, your grocery shopping assistant. Ask me about any pantry item or tell me what you would like to add to your cart."

    trimmed = _trim_history(messages)
    latest_user = next(
        (m.get("content", "") for m in reversed(trimmed) if m.get("role") == "user"),
        "",
    )
    comparison_pid = extract_product_id_for_comparison(latest_user)

    token = _active_session_id.set(session_id)
    try:
        result = _invoke_with_rate_limit_guard(agent, trimmed, comparison_pid)
    finally:
        _active_session_id.reset(token)

    if isinstance(result, str):
        return result

    ai_messages = result.get("messages", [])
    if not ai_messages:
        raise RuntimeError("Agent returned no response messages.")
    return _extract_text(ai_messages[-1].content)
