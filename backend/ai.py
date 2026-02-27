import os
import json
from dataclasses import dataclass

import httpx


OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"
PRIMARY_MODEL = "openai/gpt-oss-120b:free"
FALLBACK_MODEL = "openai/gpt-oss-120b"
MODEL_CANDIDATES = (PRIMARY_MODEL, FALLBACK_MODEL)
AI_CHAT_RESPONSE_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "required": ["assistant_message", "board_updates"],
    "properties": {
        "assistant_message": {
            "type": "string",
            "minLength": 1,
            "maxLength": 4000,
        },
        "board_updates": {
            "type": ["object", "null"],
            "additionalProperties": False,
            "required": ["board"],
            "properties": {
                "board": {
                    "type": "object",
                    "additionalProperties": True,
                }
            },
        },
    },
}


@dataclass
class AIResult:
    model: str
    text: str


class OpenRouterClient:
    def __init__(
        self,
        api_key: str,
        *,
        base_url: str = OPENROUTER_URL,
        timeout_seconds: float = 30.0,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        if not api_key:
            raise ValueError("OPENROUTER_API_KEY is not configured.")
        self._api_key = api_key
        self._base_url = base_url
        self._timeout_seconds = timeout_seconds
        self._transport = transport

    async def chat_text(self, prompt: str) -> AIResult:
        if not prompt.strip():
            raise ValueError("Prompt must not be empty.")

        last_error: str | None = None
        for model in MODEL_CANDIDATES:
            try:
                text = await self._chat_with_model(model, prompt)
                return AIResult(model=model, text=text)
            except Exception as exc:  # fallback to next model candidate
                last_error = str(exc)

        raise RuntimeError(last_error or "OpenRouter request failed.")

    async def _chat_with_model(self, model: str, prompt: str) -> str:
        payload = {
            "model": model,
            "messages": [{"role": "user", "content": prompt}],
        }
        headers = {
            "Authorization": f"Bearer {self._api_key}",
            "Content-Type": "application/json",
        }
        async with httpx.AsyncClient(
            timeout=self._timeout_seconds,
            transport=self._transport,
        ) as client:
            response = await client.post(self._base_url, json=payload, headers=headers)
        response.raise_for_status()
        data = response.json()
        text = _extract_text(data)
        if not text:
            raise RuntimeError("OpenRouter returned an empty completion.")
        return text


def create_openrouter_client() -> OpenRouterClient:
    return OpenRouterClient(api_key=os.environ.get("OPENROUTER_API_KEY", ""))


def build_chat_prompt(
    *,
    user_message: str,
    history: list[dict],
    current_payload: dict,
    response_schema: dict = AI_CHAT_RESPONSE_SCHEMA,
) -> str:
    history_lines = []
    for item in history:
        role = item.get("role", "")
        content = item.get("content", "")
        if not isinstance(role, str) or not isinstance(content, str):
            continue
        history_lines.append(f"{role}: {content}")

    history_block = "\n".join(history_lines) if history_lines else "(none)"

    instruction = (
        "You are a project management assistant for a Kanban board.\n"
        "Return ONLY valid JSON with no markdown fences.\n"
        "If no board change is needed, set board_updates to null.\n"
        "If a change is needed, set board_updates.board to the FULL updated board object.\n"
        "Do not change user identity fields."
    )

    return (
        f"{instruction}\n\n"
        f"Response JSON Schema:\n{json.dumps(response_schema, indent=2)}\n\n"
        f"Conversation history:\n{history_block}\n\n"
        f"Current kanban JSON:\n{json.dumps(current_payload, indent=2)}\n\n"
        f"Latest user message:\n{user_message.strip()}\n"
    )


def parse_json_object(text: str) -> dict:
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.strip("`")
        cleaned = cleaned.replace("json\n", "", 1).strip()
    try:
        data = json.loads(cleaned)
    except json.JSONDecodeError:
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start == -1 or end == -1 or end <= start:
            raise ValueError("AI response did not contain valid JSON.") from None
        try:
            data = json.loads(cleaned[start : end + 1])
        except json.JSONDecodeError:
            raise ValueError("AI response did not contain valid JSON.") from None

    if not isinstance(data, dict):
        raise ValueError("AI response JSON must be an object.")
    return data


def validate_chat_payload(data: dict) -> tuple[str, dict | None]:
    allowed_top_keys = {"assistant_message", "board_updates"}
    if set(data.keys()) != allowed_top_keys:
        raise ValueError("AI response must contain assistant_message and board_updates.")

    assistant_message = data.get("assistant_message")
    if not isinstance(assistant_message, str) or not assistant_message.strip():
        raise ValueError("assistant_message must be a non-empty string.")
    if len(assistant_message) > 4000:
        raise ValueError("assistant_message must be <= 4000 chars.")

    board_updates = data.get("board_updates")
    if board_updates is None:
        return assistant_message.strip(), None
    if not isinstance(board_updates, dict):
        raise ValueError("board_updates must be an object or null.")
    if set(board_updates.keys()) != {"board"}:
        raise ValueError("board_updates must contain only board.")
    board = board_updates.get("board")
    if not isinstance(board, dict):
        raise ValueError("board_updates.board must be an object.")
    return assistant_message.strip(), board


def _extract_text(data: dict) -> str:
    choices = data.get("choices")
    if not isinstance(choices, list) or not choices:
        return ""
    message = choices[0].get("message")
    if not isinstance(message, dict):
        return ""
    content = message.get("content")
    if isinstance(content, str):
        return content.strip()
    if isinstance(content, list):
        text_parts = []
        for item in content:
            if isinstance(item, dict) and item.get("type") == "text":
                text_value = item.get("text")
                if isinstance(text_value, str):
                    text_parts.append(text_value)
        return "".join(text_parts).strip()
    return ""
