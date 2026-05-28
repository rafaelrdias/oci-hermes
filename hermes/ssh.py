from __future__ import annotations

import re
import shlex
import subprocess
from dataclasses import dataclass


ALIAS_RE = re.compile(r"^[A-Za-z0-9_.:-]{1,80}$")


@dataclass(frozen=True)
class RemoteResult:
    returncode: int
    stdout: str
    stderr: str


def validate_alias(alias: str) -> str:
    cleaned = alias.strip()
    if not ALIAS_RE.fullmatch(cleaned):
        raise ValueError("SSH alias must contain only letters, digits, dots, underscores, colons, or hyphens")
    return cleaned


def remote_script(command: str, workdir: str) -> str:
    if not command.strip():
        raise ValueError("remote command is required")
    quoted_workdir = quote_remote_path(workdir)
    quoted_command = shlex.quote(command)
    return f"mkdir -p {quoted_workdir} && cd {quoted_workdir} && exec bash -lc {quoted_command}"


def quote_remote_path(workdir: str) -> str:
    cleaned = workdir.strip() or "~/hermes-tasks"
    if cleaned == "~":
        return "$HOME"
    if cleaned.startswith("~/"):
        suffix = cleaned[2:]
        return "$HOME/" + shlex.quote(suffix)
    return shlex.quote(cleaned)


def ssh_command(alias: str, command: str, workdir: str, timeout_seconds: int) -> list[str]:
    validated_alias = validate_alias(alias)
    timeout = str(max(1, min(int(timeout_seconds), 3600)))
    return [
        "ssh",
        "-o",
        "BatchMode=yes",
        "-o",
        "IdentitiesOnly=yes",
        "-o",
        "StrictHostKeyChecking=accept-new",
        "-o",
        f"ConnectTimeout={timeout}",
        validated_alias,
        remote_script(command, workdir),
    ]


def run(alias: str, command: str, workdir: str, timeout_seconds: int) -> RemoteResult:
    argv = ssh_command(alias, command, workdir, timeout_seconds)
    completed = subprocess.run(
        argv,
        check=False,
        capture_output=True,
        text=True,
        timeout=max(1, int(timeout_seconds)) + 10,
    )
    return RemoteResult(completed.returncode, completed.stdout, completed.stderr)
