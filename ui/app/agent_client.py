from __future__ import annotations

import base64
import binascii
from contextlib import contextmanager
import json
import os
from pathlib import Path
import re
import shlex
import subprocess
import tempfile
import time
import uuid
import unicodedata
import urllib.error
import urllib.request
from typing import Any, Dict, List, Optional, Tuple

from .config import Settings
from .guardrails import BLOCKED_MESSAGE, evaluate_guardrails
from .models import AudioOutput, ChatRequest, ChatResponse, TraceEvent
from .security import SecurityError, redact_sensitive, validate_agent_url


TTS_MARKER_RE = re.compile(r"\[\[tts:(.*?)\]\]", re.IGNORECASE | re.DOTALL)
OPENCLAW_SESSION_KEY_RE = re.compile(r"^[A-Za-z0-9_.:-]{1,80}$")
OPENCLAW_TOOL_ARTIFACT_KEYS = frozenset(
    {
        "exitCode",
        "exitId",
        "exit_code",
        "output",
        "returncode",
        "stderr",
        "stdout",
    }
)
OPENCLAW_INTERNAL_TEXT_RE = re.compile(
    r"(?:^|\n)\s*(?:listing shows|let's |the file appears|search for|thus answer|provide concise answer)",
    re.IGNORECASE,
)
PT_DIGITS = (
    "zero",
    "um",
    "dois",
    "três",
    "quatro",
    "cinco",
    "seis",
    "sete",
    "oito",
    "nove",
)
PT_TEENS = {
    10: "dez",
    11: "onze",
    12: "doze",
    13: "treze",
    14: "quatorze",
    15: "quinze",
    16: "dezesseis",
    17: "dezessete",
    18: "dezoito",
    19: "dezenove",
}
PT_TENS = {
    20: "vinte",
    30: "trinta",
    40: "quarenta",
    50: "cinquenta",
    60: "sessenta",
    70: "setenta",
    80: "oitenta",
    90: "noventa",
}
PT_HUNDREDS = {
    100: "cem",
    200: "duzentos",
    300: "trezentos",
    400: "quatrocentos",
    500: "quinhentos",
    600: "seiscentos",
    700: "setecentos",
    800: "oitocentos",
    900: "novecentos",
}
PT_MONTHS = {
    1: "janeiro",
    2: "fevereiro",
    3: "março",
    4: "abril",
    5: "maio",
    6: "junho",
    7: "julho",
    8: "agosto",
    9: "setembro",
    10: "outubro",
    11: "novembro",
    12: "dezembro",
}
PT_ORDINALS = {
    1: "primeiro",
    2: "segundo",
    3: "terceiro",
    4: "quarto",
    5: "quinto",
    6: "sexto",
    7: "sétimo",
    8: "oitavo",
    9: "nono",
    10: "décimo",
}
PT_STATE_ABBREVIATIONS = {
    "AC": "Acre",
    "AL": "Alagoas",
    "AP": "Amapá",
    "AM": "Amazonas",
    "BA": "Bahia",
    "CE": "Ceará",
    "DF": "Distrito Federal",
    "ES": "Espírito Santo",
    "GO": "Goiás",
    "MA": "Maranhão",
    "MT": "Mato Grosso",
    "MS": "Mato Grosso do Sul",
    "MG": "Minas Gerais",
    "PA": "Pará",
    "PB": "Paraíba",
    "PR": "Paraná",
    "PE": "Pernambuco",
    "PI": "Piauí",
    "RJ": "Rio de Janeiro",
    "RN": "Rio Grande do Norte",
    "RS": "Rio Grande do Sul",
    "RO": "Rondônia",
    "RR": "Roraima",
    "SC": "Santa Catarina",
    "SP": "São Paulo",
    "SE": "Sergipe",
    "TO": "Tocantins",
}
WIND_DIRECTION_ABBREVIATIONS = {
    "N": "norte",
    "S": "sul",
    "E": "leste",
    "W": "oeste",
    "NE": "nordeste",
    "NW": "noroeste",
    "SE": "sudeste",
    "SW": "sudoeste",
    "ENE": "leste-nordeste",
    "ESE": "leste-sudeste",
    "NNE": "norte-nordeste",
    "NNW": "norte-noroeste",
    "SSE": "sul-sudeste",
    "SSW": "sul-sudoeste",
    "WNW": "oeste-noroeste",
    "WSW": "oeste-sudoeste",
}
VOICE_UNIT_NAMES = {
    "mm": ("milímetro", "milímetros"),
    "cm": ("centímetro", "centímetros"),
    "km": ("quilômetro", "quilômetros"),
    "kg": ("quilograma", "quilogramas"),
    "g": ("grama", "gramas"),
    "ml": ("mililitro", "mililitros"),
    "l": ("litro", "litros"),
    "kb": ("quilobyte", "quilobytes"),
    "mb": ("megabyte", "megabytes"),
    "gb": ("gigabyte", "gigabytes"),
    "tb": ("terabyte", "terabytes"),
    "ms": ("milissegundo", "milissegundos"),
}
VOICE_ORDERED_LIST_RE = re.compile(r"(?m)^(\s*)(\d{1,2})[.)]\s+")
VOICE_CURRENCY_RE = re.compile(r"R\$\s*([+-]?(?:\d{1,3}(?:\.\d{3})+|\d+))(?:,(\d{1,2}))?")
VOICE_DATE_RE = re.compile(r"\b(\d{1,2})/(\d{1,2})/(\d{2,4})\b")
VOICE_TIME_COLON_RE = re.compile(r"\b(\d{1,2}):(\d{2})\b")
VOICE_TIME_H_RE = re.compile(r"\b(\d{1,2})h(?:(\d{2}))?\b", re.IGNORECASE)
VOICE_TEMP_RANGE_RE = re.compile(
    r"(?<![\w/])([+-]?\d+(?:[,.]\d+)?)\s*(?:°|º)\s*C\s*(?:[-–—‑]|\ba\b|\be\b|\baté\b)\s*([+-]?\d+(?:[,.]\d+)?)\s*(?:°|º)?\s*C\b",
    re.IGNORECASE,
)
VOICE_TEMP_RE = re.compile(r"(?<![\w/])([+-]?\d+(?:[,.]\d+)?)\s*(?:°|º)\s*C\b", re.IGNORECASE)
VOICE_PERCENT_RE = re.compile(r"(?<![\w/])([+-]?\d+(?:[,.]\d+)?)\s*%")
VOICE_RATE_RANGE_RE = re.compile(
    r"(?<![\w/])([+-]?\d+(?:[,.]\d+)?)\s*[-–—‑]\s*([+-]?\d+(?:[,.]\d+)?)\s*km\s*/\s*h\b",
    re.IGNORECASE,
)
VOICE_RATE_RE = re.compile(r"(?<![\w/])([+-]?\d+(?:[,.]\d+)?)\s*km\s*/\s*h\b", re.IGNORECASE)
VOICE_UNIT_RE = re.compile(
    r"(?<![\w/])([+-]?\d+(?:[,.]\d+)?)\s*(mm|cm|km|kg|g|ml|l|kb|mb|gb|tb|ms)\b",
    re.IGNORECASE,
)
VOICE_GENERIC_NUMBER_RE = re.compile(r"(?<![\w/@#:+/.-])([+-]?\d+(?:[,.]\d+)?)(?![\w/@#:/.-])")
VOICE_CODE_SPAN_RE = re.compile(r"(```.*?```|`[^`\n]+`)", re.DOTALL)
VOICE_STATE_RE = re.compile(r"\(([A-Z]{2})\)")
VOICE_WIND_DIRECTION_RE = re.compile(r"\b(N|S|E|W|NE|NW|SE|SW|ENE|ESE|NNE|NNW|SSE|SSW|WNW|WSW)\b")


@contextmanager
def _file_lock(lock_path: Path):
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    with lock_path.open("a", encoding="utf-8") as lock_file:
        try:
            import fcntl  # type: ignore

            fcntl.flock(lock_file.fileno(), fcntl.LOCK_EX)
        except (ImportError, OSError):
            pass
        try:
            yield
        finally:
            try:
                import fcntl  # type: ignore

                fcntl.flock(lock_file.fileno(), fcntl.LOCK_UN)
            except (ImportError, OSError):
                pass


def _metric_value(data: Dict[str, Any], *keys: str, default: Any = None) -> Any:
    for key in keys:
        value = data.get(key)
        if value is not None:
            return value
    return default


def _normalize_answer(payload: Any) -> str:
    if isinstance(payload, str):
        return payload
    if isinstance(payload, dict):
        choices = payload.get("choices")
        if isinstance(choices, list) and choices:
            first = choices[0]
            if isinstance(first, dict):
                message = first.get("message")
                if isinstance(message, dict):
                    content = message.get("content")
                    if isinstance(content, str) and content.strip():
                        return _strip_tts_markup(content)
                text = first.get("text")
                if isinstance(text, str) and text.strip():
                    return _strip_tts_markup(text)
        for key in ("answer", "content", "message", "output", "response", "text"):
            value = payload.get(key)
            if isinstance(value, str) and value.strip():
                return _strip_tts_markup(value)
        return json.dumps(payload, ensure_ascii=False, indent=2)
    return str(payload)


def _strip_tts_markup(text: str) -> str:
    marker = _extract_tts_text(text)
    if marker and TTS_MARKER_RE.fullmatch(text.strip()):
        return marker
    cleaned = TTS_MARKER_RE.sub(lambda match: match.group(1).strip(), text)
    return cleaned.strip() or text.strip()


def _extract_tts_text(text: str) -> str:
    match = TTS_MARKER_RE.search(text or "")
    if not match:
        return ""
    return match.group(1).strip()


def _under_thousand_to_words(value: int) -> str:
    if value < 10:
        return PT_DIGITS[value]
    if value < 20:
        return PT_TEENS[value]
    if value < 100:
        ten = (value // 10) * 10
        remainder = value % 10
        if not remainder:
            return PT_TENS[ten]
        return f"{PT_TENS[ten]} e {PT_DIGITS[remainder]}"
    if value == 100:
        return PT_HUNDREDS[100]
    hundred = (value // 100) * 100
    remainder = value % 100
    prefix = "cento" if hundred == 100 else PT_HUNDREDS[hundred]
    if not remainder:
        return prefix
    return f"{prefix} e {_under_thousand_to_words(remainder)}"


def _int_to_words_pt_br(value: int) -> str:
    if value < 0:
        return f"menos {_int_to_words_pt_br(abs(value))}"
    if value < 1000:
        return _under_thousand_to_words(value)

    for divisor, singular, plural in (
        (1_000_000_000, "bilhão", "bilhões"),
        (1_000_000, "milhão", "milhões"),
    ):
        if value >= divisor:
            major = value // divisor
            remainder = value % divisor
            label = singular if major == 1 else plural
            words = f"{_int_to_words_pt_br(major)} {label}"
            if remainder:
                words = f"{words} e {_int_to_words_pt_br(remainder)}"
            return words

    thousands = value // 1000
    remainder = value % 1000
    words = "mil" if thousands == 1 else f"{_int_to_words_pt_br(thousands)} mil"
    if remainder:
        words = f"{words} e {_int_to_words_pt_br(remainder)}"
    return words


def _split_number_string(raw: str) -> Tuple[str, str, str]:
    cleaned = raw.strip().replace(" ", "").replace("\u00a0", "").replace("\u202f", "")
    sign = ""
    if cleaned.startswith(("+", "-")):
        sign = cleaned[0]
        cleaned = cleaned[1:]
    if "," in cleaned:
        integer, fraction = cleaned.split(",", 1)
        return sign, integer.replace(".", "") or "0", re.sub(r"\D", "", fraction)
    if "." in cleaned:
        parts = cleaned.split(".")
        if len(parts) > 1 and all(len(part) == 3 for part in parts[1:]):
            return sign, "".join(parts) or "0", ""
        return sign, parts[0] or "0", re.sub(r"\D", "", "".join(parts[1:]))
    return sign, re.sub(r"\D", "", cleaned) or "0", ""


def _number_string_to_words_pt_br(raw: str) -> str:
    sign, integer_raw, fraction = _split_number_string(raw)
    words = _int_to_words_pt_br(int(integer_raw))
    if sign == "-":
        words = f"menos {words}"
    if fraction:
        fraction_words = " ".join(PT_DIGITS[int(digit)] for digit in fraction if digit.isdigit())
        if fraction_words:
            words = f"{words} vírgula {fraction_words}"
    return words


def _number_string_is_one(raw: str) -> bool:
    sign, integer_raw, fraction = _split_number_string(raw)
    return sign != "-" and int(integer_raw) == 1 and (not fraction or int(fraction) == 0)


def _currency_to_words(match: re.Match[str]) -> str:
    reais_raw = match.group(1)
    cents_raw = (match.group(2) or "").ljust(2, "0")[:2]
    reais = int(_split_number_string(reais_raw)[1])
    cents = int(cents_raw) if cents_raw else 0
    parts = []
    if reais:
        real_label = "real" if reais == 1 else "reais"
        parts.append(f"{_int_to_words_pt_br(reais)} {real_label}")
    if cents:
        cent_label = "centavo" if cents == 1 else "centavos"
        parts.append(f"{_int_to_words_pt_br(cents)} {cent_label}")
    return " e ".join(parts) if parts else "zero reais"


def _date_to_words(match: re.Match[str]) -> str:
    day = int(match.group(1))
    month = int(match.group(2))
    year_raw = match.group(3)
    if not 1 <= day <= 31 or month not in PT_MONTHS:
        return match.group(0)
    year = int(year_raw) + 2000 if len(year_raw) == 2 else int(year_raw)
    return f"{_int_to_words_pt_br(day)} de {PT_MONTHS[month]} de {_int_to_words_pt_br(year)}"


def _time_to_words(hour_raw: str, minute_raw: Optional[str]) -> str:
    hour = int(hour_raw)
    if hour > 23:
        return f"{_int_to_words_pt_br(hour)} horas"
    if minute_raw is None:
        return f"{_int_to_words_pt_br(hour)} horas"
    minute = int(minute_raw)
    if minute == 0:
        return f"{_int_to_words_pt_br(hour)} horas"
    return f"{_int_to_words_pt_br(hour)} horas e {_int_to_words_pt_br(minute)} minutos"


def _ordered_list_to_words(match: re.Match[str]) -> str:
    number = int(match.group(2))
    label = PT_ORDINALS.get(number) or _int_to_words_pt_br(number)
    return f"{match.group(1)}- {label}: "


def _rate_range_to_words(match: re.Match[str]) -> str:
    start = _number_string_to_words_pt_br(match.group(1))
    end = _number_string_to_words_pt_br(match.group(2))
    return f"{start} a {end} quilômetros por hora"


def _temperature_range_to_words(match: re.Match[str]) -> str:
    start = _number_string_to_words_pt_br(match.group(1))
    end = _number_string_to_words_pt_br(match.group(2))
    return f"{start} a {end} graus Celsius"


def _state_abbreviation_to_words(match: re.Match[str]) -> str:
    abbreviation = match.group(1)
    return f"({PT_STATE_ABBREVIATIONS.get(abbreviation, abbreviation)})"


def _wind_direction_to_words(match: re.Match[str]) -> str:
    value = match.group(1)
    return WIND_DIRECTION_ABBREVIATIONS.get(value, value)


def _unit_to_words(match: re.Match[str]) -> str:
    number_raw = match.group(1)
    unit_key = match.group(2).lower()
    singular, plural = VOICE_UNIT_NAMES[unit_key]
    label = singular if _number_string_is_one(number_raw) else plural
    return f"{_number_string_to_words_pt_br(number_raw)} {label}"


def _remove_repeated_wind_direction(text: str) -> str:
    for label in sorted(set(WIND_DIRECTION_ABBREVIATIONS.values()), key=len, reverse=True):
        label_pattern = re.escape(label).replace(r"\-", r"[-‑]")
        text = re.sub(rf"\b{label_pattern}\s*\({re.escape(label)}\)", label, text, flags=re.IGNORECASE)
    return text


def _transform_voice_text_segment(segment: str) -> str:
    text = segment.replace("\u00a0", " ").replace("\u202f", " ")
    text = re.sub(r"(?<!\w)[~≈]\s*", "aproximadamente ", text)
    text = VOICE_ORDERED_LIST_RE.sub(_ordered_list_to_words, text)
    text = VOICE_STATE_RE.sub(_state_abbreviation_to_words, text)
    text = VOICE_WIND_DIRECTION_RE.sub(_wind_direction_to_words, text)
    text = _remove_repeated_wind_direction(text)
    text = VOICE_CURRENCY_RE.sub(_currency_to_words, text)
    text = VOICE_DATE_RE.sub(_date_to_words, text)
    text = VOICE_TIME_COLON_RE.sub(lambda match: _time_to_words(match.group(1), match.group(2)), text)
    text = VOICE_TIME_H_RE.sub(lambda match: _time_to_words(match.group(1), match.group(2)), text)
    text = VOICE_TEMP_RANGE_RE.sub(_temperature_range_to_words, text)
    text = re.sub(r"\bentre ([^,.()\n]+?) a ([^,.()\n]+? graus Celsius)", r"entre \1 e \2", text)
    text = re.sub(r"\be\s+e\b", "e", text, flags=re.IGNORECASE)
    text = VOICE_TEMP_RE.sub(lambda match: f"{_number_string_to_words_pt_br(match.group(1))} graus Celsius", text)
    text = VOICE_PERCENT_RE.sub(lambda match: f"{_number_string_to_words_pt_br(match.group(1))} por cento", text)
    text = VOICE_RATE_RANGE_RE.sub(_rate_range_to_words, text)
    text = VOICE_RATE_RE.sub(lambda match: f"{_number_string_to_words_pt_br(match.group(1))} quilômetros por hora", text)
    text = VOICE_UNIT_RE.sub(_unit_to_words, text)
    text = re.sub(r"\bkm\s*/\s*h\b", "quilômetros por hora", text, flags=re.IGNORECASE)
    text = re.sub(r"[ \t]+[–—‑-][ \t]+", ", ", text)
    text = VOICE_GENERIC_NUMBER_RE.sub(lambda match: _number_string_to_words_pt_br(match.group(1)), text)
    return text


def _voice_friendly_text(text: str) -> str:
    if not text:
        return text
    parts = VOICE_CODE_SPAN_RE.split(text)
    transformed = [
        part if part.startswith("`") else _transform_voice_text_segment(part)
        for part in parts
    ]
    return "".join(transformed).strip()


def _apply_voice_friendly_answer(settings: Settings, answer: str, trace: List[TraceEvent]) -> str:
    if not settings.voice_friendly_text_enabled:
        return answer
    friendly = _voice_friendly_text(answer)
    if friendly != answer:
        trace.append(
            TraceEvent(
                label="Voice text",
                status="pass",
                detail="Expanded numbers, symbols, and common units for TTS playback.",
            )
        )
    return friendly


def _mock_answer(request: ChatRequest) -> str:
    scenario = request.scenario_id or "customer-demo"
    audio_note = "\nAudio input: received by the demo UI." if request.audio else ""
    return (
        "Demo response from the OpenClaw adapter.\n\n"
        f"Scenario: {scenario}\n"
        "Recommended flow:\n"
        "1. Confirm the customer goal and required system boundary.\n"
        "2. Execute only the approved tool path for the selected environment.\n"
        "3. Return a concise answer with traceability, safety notes, and next action.\n\n"
        f"User prompt: {request.message}"
        f"{audio_note}"
    )


def _command_env(settings: Settings) -> Dict[str, str]:
    allowed = {}
    for name in settings.command_env_allowlist:
        if name in os.environ:
            allowed[name] = os.environ[name]
    return allowed


def _run_http_agent(settings: Settings, request: ChatRequest, session_id: str) -> ChatResponse:
    if not settings.agent_http_url:
        raise SecurityError("OPENCLAW_HTTP_URL is required for HTTP mode.")
    url = validate_agent_url(settings.agent_http_url, settings.allow_remote_agent_http)
    started = time.perf_counter()
    headers = {"Accept": "application/json", "Content-Type": "application/json"}
    if settings.agent_http_api_key:
        headers["Authorization"] = f"Bearer {settings.agent_http_api_key}"
    body = {
        "message": request.message,
        "session_id": session_id,
        "scenario_id": request.scenario_id,
        "controls": request.controls,
        "source": "hermes-demo-ui",
    }
    if request.audio:
        body["audio"] = {
            "mime_type": request.audio.mime_type,
            "data": request.audio.data,
            "duration_ms": request.audio.duration_ms,
            "transcript": request.audio.transcript,
        }

    request_body = json.dumps(body, ensure_ascii=False).encode("utf-8")
    http_request = urllib.request.Request(url, data=request_body, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(http_request, timeout=settings.request_timeout_seconds) as response:
            content_type = response.headers.get("content-type", "")
            raw = response.read(1_000_000).decode("utf-8", errors="replace")
            payload: Any = json.loads(raw) if "application/json" in content_type else raw
    except urllib.error.HTTPError as exc:
        raise RuntimeError(f"Agent endpoint returned HTTP {exc.code}.") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError("Agent endpoint is unavailable.") from exc

    elapsed_ms = int((time.perf_counter() - started) * 1000)
    metrics = payload.get("metrics", {}) if isinstance(payload, dict) else {}
    usage = payload.get("usage", {}) if isinstance(payload, dict) else {}
    trace = [
        TraceEvent(label="Policy gate", status="pass", detail="Server-side URL policy accepted the configured endpoint."),
        TraceEvent(label="OpenClaw HTTP", status="pass", detail="Agent endpoint returned a response.", duration_ms=elapsed_ms),
    ]
    answer = _apply_voice_friendly_answer(settings, _normalize_answer(payload), trace)
    return ChatResponse(
        session_id=session_id,
        mode="http",
        answer=answer,
        trace=trace,
        metrics={
            "latency_ms": elapsed_ms,
            "tokens": _metric_value(
                metrics,
                "tokens",
                "total_tokens",
                default=_metric_value(usage, "total_tokens", default="n/a"),
            ),
            "estimated_cost": _metric_value(metrics, "cost", "estimated_cost", default="n/a"),
            "safety": _metric_value(metrics, "safety", "guardrail", default="checked"),
        },
    )


def _chat_completions_url(base_url: str) -> str:
    trimmed = base_url.rstrip("/")
    if trimmed.endswith("/chat/completions"):
        return trimmed
    return f"{trimmed}/chat/completions"


def _temperature_value(request: ChatRequest) -> float:
    raw = request.controls.get("temperature", 0.2)
    try:
        value = float(raw)
    except (TypeError, ValueError):
        return 0.2
    return max(0.0, min(1.0, value))


def _audio_format(mime_type: str) -> str:
    if mime_type in {"audio/wav", "audio/x-wav"}:
        return "wav"
    if mime_type in {"audio/mpeg", "audio/mp3"}:
        return "mp3"
    if mime_type == "audio/mp4":
        return "mp4"
    if mime_type == "audio/ogg":
        return "ogg"
    return "webm"


def _audio_response_requested(settings: Settings, request: ChatRequest) -> bool:
    if not settings.audio_response_enabled:
        return False
    return bool(request.controls.get("audio_response", True))


def _openai_message_content(request: ChatRequest, include_audio: bool = True) -> Any:
    if not include_audio or not request.audio:
        return request.message

    content: List[Dict[str, Any]] = []
    if request.message and request.message != "[audio input]":
        content.append({"type": "text", "text": request.message})
    content.append(
        {
            "type": "input_audio",
            "input_audio": {
                "data": request.audio.data,
                "format": _audio_format(request.audio.mime_type),
            },
        }
    )
    return content


def _openai_chat_body(settings: Settings, request: ChatRequest, include_audio: bool = True) -> Dict[str, Any]:
    body = {
        "model": settings.agent_model,
        "messages": [{"role": "user", "content": _openai_message_content(request, include_audio=include_audio)}],
        "stream": False,
        "temperature": _temperature_value(request),
    }
    if _audio_response_requested(settings, request):
        body["modalities"] = ["text", "audio"]
        body["audio"] = {"voice": settings.audio_response_voice, "format": settings.audio_response_format}
    return body


def _post_json(url: str, headers: Dict[str, str], body: Dict[str, Any], timeout: float) -> Any:
    request_body = json.dumps(body, ensure_ascii=False).encode("utf-8")
    http_request = urllib.request.Request(url, data=request_body, headers=headers, method="POST")
    with urllib.request.urlopen(http_request, timeout=timeout) as response:
        content_type = response.headers.get("content-type", "")
        raw = response.read(2_000_000).decode("utf-8", errors="replace")
        return json.loads(raw) if "application/json" in content_type else raw


def _extract_message(payload: Any) -> Dict[str, Any]:
    if not isinstance(payload, dict):
        return {}
    choices = payload.get("choices")
    if not isinstance(choices, list) or not choices:
        return {}
    first = choices[0]
    if not isinstance(first, dict):
        return {}
    message = first.get("message")
    return message if isinstance(message, dict) else {}


def _audio_mime_from_format(format_value: str) -> str:
    normalized = (format_value or "").strip().lower()
    if normalized in {"opus", "ogg"}:
        return "audio/ogg"
    if normalized == "wav":
        return "audio/wav"
    return "audio/mpeg"


def _extract_response_audio(payload: Any) -> Optional[AudioOutput]:
    message = _extract_message(payload)
    audio = message.get("audio")
    if not isinstance(audio, dict):
        return None
    data = audio.get("data") or audio.get("b64_json")
    if not isinstance(data, str) or not data.strip():
        return None
    mime_type = str(audio.get("mime_type") or audio.get("mimeType") or "").strip()
    if not mime_type:
        mime_type = _audio_mime_from_format(str(audio.get("format") or "wav"))
    transcript = str(audio.get("transcript") or "").strip()
    return AudioOutput(mime_type=mime_type, data=data.strip(), source="openclaw-chat", transcript=transcript)


def _tts_text_from_payload(payload: Any, answer: str) -> str:
    message = _extract_message(payload)
    content = message.get("content") if message else None
    if isinstance(content, str):
        marker = _extract_tts_text(content)
        if marker:
            return marker
    return _extract_tts_text(answer)


def _synthesize_openclaw_tts(settings: Settings, text: str) -> Tuple[Optional[AudioOutput], Optional[TraceEvent]]:
    if not settings.audio_response_enabled or not settings.tts_command or not text.strip():
        return None, None

    command = Path(settings.tts_command)
    if not command.exists() or not command.is_file():
        return None, TraceEvent(label="OpenClaw TTS", status="warn", detail="Configured TTS command was not found.")

    safe_text = text.strip()[: settings.tts_max_chars]
    extension = ".ogg" if settings.tts_output_format == "opus" else f".{settings.tts_output_format}"
    started = time.perf_counter()
    with tempfile.TemporaryDirectory(prefix="hermes-demo-ui-tts-") as tmp_dir:
        output_path = Path(tmp_dir) / f"response{extension}"
        completed = subprocess.run(
            [str(command), str(output_path), safe_text],
            capture_output=True,
            text=True,
            timeout=settings.tts_timeout_seconds,
            shell=False,
            env=os.environ.copy(),
            check=False,
        )
        elapsed_ms = int((time.perf_counter() - started) * 1000)
        if completed.returncode != 0:
            detail = (completed.stderr or completed.stdout or "TTS command failed.").strip()[-220:]
            return None, TraceEvent(label="OpenClaw TTS", status="warn", detail=detail, duration_ms=elapsed_ms)
        if not output_path.exists() or output_path.stat().st_size <= 0:
            return None, TraceEvent(label="OpenClaw TTS", status="warn", detail="TTS command produced no audio.", duration_ms=elapsed_ms)
        audio_bytes = output_path.read_bytes()
        if len(audio_bytes) > settings.max_audio_bytes:
            return None, TraceEvent(label="OpenClaw TTS", status="warn", detail="TTS audio exceeded size limit.", duration_ms=elapsed_ms)
        return (
            AudioOutput(
                mime_type=_audio_mime_from_format(settings.tts_output_format),
                data=base64.b64encode(audio_bytes).decode("ascii"),
                source="openclaw-tts",
                transcript=safe_text,
            ),
            TraceEvent(label="OpenClaw TTS", status="pass", detail="Synthesized agent TTS audio.", duration_ms=elapsed_ms),
        )


def _attach_audio_response(
    settings: Settings,
    request: ChatRequest,
    payload: Any,
    answer: str,
    trace: List[TraceEvent],
) -> Optional[AudioOutput]:
    if not _audio_response_requested(settings, request):
        return None
    audio = _extract_response_audio(payload)
    if audio:
        trace.append(TraceEvent(label="Agent audio", status="pass", detail="Gateway returned native response audio."))
        return audio
    tts_text = _tts_text_from_payload(payload, answer) or answer
    if settings.voice_friendly_text_enabled:
        tts_text = _voice_friendly_text(tts_text)
    audio, event = _synthesize_openclaw_tts(settings, tts_text)
    if event:
        trace.append(event)
    return audio


def _run_openai_chat_agent(settings: Settings, request: ChatRequest, session_id: str) -> ChatResponse:
    if not settings.agent_http_url:
        raise SecurityError("OPENCLAW_HTTP_URL is required for HTTP mode.")
    url = validate_agent_url(_chat_completions_url(settings.agent_http_url), settings.allow_remote_agent_http)
    started = time.perf_counter()
    headers = {"Accept": "application/json", "Content-Type": "application/json"}
    if settings.agent_http_api_key:
        headers["Authorization"] = f"Bearer {settings.agent_http_api_key}"

    body = _openai_chat_body(settings, request, include_audio=True)
    fallback_without_audio = False
    try:
        payload = _post_json(url, headers, body, settings.request_timeout_seconds)
    except urllib.error.HTTPError as exc:
        if request.audio and exc.code in {400, 415, 422}:
            fallback_without_audio = True
            try:
                payload = _post_json(
                    url,
                    headers,
                    _openai_chat_body(settings, request, include_audio=False),
                    settings.request_timeout_seconds,
                )
            except urllib.error.HTTPError as retry_exc:
                raise RuntimeError(f"Agent endpoint returned HTTP {retry_exc.code}.") from retry_exc
            except urllib.error.URLError as retry_exc:
                raise RuntimeError("Agent endpoint is unavailable.") from retry_exc
        else:
            raise RuntimeError(f"Agent endpoint returned HTTP {exc.code}.") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError("Agent endpoint is unavailable.") from exc

    elapsed_ms = int((time.perf_counter() - started) * 1000)
    usage = payload.get("usage", {}) if isinstance(payload, dict) else {}
    trace = [TraceEvent(label="Policy gate", status="pass", detail="Server-side URL policy accepted the configured endpoint.")]
    if request.audio:
        if fallback_without_audio:
            trace.append(
                TraceEvent(
                    label="Audio input",
                    status="warn",
                    detail="Gateway rejected audio content; retried with transcript/text payload.",
                    duration_ms=elapsed_ms,
                )
            )
        else:
            trace.append(
                TraceEvent(
                    label="Audio input",
                    status="pass",
                    detail=f"Sent {request.audio.mime_type} audio to chat completions.",
                    duration_ms=request.audio.duration_ms,
                )
            )
    trace.append(
        TraceEvent(
            label="OpenClaw Chat Completions",
            status="pass",
            detail=f"Model {settings.agent_model} returned a response.",
            duration_ms=elapsed_ms,
        )
    )
    answer = _normalize_answer(payload)
    answer = _apply_voice_friendly_answer(settings, answer, trace)
    audio = _attach_audio_response(settings, request, payload, answer, trace)
    return ChatResponse(
        session_id=session_id,
        mode="http",
        answer=answer,
        trace=trace,
        metrics={
            "latency_ms": elapsed_ms,
            "tokens": _metric_value(usage, "total_tokens", default="n/a"),
            "estimated_cost": "n/a",
            "safety": "checked",
        },
        audio=audio,
    )


def _json_payload_from_stdout(stdout: str) -> Any:
    cleaned = stdout.strip()
    if not cleaned:
        raise RuntimeError("OpenClaw helper returned no output.")
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start >= 0 and end > start:
            return json.loads(cleaned[start : end + 1])
        raise RuntimeError("OpenClaw helper returned non-JSON output.")


def _openclaw_helper_path(settings: Settings) -> Path:
    if not settings.openclaw_cli_helper:
        raise SecurityError("OPENCLAW_CLI_HELPER is required for OpenClaw CLI mode.")
    helper = Path(settings.openclaw_cli_helper)
    if not helper.is_absolute():
        raise SecurityError("OPENCLAW_CLI_HELPER must be an absolute path.")
    if not helper.exists() or not helper.is_file():
        raise SecurityError("OPENCLAW_CLI_HELPER was not found.")
    return helper


def _safe_openclaw_id(value: str, fallback: str) -> str:
    cleaned = (value or "").strip()
    if OPENCLAW_SESSION_KEY_RE.fullmatch(cleaned):
        return cleaned
    return fallback


def _openclaw_browser_session_id(settings: Settings) -> str:
    return _safe_openclaw_id(settings.openclaw_browser_session_id, "browser-demo")


def _openclaw_browser_session_key(settings: Settings, session_id: str) -> str:
    agent_id = _safe_openclaw_id(settings.openclaw_cli_agent_id, "hermes")
    return f"agent:{agent_id}:explicit:{session_id}"


def _openclaw_session_store_path(settings: Settings) -> Path:
    if settings.openclaw_session_store_path:
        return Path(settings.openclaw_session_store_path)
    state_dir = Path(os.getenv("OPENCLAW_STATE_DIR", str(Path.home() / ".openclaw")))
    return state_dir / "agents" / _safe_openclaw_id(settings.openclaw_cli_agent_id, "hermes") / "sessions" / "sessions.json"


def _openclaw_workspace_dir(settings: Settings) -> Path:
    if settings.openclaw_workspace_dir:
        return Path(settings.openclaw_workspace_dir)
    return Path.home() / ".openclaw" / "workspace-hermes"


def _tag_openclaw_browser_session(settings: Settings, session_id: str) -> Optional[TraceEvent]:
    if not settings.openclaw_browser_demo_enabled:
        return None
    browser_session_id = _openclaw_browser_session_id(settings)
    if session_id != browser_session_id:
        return None

    store_path = _openclaw_session_store_path(settings)
    if not store_path.exists():
        return TraceEvent(label="OpenClaw Chat", status="warn", detail="Session store was not found for Browser Demo.")

    session_key = _openclaw_browser_session_key(settings, browser_session_id)
    channel = (settings.openclaw_browser_channel or "webchat").strip().lower() or "webchat"
    target = settings.openclaw_browser_target.strip() or browser_session_id
    account_id = settings.openclaw_browser_account_id.strip() or browser_session_id
    display_name = settings.openclaw_browser_display_name.strip() or "Browser Demo"

    try:
        with _file_lock(store_path.with_suffix(".lock")):
            with store_path.open("r", encoding="utf-8") as store_file:
                store = json.load(store_file)
            if not isinstance(store, dict):
                return TraceEvent(label="OpenClaw Chat", status="warn", detail="Session store format was not recognized.")
            entry = store.get(session_key)
            if not isinstance(entry, dict):
                return TraceEvent(label="OpenClaw Chat", status="warn", detail="Browser Demo session was not present in the store.")

            next_entry = {
                **entry,
                "displayName": display_name,
                "chatType": "direct",
                "channel": channel,
                "origin": {
                    "label": display_name,
                    "provider": channel,
                    "surface": channel,
                    "chatType": "direct",
                    "from": target,
                    "to": target,
                    "accountId": account_id,
                },
                "deliveryContext": {
                    "channel": channel,
                    "to": target,
                    "accountId": account_id,
                },
                "lastChannel": channel,
                "lastTo": target,
                "lastAccountId": account_id,
            }
            store[session_key] = next_entry
            tmp_path = store_path.with_name(f".{store_path.name}.tmp-{os.getpid()}")
            with tmp_path.open("w", encoding="utf-8") as tmp_file:
                json.dump(store, tmp_file, ensure_ascii=False, indent=2)
                tmp_file.write("\n")
            os.replace(tmp_path, store_path)
    except OSError as exc:
        return TraceEvent(label="OpenClaw Chat", status="warn", detail=f"Could not tag Browser Demo session: {exc.__class__.__name__}.")
    except json.JSONDecodeError:
        return TraceEvent(label="OpenClaw Chat", status="warn", detail="Session store JSON could not be decoded.")

    return TraceEvent(label="OpenClaw Chat", status="pass", detail="Browser Demo conversation was registered for the Control UI.")


def _plain_search_text(text: str) -> str:
    normalized = unicodedata.normalize("NFKD", text or "")
    return "".join(char for char in normalized if not unicodedata.combining(char)).lower()


def _is_memory_ideas_question(text: str) -> bool:
    plain = _plain_search_text(text)
    if "ideia" not in plain:
        return False
    return any(marker in plain for marker in ("guardad", "memoria", "registr", "salv"))


def _memory_ideas_section(memory_text: str) -> str:
    headings = list(re.finditer(r"^##\s+(.+?)\s*$", memory_text, flags=re.MULTILINE))
    preferred = {"ideias de projetos", "ideias de projeto"}
    fallback = {"ideias de negocio", "ideias de negocios"}

    for wanted in (preferred, fallback):
        for index, match in enumerate(headings):
            heading = _plain_search_text(match.group(1)).strip()
            if heading not in wanted:
                continue
            end = headings[index + 1].start() if index + 1 < len(headings) else len(memory_text)
            body = memory_text[match.end() : end].strip()
            if body:
                return body
    return ""


def _canonical_memory_ideas_answer(settings: Settings, text: str) -> str:
    if not _is_memory_ideas_question(text):
        return ""

    memory_path = _openclaw_workspace_dir(settings) / "MEMORY.md"
    try:
        memory_text = memory_path.read_text(encoding="utf-8")
    except OSError:
        return ""

    section = _memory_ideas_section(memory_text)
    if not section:
        return ""

    top_level_items = len(re.findall(r"(?m)^-\s+\*\*", section))
    count_label = "duas " if top_level_items == 2 else ""
    return f"Essas são as {count_label}ideias que constam nos seus registros de memória até o momento.\n\n{section}"


def _run_openclaw_helper(
    settings: Settings,
    action: str,
    args: List[str],
    input_text: Optional[str],
    timeout: float,
) -> subprocess.CompletedProcess[str]:
    if action not in {"agent", "transcribe"}:
        raise SecurityError("Unsupported OpenClaw helper action.")
    helper = _openclaw_helper_path(settings)
    if settings.openclaw_cli_use_sudo:
        command = ["/usr/bin/sudo", "-n", "-u", "opc", str(helper), action, *args]
    else:
        command = [str(helper), action, *args]
    completed = subprocess.run(
        command,
        input=input_text,
        capture_output=True,
        text=True,
        timeout=timeout,
        shell=False,
        env={"PATH": "/home/opc/.npm-global/bin:/usr/local/bin:/usr/bin:/bin", "HOME": "/home/opc"},
        check=False,
    )
    if completed.returncode != 0:
        detail = (completed.stderr or completed.stdout or "OpenClaw helper failed.").strip()[-600:]
        raise RuntimeError(f"OpenClaw helper failed: {redact_sensitive(detail)}")
    return completed


def _extract_transcription_text(payload: Any) -> str:
    if isinstance(payload, str):
        return payload.strip()
    if not isinstance(payload, dict):
        return ""

    for key in ("text", "transcript", "transcription"):
        value = payload.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()

    outputs = payload.get("outputs")
    if isinstance(outputs, list):
        for output in outputs:
            if not isinstance(output, dict):
                continue
            for key in ("text", "transcript", "content"):
                value = output.get(key)
                if isinstance(value, str) and value.strip():
                    return value.strip()

    result = payload.get("result")
    if isinstance(result, dict):
        return _extract_transcription_text(result)
    return ""


def _audio_temp_suffix(mime_type: str) -> str:
    format_value = _audio_format(mime_type)
    return ".ogg" if format_value == "ogg" else f".{format_value}"


def _write_audio_temp_file(request: ChatRequest) -> Path:
    if not request.audio:
        raise RuntimeError("Audio input is required.")
    try:
        audio_bytes = base64.b64decode(request.audio.data, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise RuntimeError("Audio payload is invalid.") from exc

    with tempfile.NamedTemporaryFile(
        prefix="hermes-demo-ui-audio-",
        suffix=_audio_temp_suffix(request.audio.mime_type),
        delete=False,
    ) as temp_file:
        temp_file.write(audio_bytes)
        temp_path = Path(temp_file.name)
    os.chmod(temp_path, 0o644)
    return temp_path


def _transcribe_with_openclaw(settings: Settings, request: ChatRequest) -> Tuple[str, TraceEvent]:
    temp_path = _write_audio_temp_file(request)
    started = time.perf_counter()
    try:
        completed = _run_openclaw_helper(
            settings,
            "transcribe",
            [str(temp_path)],
            input_text=None,
            timeout=settings.openclaw_stt_timeout_seconds,
        )
        elapsed_ms = int((time.perf_counter() - started) * 1000)
        payload = _json_payload_from_stdout(completed.stdout)
        transcript = _extract_transcription_text(payload)
        if not transcript:
            raise RuntimeError("OpenClaw STT returned no transcription.")
        return (
            transcript,
            TraceEvent(
                label="OpenClaw STT",
                status="pass",
                detail="Audio was transcribed through the configured OpenClaw provider.",
                duration_ms=elapsed_ms,
            ),
        )
    finally:
        try:
            temp_path.unlink(missing_ok=True)
        except OSError:
            pass


def _openclaw_text_value(container: Dict[str, Any], *keys: str) -> str:
    for key in keys:
        value = container.get(key)
        if isinstance(value, str) and value.strip():
            return _strip_tts_markup(value)
    return ""


def _is_openclaw_tool_artifact_text(text: str) -> bool:
    stripped = text.strip()
    if not stripped:
        return True

    try:
        parsed = json.loads(stripped)
    except json.JSONDecodeError:
        parsed = None

    if isinstance(parsed, dict):
        keys = set(parsed)
        if "output" in keys and keys.intersection(OPENCLAW_TOOL_ARTIFACT_KEYS - {"output"}):
            return True

    lines = [line.strip() for line in stripped.splitlines() if line.strip()]
    if lines and all(re.fullmatch(r"[A-Z_]+\.md", line) for line in lines[:8]):
        return True

    if OPENCLAW_INTERNAL_TEXT_RE.search(stripped) and "\n" in stripped:
        return True

    return False


def _openclaw_payload_text(item: Dict[str, Any]) -> str:
    direct = _openclaw_text_value(item, "answer", "response", "text", "content", "message", "output")
    if direct:
        return direct

    message = item.get("message")
    if isinstance(message, dict):
        return _openclaw_text_value(message, "answer", "response", "text", "content", "output")
    return ""


def _openclaw_payload_is_tool_artifact(item: Dict[str, Any], text: str) -> bool:
    marker_values = []
    for key in ("type", "kind", "role", "source", "name", "label"):
        value = item.get(key)
        if isinstance(value, str):
            marker_values.append(value.lower())
    marker = " ".join(marker_values)
    if "tool" in marker or "exec" in marker:
        return True
    return _is_openclaw_tool_artifact_text(text)


def _extract_openclaw_agent_answer(payload: Any) -> str:
    if isinstance(payload, dict):
        result = payload.get("result")
        if isinstance(result, dict):
            meta = result.get("meta")
            if isinstance(meta, dict):
                answer = _openclaw_text_value(meta, "finalAssistantVisibleText", "finalAssistantRawText")
                if answer and not _is_openclaw_tool_artifact_text(answer):
                    return answer

            answer = _openclaw_text_value(
                result,
                "finalAssistantVisibleText",
                "finalAssistantRawText",
                "answer",
                "response",
                "text",
                "content",
                "message",
            )
            if answer and not _is_openclaw_tool_artifact_text(answer):
                return answer

            payloads = result.get("payloads")
            if isinstance(payloads, list):
                for item in reversed(payloads):
                    if not isinstance(item, dict):
                        continue
                    answer = _openclaw_payload_text(item)
                    if answer and not _openclaw_payload_is_tool_artifact(item, answer):
                        return answer
        for key in ("answer", "content", "message", "output", "response", "text"):
            value = payload.get(key)
            if isinstance(value, str) and value.strip():
                answer = _strip_tts_markup(value)
                if not _is_openclaw_tool_artifact_text(answer):
                    return answer
    return _normalize_answer(payload)


def _openclaw_agent_usage(payload: Any) -> Any:
    if not isinstance(payload, dict):
        return "n/a"
    result = payload.get("result")
    if not isinstance(result, dict):
        return "n/a"
    meta = result.get("meta")
    if not isinstance(meta, dict):
        return "n/a"
    agent_meta = meta.get("agentMeta")
    if isinstance(agent_meta, dict):
        usage = agent_meta.get("lastCallUsage")
        if isinstance(usage, dict):
            return usage.get("total") or usage.get("total_tokens") or "n/a"
    usage = meta.get("usage")
    if isinstance(usage, dict):
        return usage.get("total") or usage.get("total_tokens") or "n/a"
    return "n/a"


def _agent_message_from_request(settings: Settings, request: ChatRequest, trace: List[TraceEvent]) -> str:
    message = request.message.strip()
    if request.audio:
        transcript, event = _transcribe_with_openclaw(settings, request)
        trace.append(event)
        browser_transcript = request.audio.transcript.strip()
        if not message or message == "[audio input]" or (browser_transcript and message == browser_transcript):
            message = transcript
        else:
            message = f"{message}\n\nAudio transcription: {transcript}"
    return message


def _run_openclaw_cli_agent(settings: Settings, request: ChatRequest, session_id: str) -> ChatResponse:
    trace = [
        TraceEvent(
            label="Policy gate",
            status="pass",
            detail="OpenClaw helper policy accepted a limited local subcommand.",
        )
    ]
    started = time.perf_counter()
    message = _agent_message_from_request(settings, request, trace)

    transcribed_guardrail = evaluate_guardrails(settings, "input", message)
    if transcribed_guardrail.active:
        trace.append(transcribed_guardrail.to_trace_event())
    if not transcribed_guardrail.allowed:
        elapsed_ms = int((time.perf_counter() - started) * 1000)
        return ChatResponse(
            session_id=session_id,
            mode="openclaw-cli",
            answer=BLOCKED_MESSAGE,
            trace=trace,
            metrics={"latency_ms": elapsed_ms, "tokens": "n/a", "estimated_cost": "n/a", "safety": "blocked"},
        )

    agent_started = time.perf_counter()
    completed = _run_openclaw_helper(
        settings,
        "agent",
        [settings.openclaw_cli_agent_id, session_id],
        input_text=message,
        timeout=settings.openclaw_cli_timeout_seconds,
    )
    agent_elapsed_ms = int((time.perf_counter() - agent_started) * 1000)
    payload = _json_payload_from_stdout(completed.stdout)
    answer = _extract_openclaw_agent_answer(payload)
    trace.append(
        TraceEvent(
            label="OpenClaw Agent",
            status="pass",
            detail=f"Agent {settings.openclaw_cli_agent_id} executed session {session_id}.",
            duration_ms=agent_elapsed_ms,
        )
    )
    canonical_memory_answer = _canonical_memory_ideas_answer(settings, message)
    if canonical_memory_answer:
        answer = canonical_memory_answer
        trace.append(
            TraceEvent(
                label="Memory answer",
                status="pass",
                detail="Used the canonical MEMORY.md ideas section for this memory lookup.",
            )
        )
    answer = _apply_voice_friendly_answer(settings, answer, trace)
    chat_event = _tag_openclaw_browser_session(settings, session_id)
    if chat_event:
        trace.append(chat_event)
    audio = _attach_audio_response(settings, request, payload, answer, trace)
    elapsed_ms = int((time.perf_counter() - started) * 1000)
    return ChatResponse(
        session_id=session_id,
        mode="openclaw-cli",
        answer=answer,
        trace=trace,
        metrics={
            "latency_ms": elapsed_ms,
            "tokens": _openclaw_agent_usage(payload),
            "estimated_cost": "n/a",
            "safety": "checked",
        },
        audio=audio,
    )


def _run_command_agent(settings: Settings, request: ChatRequest, session_id: str) -> ChatResponse:
    if not settings.enable_agent_command:
        raise SecurityError("Command mode requires OPENCLAW_ENABLE_COMMAND=true.")
    if not settings.agent_command:
        raise SecurityError("OPENCLAW_COMMAND is required for command mode.")

    args = shlex.split(settings.agent_command)
    if not args:
        raise SecurityError("OPENCLAW_COMMAND is empty.")

    payload = {
        "message": request.message,
        "session_id": session_id,
        "scenario_id": request.scenario_id,
        "controls": request.controls,
    }
    started = time.perf_counter()

    completed = subprocess.run(
        args,
        input=json.dumps(payload, ensure_ascii=False),
        capture_output=True,
        text=True,
        timeout=settings.request_timeout_seconds,
        shell=False,
        env=_command_env(settings),
        check=False,
    )
    elapsed_ms = int((time.perf_counter() - started) * 1000)
    if completed.returncode != 0:
        detail = completed.stderr.strip()[-500:] or "Command exited with a non-zero status."
        raise RuntimeError(f"Agent command failed: {detail}")

    output = completed.stdout.strip()
    try:
        payload_out: Any = json.loads(output)
    except json.JSONDecodeError:
        payload_out = output

    trace = [
        TraceEvent(label="Policy gate", status="pass", detail="Command mode was explicitly enabled."),
        TraceEvent(label="Local command", status="pass", detail="Agent command completed without shell interpolation.", duration_ms=elapsed_ms),
    ]
    answer = _apply_voice_friendly_answer(settings, _normalize_answer(payload_out), trace)
    return ChatResponse(
        session_id=session_id,
        mode="command",
        answer=answer,
        trace=trace,
        metrics={"latency_ms": elapsed_ms, "tokens": "n/a", "estimated_cost": "n/a", "safety": "local"},
    )


def run_agent(settings: Settings, request: ChatRequest) -> ChatResponse:
    default_prefix = "ui" if settings.agent_mode == "http" and settings.agent_http_format == "openclaw_cli" else "demo"
    if settings.agent_mode == "http" and settings.agent_http_format == "openclaw_cli" and settings.openclaw_browser_demo_enabled:
        default_session_id = _openclaw_browser_session_id(settings)
    else:
        default_session_id = f"{default_prefix}-{uuid.uuid4().hex[:12]}"
    session_id = request.session_id or default_session_id
    started = time.perf_counter()

    input_guardrail = evaluate_guardrails(settings, "input", request.message)
    if not input_guardrail.allowed:
        elapsed_ms = int((time.perf_counter() - started) * 1000)
        return ChatResponse(
            session_id=session_id,
            mode=settings.agent_mode,
            answer=BLOCKED_MESSAGE,
            trace=[input_guardrail.to_trace_event()],
            metrics={
                "latency_ms": elapsed_ms,
                "tokens": "n/a",
                "estimated_cost": "n/a",
                "safety": "blocked",
            },
        )

    if settings.agent_mode == "http":
        if settings.agent_http_format == "openclaw_cli":
            response = _run_openclaw_cli_agent(settings, request, session_id)
        elif settings.agent_http_format == "openai_chat":
            response = _run_openai_chat_agent(settings, request, session_id)
        else:
            response = _run_http_agent(settings, request, session_id)
    elif settings.agent_mode == "command":
        response = _run_command_agent(settings, request, session_id)
    else:
        elapsed_ms = int((time.perf_counter() - started) * 1000)
        trace = [
            TraceEvent(label="Policy gate", status="pass", detail="Demo mock mode avoids external calls."),
            TraceEvent(label="Response composer", status="pass", detail="Generated a deterministic demo response.", duration_ms=elapsed_ms),
        ]
        response = ChatResponse(
            session_id=session_id,
            mode="mock",
            answer=_apply_voice_friendly_answer(settings, _mock_answer(request), trace),
            trace=trace,
            metrics={"latency_ms": elapsed_ms, "tokens": 0, "estimated_cost": 0, "safety": "demo"},
        )

    return _apply_output_guardrails(settings, response, input_guardrail)


def _apply_output_guardrails(
    settings: Settings,
    response: ChatResponse,
    input_guardrail: Any,
) -> ChatResponse:
    trace = list(response.trace)
    if input_guardrail.active:
        trace.insert(0, input_guardrail.to_trace_event())

    output_guardrail = evaluate_guardrails(settings, "output", response.answer)
    if output_guardrail.active:
        trace.append(output_guardrail.to_trace_event())

    metrics = dict(response.metrics)
    if output_guardrail.active:
        metrics["safety"] = "blocked" if not output_guardrail.allowed else f"oci-guardrails-{output_guardrail.action}"
    elif input_guardrail.active:
        metrics["safety"] = f"oci-guardrails-{input_guardrail.action}"

    if not output_guardrail.allowed:
        return ChatResponse(
            session_id=response.session_id,
            mode=response.mode,
            answer=BLOCKED_MESSAGE,
            trace=trace,
            metrics=metrics,
        )

    return ChatResponse(
        session_id=response.session_id,
        mode=response.mode,
        answer=response.answer,
        trace=trace,
        metrics=metrics,
        audio=response.audio,
    )
