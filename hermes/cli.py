from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from typing import Sequence

from . import __version__
from .config import (
    append_history,
    config_path,
    ensure_state,
    hermes_home,
    initialize,
    load_config,
    validate_environment,
)
from .llm import HermesApiError, ask, chat_completions_url
from .ssh import run as run_ssh


def _read_prompt(value: str | None, file_path: str | None) -> str:
    if file_path:
        return Path(file_path).expanduser().read_text(encoding="utf-8").strip()
    if value:
        return value.strip()
    if not sys.stdin.isatty():
        return sys.stdin.read().strip()
    raise SystemExit("message is required")


def cmd_init(args: argparse.Namespace) -> int:
    path = initialize(overwrite=args.force)
    print(f"Hermes config: {path}")
    print(f"Hermes state: {hermes_home()}")
    return 0


def cmd_config_validate(_args: argparse.Namespace) -> int:
    ensure_state()
    config = load_config(require_exists=True)
    issues = validate_environment()
    try:
        model_config = config.model_config
    except ValueError as exc:
        issues.append(str(exc))
        model_config = {}
    print(f"config: {config.path}")
    print(f"model_alias: {config.model_alias}")
    if model_config:
        print(f"model: {model_config.get('model', config.model_alias)}")
    print(f"endpoint: {chat_completions_url()}")
    if issues:
        for issue in issues:
            print(f"error: {issue}", file=sys.stderr)
        return 1
    print("valid")
    return 0


def cmd_chat(args: argparse.Namespace) -> int:
    config = load_config(require_exists=True)
    message = _read_prompt(args.message, args.file)
    try:
        answer = ask(config, message, system=args.system)
    except HermesApiError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    print(answer)
    return 0


def cmd_task(args: argparse.Namespace) -> int:
    config = load_config(require_exists=True)
    task = _read_prompt(args.prompt, args.file)
    system = args.system or "Voce e Hermes. Execute a tarefa de forma objetiva e responda em portugues do Brasil."
    try:
        answer = ask(config, task, system=system)
    except HermesApiError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    append_history({"type": "task", "task": task, "answer": answer})
    print(answer)
    return 0


def cmd_oci_exec(args: argparse.Namespace) -> int:
    config = load_config(require_exists=False)
    command_parts = list(args.command)
    if command_parts and command_parts[0] == "--":
        command_parts = command_parts[1:]
    command = " ".join(command_parts).strip()
    if not command:
        print("remote command is required after --", file=sys.stderr)
        return 2
    alias = args.alias or config.ssh_alias
    workdir = args.workdir or config.workdir
    timeout = args.timeout or config.timeout_seconds
    wrapper = Path(__file__).resolve().parents[1] / "scripts" / "hermes-ssh-exec.sh"
    if wrapper.exists():
        completed = subprocess.run(
            [str(wrapper), "--alias", alias, "--workdir", workdir, "--timeout", str(timeout), "--", command],
            check=False,
            capture_output=True,
            text=True,
            timeout=max(1, int(timeout)) + 10,
        )
        if completed.stdout:
            print(completed.stdout, end="")
        if completed.stderr:
            print(completed.stderr, end="", file=sys.stderr)
        return completed.returncode
    try:
        result = run_ssh(alias, command, workdir, timeout)
    except (ValueError, subprocess.TimeoutExpired) as exc:
        print(str(exc), file=sys.stderr)
        return 1
    if result.stdout:
        print(result.stdout, end="")
    if result.stderr:
        print(result.stderr, end="", file=sys.stderr)
    return result.returncode


def cmd_doctor(_args: argparse.Namespace) -> int:
    ensure_state()
    config = load_config(require_exists=False)
    issues = validate_environment()
    ssh_path = shutil.which("ssh")
    print(f"hermes: {__version__}")
    print(f"python: {sys.version.split()[0]}")
    print(f"config: {config_path()}")
    print(f"state: {hermes_home()}")
    print(f"endpoint: {chat_completions_url()}")
    print(f"ssh: {ssh_path or 'not found'}")
    print(f"oci_alias: {os.getenv('HERMES_OCI_SSH_ALIAS') or config.ssh_alias}")
    if ssh_path:
        probe = subprocess.run(
            ["ssh", "-G", os.getenv("HERMES_OCI_SSH_ALIAS") or config.ssh_alias],
            check=False,
            capture_output=True,
            text=True,
            timeout=10,
        )
        print(f"ssh_config: {'ok' if probe.returncode == 0 else 'check failed'}")
    if issues:
        for issue in issues:
            print(f"warning: {issue}")
    return 0 if not issues and ssh_path else 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="hermes", description="Hermes standalone local runtime")
    parser.add_argument("--version", action="version", version=f"Hermes {__version__}")
    subparsers = parser.add_subparsers(dest="command_name", required=True)

    init_parser = subparsers.add_parser("init", help="create ~/.hermes/hermes.json")
    init_parser.add_argument("--force", action="store_true", help="overwrite existing config")
    init_parser.set_defaults(func=cmd_init)

    config_parser = subparsers.add_parser("config", help="configuration commands")
    config_subparsers = config_parser.add_subparsers(dest="config_command", required=True)
    validate_parser = config_subparsers.add_parser("validate", help="validate local config and environment")
    validate_parser.set_defaults(func=cmd_config_validate)

    chat_parser = subparsers.add_parser("chat", help="send a chat message")
    chat_parser.add_argument("message", nargs="?", help="message text")
    chat_parser.add_argument("--file", help="read message from file")
    chat_parser.add_argument("--system", help="system instruction")
    chat_parser.set_defaults(func=cmd_chat)

    task_parser = subparsers.add_parser("task", help="run a single task")
    task_parser.add_argument("prompt", nargs="?", help="task prompt")
    task_parser.add_argument("--file", help="read task from file")
    task_parser.add_argument("--system", help="system instruction")
    task_parser.set_defaults(func=cmd_task)

    oci_parser = subparsers.add_parser("oci", help="OCI worker commands")
    oci_subparsers = oci_parser.add_subparsers(dest="oci_command", required=True)
    exec_parser = oci_subparsers.add_parser("exec", help="run a command on the OCI worker through SSH")
    exec_parser.add_argument("--alias", default=None, help="SSH alias, default hermes-oci")
    exec_parser.add_argument("--workdir", default=None, help="remote workdir, default ~/hermes-tasks")
    exec_parser.add_argument("--timeout", type=int, default=None, help="SSH connect timeout in seconds")
    exec_parser.add_argument("command", nargs=argparse.REMAINDER, help="remote command after --")
    exec_parser.set_defaults(func=cmd_oci_exec)

    doctor_parser = subparsers.add_parser("doctor", help="show local runtime checks")
    doctor_parser.set_defaults(func=cmd_doctor)

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
