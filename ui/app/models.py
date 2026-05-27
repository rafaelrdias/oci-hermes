from __future__ import annotations

import base64
import binascii
from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List, Optional

from .config import settings
from .security import is_valid_session_id


ALLOWED_AUDIO_MIME_TYPES = {
    "audio/webm",
    "audio/mp4",
    "audio/mpeg",
    "audio/mp3",
    "audio/wav",
    "audio/x-wav",
    "audio/ogg",
}


@dataclass(frozen=True)
class AudioInput:
    mime_type: str
    data: str
    duration_ms: int = 0
    transcript: str = ""

    @classmethod
    def from_payload(cls, payload: Any) -> Optional["AudioInput"]:
        if payload in (None, ""):
            return None
        if not settings.audio_input_enabled:
            raise ValueError("Audio input is disabled.")
        if not isinstance(payload, dict):
            raise ValueError("Audio payload must be an object.")

        mime_type = str(payload.get("mime_type") or payload.get("mimeType") or "").split(";", 1)[0].strip().lower()
        if mime_type not in ALLOWED_AUDIO_MIME_TYPES:
            raise ValueError("Unsupported audio format.")

        data = str(payload.get("data") or "").strip()
        if "," in data and data.lower().startswith("data:"):
            data = data.split(",", 1)[1].strip()
        if not data:
            raise ValueError("Audio data is required.")
        if len(data) > int(settings.max_audio_bytes * 1.45) + 128:
            raise ValueError("Audio payload is too large.")

        try:
            audio_bytes = base64.b64decode(data, validate=True)
        except (binascii.Error, ValueError) as exc:
            raise ValueError("Audio data must be valid base64.") from exc
        if len(audio_bytes) > settings.max_audio_bytes:
            raise ValueError("Audio payload is too large.")

        raw_duration = payload.get("duration_ms") or payload.get("durationMs") or 0
        try:
            duration_ms = int(raw_duration)
        except (TypeError, ValueError):
            duration_ms = 0
        duration_ms = max(0, min(duration_ms, 600_000))

        transcript = str(payload.get("transcript") or "").strip()
        if len(transcript) > settings.max_message_chars:
            transcript = transcript[: settings.max_message_chars]

        return cls(mime_type=mime_type, data=data, duration_ms=duration_ms, transcript=transcript)


@dataclass(frozen=True)
class ChatRequest:
    message: str
    session_id: Optional[str] = None
    scenario_id: Optional[str] = None
    controls: Dict[str, Any] = field(default_factory=dict)
    audio: Optional[AudioInput] = None

    @classmethod
    def from_dict(cls, payload: Dict[str, Any]) -> "ChatRequest":
        audio = AudioInput.from_payload(payload.get("audio"))
        message = str(payload.get("message", "")).strip()
        if not message and audio and audio.transcript:
            message = audio.transcript
        if not message and audio:
            message = "[audio input]"
        if not message:
            raise ValueError("Message or audio is required.")
        if len(message) > settings.max_message_chars:
            raise ValueError(f"Message exceeds {settings.max_message_chars} characters.")

        session_id = payload.get("session_id")
        if session_id is not None:
            session_id = str(session_id)
        if not is_valid_session_id(session_id):
            raise ValueError("Invalid session id.")

        scenario_id = payload.get("scenario_id")
        if scenario_id is not None:
            scenario_id = str(scenario_id)[:80]

        controls = payload.get("controls")
        if not isinstance(controls, dict):
            controls = {}

        return cls(message=message, session_id=session_id, scenario_id=scenario_id, controls=controls, audio=audio)


@dataclass(frozen=True)
class TraceEvent:
    label: str
    status: str
    detail: str
    duration_ms: int = 0

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class AudioOutput:
    mime_type: str
    data: str
    source: str = "openclaw"
    transcript: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class ChatResponse:
    session_id: str
    mode: str
    answer: str
    trace: List[TraceEvent]
    metrics: Dict[str, Any]
    audio: Optional[AudioOutput] = None

    def to_dict(self) -> Dict[str, Any]:
        data = asdict(self)
        data["trace"] = [event.to_dict() for event in self.trace]
        data["audio"] = self.audio.to_dict() if self.audio else None
        return data


@dataclass(frozen=True)
class PublicConfig:
    app_name: str
    mode: str
    agent_model: str
    agent_display_name: str
    browser_session_id: str
    browser_display_name: str
    agent_http_format: str
    agent_configured: bool
    command_enabled: bool
    guardrails_enabled: bool
    guardrails_mode: str
    guardrails_stages: List[str]
    max_message_chars: int
    audio_input_enabled: bool
    audio_response_enabled: bool
    max_audio_bytes: int
    rate_limit_per_minute: int
    public_base_url: str

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)
