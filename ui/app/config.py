from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Optional, Tuple


def _bool_from_env(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def _int_from_env(name: str, default: int, minimum: int, maximum: int) -> int:
    raw = os.getenv(name)
    if raw is None:
        return default
    try:
        value = int(raw)
    except ValueError:
        return default
    return max(minimum, min(maximum, value))


def _float_from_env(name: str, default: float, minimum: float, maximum: float) -> float:
    raw = os.getenv(name)
    if raw is None:
        return default
    try:
        value = float(raw)
    except ValueError:
        return default
    return max(minimum, min(maximum, value))


def _list_from_env(name: str, default: Iterable[str] = ()) -> Tuple[str, ...]:
    raw = os.getenv(name)
    if raw is None:
        return tuple(default)
    return tuple(item.strip() for item in raw.split(",") if item.strip())


@dataclass(frozen=True)
class Settings:
    app_name: str
    public_base_url: str
    agent_mode: str
    agent_http_url: Optional[str]
    agent_http_api_key: Optional[str]
    agent_http_format: str
    agent_model: str
    allow_remote_agent_http: bool
    agent_command: Optional[str]
    enable_agent_command: bool
    command_env_allowlist: Tuple[str, ...]
    request_timeout_seconds: float
    max_message_chars: int
    rate_limit_per_minute: int
    allowed_origins: Tuple[str, ...]
    log_sensitive_values: bool
    agent_display_name: str = "Hermes"
    oci_guardrails_enabled: bool = False
    oci_guardrails_mode: str = "block"
    oci_guardrails_stages: Tuple[str, ...] = ("input", "output")
    oci_guardrails_auth: str = "instance_principal"
    oci_guardrails_compartment_ocid: Optional[str] = None
    oci_guardrails_region: Optional[str] = None
    oci_guardrails_service_endpoint: Optional[str] = None
    oci_guardrails_language_code: str = "pt-BR"
    oci_guardrails_fail_closed: bool = True
    oci_guardrails_timeout_seconds: float = 20.0
    oci_guardrails_enable_content_moderation: bool = True
    oci_guardrails_content_categories: Tuple[str, ...] = ("OVERALL", "BLOCKLIST")
    oci_guardrails_enable_prompt_injection: bool = True
    oci_guardrails_enable_pii: bool = False
    oci_guardrails_pii_types: Tuple[str, ...] = ("PERSON", "EMAIL", "TELEPHONE_NUMBER")
    oci_guardrails_score_threshold: float = 1.0
    oci_guardrails_pii_score_threshold: float = 0.9
    audio_input_enabled: bool = True
    max_audio_bytes: int = 5_000_000
    audio_response_enabled: bool = True
    audio_response_format: str = "wav"
    audio_response_voice: str = "alloy"
    openclaw_cli_helper: Optional[str] = None
    openclaw_cli_agent_id: str = "hermes"
    openclaw_cli_use_sudo: bool = True
    openclaw_cli_timeout_seconds: float = 180.0
    openclaw_stt_timeout_seconds: float = 120.0
    openclaw_browser_demo_enabled: bool = True
    openclaw_browser_session_id: str = "browser-demo"
    openclaw_browser_display_name: str = "Browser Demo"
    openclaw_browser_channel: str = "webchat"
    openclaw_browser_target: str = "browser-demo"
    openclaw_browser_account_id: str = "browser-demo"
    openclaw_session_store_path: Optional[str] = None
    openclaw_workspace_dir: Optional[str] = None
    tts_command: Optional[str] = None
    tts_output_format: str = "opus"
    tts_timeout_seconds: float = 120.0
    tts_max_chars: int = 4000
    voice_friendly_text_enabled: bool = True
    auth_enabled: bool = True
    auth_db_path: str = ""
    auth_session_secret: str = ""
    auth_session_hours: int = 12
    auth_cookie_name: str = "hermes_ui_session"
    auth_bootstrap_admin_email: str = ""
    auth_bootstrap_admin_password: Optional[str] = None
    auth_bootstrap_admin_password_hash: Optional[str] = None
    auth_password_min_length: int = 10
    smtp_host: Optional[str] = None
    smtp_port: int = 587
    smtp_username: Optional[str] = None
    smtp_password: Optional[str] = None
    smtp_from: str = ""
    smtp_use_starttls: bool = True
    smtp_use_ssl: bool = False
    smtp_timeout_seconds: float = 10.0

    @classmethod
    def from_env(cls) -> "Settings":
        mode = os.getenv("OPENCLAW_AGENT_MODE", "mock").strip().lower()
        if mode not in {"mock", "http", "command"}:
            mode = "mock"

        guardrails_mode = os.getenv("OCI_GUARDRAILS_MODE", "block").strip().lower()
        if guardrails_mode not in {"block", "monitor"}:
            guardrails_mode = "block"

        guardrails_auth = os.getenv("OCI_GUARDRAILS_AUTH", "instance_principal").strip().lower()
        if guardrails_auth not in {"instance_principal", "config_file"}:
            guardrails_auth = "instance_principal"

        guardrails_stages = _list_from_env("OCI_GUARDRAILS_STAGES", ("input", "output"))
        guardrails_stages = tuple(stage for stage in guardrails_stages if stage in {"input", "output"})
        if not guardrails_stages:
            guardrails_stages = ("input", "output")

        http_format = os.getenv("OPENCLAW_HTTP_FORMAT", "generic").strip().lower()
        if http_format not in {"generic", "openai_chat", "openclaw_cli"}:
            http_format = "generic"

        audio_response_format = os.getenv("OPENCLAW_AUDIO_RESPONSE_FORMAT", "wav").strip().lower()
        if audio_response_format not in {"wav", "mp3"}:
            audio_response_format = "wav"

        tts_output_format = os.getenv("OPENCLAW_TTS_OUTPUT_FORMAT", "opus").strip().lower()
        if tts_output_format not in {"opus", "mp3", "wav"}:
            tts_output_format = "opus"

        return cls(
            app_name=os.getenv("APP_NAME", "Hermes Demo Console"),
            public_base_url=os.getenv("PUBLIC_BASE_URL", "http://127.0.0.1:8000"),
            agent_mode=mode,
            agent_http_url=os.getenv("OPENCLAW_HTTP_URL"),
            agent_http_api_key=os.getenv("OPENCLAW_HTTP_API_KEY"),
            agent_http_format=http_format,
            agent_model=os.getenv("OPENCLAW_MODEL", "openclaw/main"),
            allow_remote_agent_http=_bool_from_env("OPENCLAW_ALLOW_REMOTE_HTTP", False),
            agent_command=os.getenv("OPENCLAW_COMMAND"),
            enable_agent_command=_bool_from_env("OPENCLAW_ENABLE_COMMAND", False),
            command_env_allowlist=_list_from_env(
                "OPENCLAW_COMMAND_ENV_ALLOWLIST",
                (
                    "PATH",
                    "HOME",
                    "LANG",
                    "LC_ALL",
                    "OPENCLAW_API_KEY",
                    "OCI_CONFIG_FILE",
                    "OCI_PROFILE",
                ),
            ),
            request_timeout_seconds=_float_from_env("AGENT_TIMEOUT_SECONDS", 45.0, 1.0, 120.0),
            max_message_chars=_int_from_env("MAX_MESSAGE_CHARS", 4000, 256, 20000),
            rate_limit_per_minute=_int_from_env("RATE_LIMIT_PER_MINUTE", 30, 1, 300),
            allowed_origins=_list_from_env("ALLOWED_ORIGINS", ()),
            log_sensitive_values=_bool_from_env("LOG_SENSITIVE_VALUES", False),
            agent_display_name=os.getenv("OPENCLAW_AGENT_DISPLAY_NAME", "Hermes").strip() or "Hermes",
            oci_guardrails_enabled=_bool_from_env("OCI_GUARDRAILS_ENABLED", False),
            oci_guardrails_mode=guardrails_mode,
            oci_guardrails_stages=guardrails_stages,
            oci_guardrails_auth=guardrails_auth,
            oci_guardrails_compartment_ocid=os.getenv("OCI_GUARDRAILS_COMPARTMENT_OCID") or None,
            oci_guardrails_region=os.getenv("OCI_GUARDRAILS_REGION") or os.getenv("OCI_REGION") or None,
            oci_guardrails_service_endpoint=os.getenv("OCI_GUARDRAILS_SERVICE_ENDPOINT") or None,
            oci_guardrails_language_code=os.getenv("OCI_GUARDRAILS_LANGUAGE_CODE", "pt-BR").strip() or "pt-BR",
            oci_guardrails_fail_closed=_bool_from_env("OCI_GUARDRAILS_FAIL_CLOSED", True),
            oci_guardrails_timeout_seconds=_float_from_env("OCI_GUARDRAILS_TIMEOUT_SECONDS", 20.0, 1.0, 60.0),
            oci_guardrails_enable_content_moderation=_bool_from_env("OCI_GUARDRAILS_ENABLE_CONTENT_MODERATION", True),
            oci_guardrails_content_categories=_list_from_env(
                "OCI_GUARDRAILS_CONTENT_CATEGORIES",
                ("OVERALL", "BLOCKLIST"),
            ),
            oci_guardrails_enable_prompt_injection=_bool_from_env("OCI_GUARDRAILS_ENABLE_PROMPT_INJECTION", True),
            oci_guardrails_enable_pii=_bool_from_env("OCI_GUARDRAILS_ENABLE_PII", False),
            oci_guardrails_pii_types=_list_from_env(
                "OCI_GUARDRAILS_PII_TYPES",
                ("PERSON", "EMAIL", "TELEPHONE_NUMBER"),
            ),
            oci_guardrails_score_threshold=_float_from_env("OCI_GUARDRAILS_SCORE_THRESHOLD", 1.0, 0.0, 1.0),
            oci_guardrails_pii_score_threshold=_float_from_env("OCI_GUARDRAILS_PII_SCORE_THRESHOLD", 0.9, 0.0, 1.0),
            audio_input_enabled=_bool_from_env("AUDIO_INPUT_ENABLED", True),
            max_audio_bytes=_int_from_env("MAX_AUDIO_BYTES", 5_000_000, 128_000, 16_000_000),
            audio_response_enabled=_bool_from_env("OPENCLAW_AUDIO_RESPONSE_ENABLED", True),
            audio_response_format=audio_response_format,
            audio_response_voice=os.getenv("OPENCLAW_AUDIO_VOICE", "alloy").strip() or "alloy",
            openclaw_cli_helper=os.getenv("OPENCLAW_CLI_HELPER") or None,
            openclaw_cli_agent_id=os.getenv("OPENCLAW_CLI_AGENT_ID", "hermes").strip() or "hermes",
            openclaw_cli_use_sudo=_bool_from_env("OPENCLAW_CLI_USE_SUDO", True),
            openclaw_cli_timeout_seconds=_float_from_env("OPENCLAW_CLI_TIMEOUT_SECONDS", 180.0, 1.0, 300.0),
            openclaw_stt_timeout_seconds=_float_from_env("OPENCLAW_STT_TIMEOUT_SECONDS", 120.0, 1.0, 240.0),
            openclaw_browser_demo_enabled=_bool_from_env("OPENCLAW_BROWSER_DEMO_ENABLED", True),
            openclaw_browser_session_id=os.getenv("OPENCLAW_BROWSER_SESSION_ID", "browser-demo").strip() or "browser-demo",
            openclaw_browser_display_name=os.getenv("OPENCLAW_BROWSER_DISPLAY_NAME", "Browser Demo").strip() or "Browser Demo",
            openclaw_browser_channel=os.getenv("OPENCLAW_BROWSER_CHANNEL", "webchat").strip().lower() or "webchat",
            openclaw_browser_target=os.getenv("OPENCLAW_BROWSER_TARGET", "browser-demo").strip() or "browser-demo",
            openclaw_browser_account_id=os.getenv("OPENCLAW_BROWSER_ACCOUNT_ID", "browser-demo").strip() or "browser-demo",
            openclaw_session_store_path=os.getenv("OPENCLAW_SESSION_STORE_PATH") or None,
            openclaw_workspace_dir=os.getenv("OPENCLAW_WORKSPACE_DIR") or None,
            tts_command=os.getenv("OPENCLAW_TTS_COMMAND") or None,
            tts_output_format=tts_output_format,
            tts_timeout_seconds=_float_from_env("OPENCLAW_TTS_TIMEOUT_SECONDS", 120.0, 1.0, 180.0),
            tts_max_chars=_int_from_env("OPENCLAW_TTS_MAX_CHARS", 4000, 1, 12000),
            voice_friendly_text_enabled=_bool_from_env("VOICE_FRIENDLY_TEXT_ENABLED", True),
            auth_enabled=_bool_from_env("AUTH_ENABLED", True),
            auth_db_path=os.getenv("AUTH_DB_PATH") or str(Path.home() / ".openclaw" / "hermes-ui-auth.sqlite3"),
            auth_session_secret=os.getenv("AUTH_SESSION_SECRET", ""),
            auth_session_hours=_int_from_env("AUTH_SESSION_HOURS", 12, 1, 168),
            auth_cookie_name=os.getenv("AUTH_COOKIE_NAME", "hermes_ui_session").strip() or "hermes_ui_session",
            auth_bootstrap_admin_email=os.getenv("AUTH_BOOTSTRAP_ADMIN_EMAIL", "").strip().lower(),
            auth_bootstrap_admin_password=os.getenv("AUTH_BOOTSTRAP_ADMIN_PASSWORD") or None,
            auth_bootstrap_admin_password_hash=os.getenv("AUTH_BOOTSTRAP_ADMIN_PASSWORD_HASH") or None,
            auth_password_min_length=_int_from_env("AUTH_PASSWORD_MIN_LENGTH", 10, 10, 128),
            smtp_host=os.getenv("SMTP_HOST") or None,
            smtp_port=_int_from_env("SMTP_PORT", 587, 1, 65535),
            smtp_username=os.getenv("SMTP_USERNAME") or None,
            smtp_password=os.getenv("SMTP_PASSWORD") or None,
            smtp_from=os.getenv("SMTP_FROM", "").strip(),
            smtp_use_starttls=_bool_from_env("SMTP_USE_STARTTLS", True),
            smtp_use_ssl=_bool_from_env("SMTP_USE_SSL", False),
            smtp_timeout_seconds=_float_from_env("SMTP_TIMEOUT_SECONDS", 10.0, 1.0, 60.0),
        )


settings = Settings.from_env()
