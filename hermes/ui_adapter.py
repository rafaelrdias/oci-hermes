from __future__ import annotations

import json
import sys

from .config import load_config
from .llm import ask


def main() -> int:
    payload = json.loads(sys.stdin.read() or "{}")
    if not isinstance(payload, dict):
        raise SystemExit("JSON object expected")
    message = str(payload.get("message") or "").strip()
    if not message:
        raise SystemExit("message is required")
    config = load_config(require_exists=True)
    answer = ask(config, message)
    print(json.dumps({"answer": answer}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
