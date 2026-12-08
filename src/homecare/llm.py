"""A small client for llama-server's OpenAI-compatible chat API, standard library only.

Adapted from PetroKnowledge `llm.py` (MIT, same author). The request names no model: the
server answers with the GGUF it has loaded, which `homecare.models.served` checked by SHA-256.
"""

import json
import urllib.error
import urllib.request
from typing import Any

TIMEOUT_SECONDS = 900


class ModelServerError(RuntimeError):
    """The model server could not be reached or returned an unusable reply."""


def check_notes_thinking_allowed(model_name: str, reasoning: bool) -> None:
    """Refuse thinking mode on untrusted care notes for models that regressed under prompt
    injection testing."""
    if not reasoning:
        return
    normalised = model_name.strip().lower().replace("_", "-").replace(" ", "-")
    if normalised.startswith("gemma-4") or normalised.startswith("gemma4"):
        raise ValueError(
            "Thinking mode is disabled for Gemma 4 on untrusted care notes because "
            "prompt-injection testing measured safeguarding downgrades."
        )


def parse_json(content: str) -> Any:
    """Parse a JSON reply, allowing a single fenced JSON block when thinking is enabled."""
    text = content.strip()
    if text.startswith("```"):
        lines = text.splitlines()
        if len(lines) >= 3 and lines[-1].strip() == "```":
            text = "\n".join(lines[1:-1]).strip()
    return json.loads(text)


def chat_payload(
    system: str,
    user: str,
    schema: dict[str, Any],
    temperature: float,
    seed: int,
    max_tokens: int,
    reasoning: bool = False,
) -> dict[str, Any]:
    if reasoning:
        schema_note = (
            "\n\nReturn ONLY a single valid JSON object matching this schema:\n"
            + json.dumps(schema, ensure_ascii=False)
        )
        return {
            "messages": [
                {"role": "system", "content": system + schema_note},
                {"role": "user", "content": user},
            ],
            "temperature": temperature,
            "seed": seed,
            "max_tokens": max_tokens,
            # Thinking models corrupt outputs under server-side grammar constraints;
            # validate the returned JSON strictly in Python instead.
            "chat_template_kwargs": {"enable_thinking": True},
        }
    return {
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        "temperature": temperature,
        "seed": seed,
        "max_tokens": max_tokens,
        "response_format": {
            "type": "json_schema",
            "json_schema": {"name": "answer", "schema": schema},
        },
        # Reasoning would be thrown away, so it is switched off at the chat template.
        "chat_template_kwargs": {"enable_thinking": False},
    }


def chat(
    url: str,
    system: str,
    user: str,
    schema: dict[str, Any],
    temperature: float = 0.0,
    seed: int = 7,
    max_tokens: int = 1024,
    reasoning: bool = False,
) -> Any:
    """One chat request whose reply must follow `schema`; the reply's JSON."""
    payload = chat_payload(system, user, schema, temperature, seed, max_tokens, reasoning=reasoning)
    body = json.dumps(payload)
    request = urllib.request.Request(
        url + "/v1/chat/completions",
        data=body.encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
            reply = json.loads(response.read())
        choice = reply["choices"][0]
        finish = choice["finish_reason"]
        content = choice["message"]["content"]
        thought = choice["message"].get("reasoning_content")
    except urllib.error.HTTPError as error:
        detail = error.read().decode("utf-8", errors="replace")[:500]
        raise ModelServerError(f"model server at {url} refused the request: {detail}") from error
    except (urllib.error.URLError, OSError, ValueError, KeyError, IndexError, TypeError) as error:
        raise ModelServerError(f"model server at {url} failed: {error}") from error
    if thought and not reasoning:
        raise ModelServerError("the model reasoned although reasoning is off")
    # A reply cut off at max_tokens can still be valid JSON, so only a finished reply is used.
    if finish != "stop":
        raise ModelServerError(f"the model's reply did not finish ({finish})")
    try:
        return parse_json(content) if reasoning else json.loads(content)
    except (json.JSONDecodeError, TypeError) as error:
        raise ModelServerError("the model's reply is not valid JSON") from error
