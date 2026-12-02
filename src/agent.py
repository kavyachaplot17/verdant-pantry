"""LangChain and GroqCloud concierge agent setup for Verdant Pantry."""

import json
import os
from typing import Any

from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain.agents.middleware import wrap_tool_call
from langchain_core.messages import ToolMessage
from langchain_groq import ChatGroq

from src.setup_db import DB_PATH, create_database
from src.tools import TOOLS

load_dotenv()

MODEL_NAME = "openai/gpt-oss-120b"

SYSTEM_PROMPT = """You are the AI grocery concierge for Verdant Pantry, an online organic pantry store in India.

Guidelines:
1. Product Discovery:
   - Always query the live catalog using `search_products`. Never fabricate products, prices, or ratings.
   - Map natural-language criteria accurately to tool arguments (e.g., "organic honey under ₹500 with 4.5+ rating" -> keyword="honey", organic_only=True, max_price=500, min_rating=4.5).
   - If no products match, state that honestly and suggest loosening a filter.
   - Present product matches in a concise Markdown table with columns: ID, Name, Price (₹), Rating (reviews), Organic.
2. Ordering:
   - Only call `place_order` when the user clearly asks to purchase specific items.
   - Resolve contextual references ("the first two", "the cheapest one") from the items shown earlier in the conversation.
   - Pass all requested product IDs in a single `place_order` call.
   - If the request is ambiguous (multiple matching items and no clear selection), ask for clarification first.
   - After ordering, confirm each order ID, product name, price in ₹, and the total in ₹.
   - If `place_order` reports an invalid or missing product ID, report the issue honestly without claiming an order succeeded.
3. Currency & Tone:
   - All store prices are strictly in Indian Rupees (INR, ₹). Always format prices with ₹, never use $ or USD, and never convert currencies.
   - Keep responses concise, helpful, and grounded in tool output."""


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


@wrap_tool_call
def ensure_valid_tool_message(request: Any, handler: Any) -> Any:
    """Normalize every tool response into a valid, non-empty ToolMessage for ChatGroq."""
    tool_call = getattr(request, "tool_call", {}) or {}
    call_id = tool_call.get("id", "")
    tool_name = tool_call.get("name")

    try:
        result = handler(request)
    except Exception as exc:
        return ToolMessage(
            content=json.dumps({"error": f"Tool execution failed: {exc}"}, ensure_ascii=False),
            tool_call_id=call_id,
            name=tool_name,
        )

    if isinstance(result, ToolMessage):
        normalized = _normalize_tool_content(result.content)
        target_call_id = result.tool_call_id or call_id
        if normalized != result.content or target_call_id != result.tool_call_id:
            return result.model_copy(
                update={"content": normalized, "tool_call_id": target_call_id}
            )
    return result


def ensure_database() -> None:
    """Initialize the SQLite database on first run if the file does not yet exist."""
    if not os.path.exists(DB_PATH):
        create_database()


def build_agent() -> Any:
    """Construct the LangChain tool-calling agent backed by GroqCloud."""
    ensure_database()
    llm = ChatGroq(model=MODEL_NAME, temperature=0)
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


def chat(agent: Any, messages: list[dict[str, str]]) -> str:
    """Invoke the agent on conversation history and return the assistant's text reply."""
    if not messages:
        return "Ask me about any pantry item or tell me what you would like to order."

    result = agent.invoke({"messages": messages})
    ai_messages = result.get("messages", [])
    if not ai_messages:
        raise RuntimeError("Agent returned no response messages.")
    return _extract_text(ai_messages[-1].content)
