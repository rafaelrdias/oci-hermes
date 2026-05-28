from __future__ import annotations

from dataclasses import dataclass
import json
import os
from pathlib import Path
from typing import Any


DEFAULT_MODEL_ALIAS = "oci-grok41r-web"
DEFAULT_REGION = "us-chicago-1"
DEFAULT_SSH_ALIAS = "hermes-oci"
DEFAULT_WORKDIR = "~/hermes-tasks"
DEFAULT_TIMEOUT_SECONDS = 120


def hermes_home() -> Path:
    return Path(os.getenv("HERMES_HOME", str(Path.home() / ".hermes"))).expanduser()


def config_path() -> Path:
    return hermes_home() / "hermes.json"


def history_path() -> Path:
    return hermes_home() / "history.jsonl"


def log_path() -> Path:
    return hermes_home() / "logs" / "hermes.log"


def default_config() -> dict[str, Any]:
    return {
        "version": 1,
        "model_alias": DEFAULT_MODEL_ALIAS,
        "models": {
            "oci-grok41r-web": {
                "provider": "oci-openai-compatible",
                "model": "xai.grok-4-1-fast-reasoning",
                "temperature": 0.2,
            },
            "oci-gptoss": {
                "provider": "oci-openai-compatible",
                "model": "openai.gpt-oss-120b",
                "temperature": 0.2,
            },
        },
        "oci": {
            "ssh_alias": DEFAULT_SSH_ALIAS,
            "workdir": DEFAULT_WORKDIR,
            "timeout_seconds": DEFAULT_TIMEOUT_SECONDS,
        },
        "templates": {
            "identity": "config/hermes/identity.md",
            "guidelines": "config/hermes/guidelines.md",
        },
        "history": {
            "path": str(history_path()),
        },
        "logs": {
            "path": str(log_path()),
        },
    }


@dataclass(frozen=True)
class RuntimeConfig:
    path: Path
    data: dict[str, Any]

    @property
    def model_alias(self) -> str:
        alias = str(self.data.get("model_alias") or DEFAULT_MODEL_ALIAS).strip()
        return alias or DEFAULT_MODEL_ALIAS

    @property
    def model_config(self) -> dict[str, Any]:
        models = self.data.get("models")
        if not isinstance(models, dict):
            raise ValueError("models must be an object")
        selected = models.get(self.model_alias)
        if not isinstance(selected, dict):
            raise ValueError(f"model alias not found: {self.model_alias}")
        return selected

    @property
    def oci_config(self) -> dict[str, Any]:
        oci = self.data.get("oci")
        if not isinstance(oci, dict):
            return {}
        return oci

    @property
    def ssh_alias(self) -> str:
        value = os.getenv("HERMES_OCI_SSH_ALIAS") or self.oci_config.get("ssh_alias") or DEFAULT_SSH_ALIAS
        return str(value).strip() or DEFAULT_SSH_ALIAS

    @property
    def workdir(self) -> str:
        value = os.getenv("HERMES_OCI_WORKDIR") or self.oci_config.get("workdir") or DEFAULT_WORKDIR
        return str(value).strip() or DEFAULT_WORKDIR

    @property
    def timeout_seconds(self) -> int:
        raw = self.oci_config.get("timeout_seconds", DEFAULT_TIMEOUT_SECONDS)
        try:
            value = int(raw)
        except (TypeError, ValueError):
            value = DEFAULT_TIMEOUT_SECONDS
        return max(1, min(value, 3600))


def ensure_state() -> None:
    hermes_home().mkdir(parents=True, exist_ok=True)
    log_path().parent.mkdir(parents=True, exist_ok=True)
    history_path().touch(exist_ok=True)


def initialize(overwrite: bool = False) -> Path:
    ensure_state()
    path = config_path()
    if path.exists() and not overwrite:
        return path
    path.write_text(json.dumps(default_config(), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    path.chmod(0o600)
    return path


def load_config(require_exists: bool = True) -> RuntimeConfig:
    path = config_path()
    if not path.exists():
        if require_exists:
            raise FileNotFoundError(f"Hermes config not found: {path}")
        initialize(overwrite=False)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValueError(f"invalid JSON in {path}: {exc}") from exc
    if not isinstance(data, dict):
        raise ValueError(f"config root must be an object: {path}")
    return RuntimeConfig(path=path, data=data)


def validate_environment() -> list[str]:
    issues: list[str] = []
    if not os.getenv("OCI_RESPONSES_API_KEY"):
        issues.append("OCI_RESPONSES_API_KEY is not set")
    if not os.getenv("OCI_RESPONSES_REGION") and not os.getenv("OPENAI_BASE_URL"):
        issues.append("set OCI_RESPONSES_REGION or OPENAI_BASE_URL")
    return issues


def append_history(record: dict[str, Any]) -> None:
    ensure_state()
    with history_path().open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n")


def append_log(message: str) -> None:
    ensure_state()
    with log_path().open("a", encoding="utf-8") as handle:
        handle.write(message.rstrip() + "\n")
