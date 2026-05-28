from __future__ import annotations

import json
import os
import time
from typing import Any
import urllib.error
import urllib.request

from .config import RuntimeConfig, append_history, append_log


class HermesApiError(RuntimeError):
    pass


def base_url() -> str:
    configured = (os.getenv("OPENAI_BASE_URL") or "").strip()
    if configured:
        return configured.rstrip("/")
    region = (os.getenv("OCI_RESPONSES_REGION") or "").strip()
    if not region:
        region = "us-chicago-1"
    return f"https://inference.generativeai.{region}.oci.oraclecloud.com/openai/v1"


def chat_completions_url() -> str:
    root = base_url().rstrip("/")
    if root.endswith("/chat/completions"):
        return root
    return f"{root}/chat/completions"


def _headers() -> dict[str, str]:
    api_key = (os.getenv("OCI_RESPONSES_API_KEY") or os.getenv("OPENAI_API_KEY") or "").strip()
    if not api_key:
        raise HermesApiError("OCI_RESPONSES_API_KEY is required")
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
        "Accept": "application/json",
        "User-Agent": "hermes-standalone/0.1",
    }
    project_ocid = (os.getenv("OCI_RESPONSES_PROJECT_OCID") or "").strip()
    if project_ocid:
        headers["opc-genai-project-id"] = project_ocid
    return headers


def _extract_answer(payload: Any) -> str:
    if isinstance(payload, dict):
        choices = payload.get("choices")
        if isinstance(choices, list) and choices:
            first = choices[0]
            if isinstance(first, dict):
                message = first.get("message")
                if isinstance(message, dict):
                    content = message.get("content")
                    if isinstance(content, str) and content.strip():
                        return content.strip()
                text = first.get("text")
                if isinstance(text, str) and text.strip():
                    return text.strip()
        for key in ("answer", "response", "output", "text", "content"):
            value = payload.get(key)
            if isinstance(value, str) and value.strip():
                return value.strip()
    if isinstance(payload, str):
        return payload.strip()
    return json.dumps(payload, ensure_ascii=False, indent=2)


def ask(config: RuntimeConfig, message: str, *, system: str | None = None) -> str:
    model_config = config.model_config
    model = str(model_config.get("model") or config.model_alias)
    temperature = float(model_config.get("temperature", 0.2))
    messages: list[dict[str, str]] = []
    if system:
        messages.append({"role": "system", "content": system})
    messages.append({"role": "user", "content": message})
    body = {
        "model": model,
        "messages": messages,
        "temperature": temperature,
    }
    encoded = json.dumps(body, ensure_ascii=False).encode("utf-8")
    started = time.time()
    request = urllib.request.Request(chat_completions_url(), data=encoded, headers=_headers(), method="POST")
    try:
        with urllib.request.urlopen(request, timeout=120) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")[:1000]
        append_log(f"api_error status={exc.code} detail={detail}")
        raise HermesApiError(f"model endpoint returned HTTP {exc.code}: {detail}") from exc
    except urllib.error.URLError as exc:
        append_log(f"api_error reason={exc.reason}")
        raise HermesApiError(f"model endpoint could not be reached: {exc.reason}") from exc

    answer = _extract_answer(payload)
    append_history(
        {
            "type": "chat",
            "model_alias": config.model_alias,
            "model": model,
            "message": message,
            "answer": answer,
            "duration_ms": round((time.time() - started) * 1000),
        }
    )
    return answer
