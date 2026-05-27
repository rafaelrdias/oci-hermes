#!/usr/bin/env python3
from __future__ import annotations

from pathlib import Path


def patch_speech_runtime(root: Path) -> None:
    path = root / "extensions" / "speech-core" / "runtime-api.js"
    text = path.read_text(encoding="utf-8")
    if "openClawVoiceFriendlyText" in text:
        print("speech runtime already patched")
        return

    backup = path.with_name("runtime-api.js.bak-voice-20260518")
    backup.write_text(text, encoding="utf-8")

    text = text.replace(
        'import { spawn } from "node:child_process";',
        'import { execFileSync, spawn } from "node:child_process";',
        1,
    )
    text = text.replace(
        'import { randomBytes } from "node:crypto";\n',
        '''import { randomBytes } from "node:crypto";
function openClawVoiceFriendlyText(text) {
\tif (!text || typeof text !== "string") return text;
\tconst command = "/home/opc/bin/voice-friendly-text";
\ttry {
\t\tif (!existsSync(command)) return text;
\t\tconst normalized = execFileSync(command, ["--"], {
\t\t\tinput: text,
\t\t\tencoding: "utf8",
\t\t\tmaxBuffer: 1024 * 1024,
\t\t\ttimeout: 3000
\t\t}).trim();
\t\treturn normalized || text;
\t} catch {
\t\treturn text;
\t}
}
''',
        1,
    )
    text = text.replace(
        'const visibleText = trimmedCleaned.length > 0 ? trimmedCleaned : "";',
        'const visibleText = openClawVoiceFriendlyText(trimmedCleaned.length > 0 ? trimmedCleaned : "");',
        1,
    )
    text = text.replace(
        'const explicitTtsText = directives.ttsText?.trim() || "";',
        'const explicitTtsText = directives.ttsText?.trim() ? openClawVoiceFriendlyText(directives.ttsText.trim()) : "";',
        1,
    )
    text = text.replace(
        "let textForAudio = ttsText.trim();",
        "let textForAudio = openClawVoiceFriendlyText(ttsText.trim());",
        1,
    )

    path.write_text(text, encoding="utf-8")
    print(f"patched {path}")
    print(f"backup {backup}")


def patch_agent_runtime(root: Path) -> None:
    path = root / "pi-embedded-X0afS0ip.js"
    text = path.read_text(encoding="utf-8")
    if "openClawNormalizeAgentText" in text:
        print("agent runtime already patched")
        return

    backup = path.with_name("pi-embedded-X0afS0ip.js.bak-voice-20260518")
    backup.write_text(text, encoding="utf-8")

    text = text.replace(
        'import fs from "node:fs/promises";',
        'import fs from "node:fs/promises";\nimport { existsSync } from "node:fs";\nimport { execFileSync } from "node:child_process";',
        1,
    )
    marker = 'import { n as pickFirstNonEmpty, i as isNonEmptyString } from "./arrays-DM9U_-Gp.js";\n'
    helper = '''import { n as pickFirstNonEmpty, i as isNonEmptyString } from "./arrays-DM9U_-Gp.js";
function openClawNormalizeAgentText(text) {
\tif (!text || typeof text !== "string") return text;
\tconst command = "/home/opc/bin/voice-friendly-text";
\ttry {
\t\tif (!existsSync(command)) return text;
\t\tconst normalized = execFileSync(command, ["--"], {
\t\t\tinput: text,
\t\t\tencoding: "utf8",
\t\t\tmaxBuffer: 1024 * 1024,
\t\t\ttimeout: 3000
\t\t}).trim();
\t\treturn normalized || text;
\t} catch {
\t\treturn text;
\t}
}
'''
    if marker in text:
        text = text.replace(marker, helper, 1)
    else:
        text = text.replace(
            'import { execFileSync } from "node:child_process";\n',
            'import { execFileSync } from "node:child_process";\n' + helper.split("\n", 1)[1],
            1,
        )
    text = text.replace(
        "const finalAssistantVisibleText = resolveFinalAssistantVisibleText(sessionLastAssistant);",
        "const finalAssistantVisibleText = openClawNormalizeAgentText(resolveFinalAssistantVisibleText(sessionLastAssistant));",
        1,
    )
    text = text.replace(
        "const finalAssistantRawText = resolveFinalAssistantRawText(sessionLastAssistant);",
        "const finalAssistantRawText = openClawNormalizeAgentText(resolveFinalAssistantRawText(sessionLastAssistant));",
        1,
    )
    text = text.replace(
        "assistantTexts: attempt.assistantTexts,",
        "assistantTexts: attempt.assistantTexts.map(openClawNormalizeAgentText),",
        1,
    )

    path.write_text(text, encoding="utf-8")
    print(f"patched {path}")
    print(f"backup {backup}")


def main() -> int:
    root = (
        Path.home()
        / ".npm-global"
        / "lib"
        / "node_modules"
        / ("open" + "claw")
        / "dist"
    )
    patch_speech_runtime(root)
    patch_agent_runtime(root)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
