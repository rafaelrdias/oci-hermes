import base64
import json
import tempfile
from pathlib import Path
import unittest

from app.agent_client import (
    _canonical_memory_ideas_answer,
    _chat_completions_url,
    _extract_openclaw_agent_answer,
    _extract_response_audio,
    _extract_transcription_text,
    _normalize_answer,
    _openclaw_browser_session_key,
    _openai_chat_body,
    _tag_openclaw_browser_session,
    _voice_friendly_text,
    run_agent,
)
from app.config import Settings
from app.models import ChatRequest


class AgentClientTests(unittest.TestCase):
    def test_mock_agent_returns_deterministic_response(self):
        settings = Settings(
            app_name="test",
            public_base_url="http://127.0.0.1:8000",
            agent_mode="mock",
            agent_http_url=None,
            agent_http_api_key=None,
            agent_http_format="generic",
            agent_model="openclaw/main",
            allow_remote_agent_http=False,
            agent_command=None,
            enable_agent_command=False,
            command_env_allowlist=(),
            request_timeout_seconds=1.0,
            max_message_chars=4000,
            rate_limit_per_minute=30,
            allowed_origins=(),
            log_sensitive_values=False,
        )
        response = run_agent(settings, ChatRequest(message="hello", scenario_id="demo"))
        self.assertEqual(response.mode, "mock")
        self.assertIn("hello", response.answer)
        self.assertEqual(response.trace[0].status, "pass")

    def test_chat_completions_url_is_appended_to_v1_base(self):
        self.assertEqual(
            _chat_completions_url("http://127.0.0.1:18789/v1"),
            "http://127.0.0.1:18789/v1/chat/completions",
        )

    def test_normalize_openai_chat_response(self):
        payload = {"choices": [{"message": {"content": "OK"}}]}

        self.assertEqual(_normalize_answer(payload), "OK")

    def test_normalize_strips_tts_marker(self):
        payload = {"choices": [{"message": {"content": "[[tts:OK]]"}}]}

        self.assertEqual(_normalize_answer(payload), "OK")

    def test_voice_friendly_text_expands_tts_unfriendly_numbers(self):
        text = "Temperatura 10 °C, chuva ~5mm, preço R$10,10 e chance 5%."

        friendly = _voice_friendly_text(text)

        self.assertIn("dez graus Celsius", friendly)
        self.assertIn("aproximadamente cinco milímetros", friendly)
        self.assertIn("dez reais e dez centavos", friendly)
        self.assertIn("cinco por cento", friendly)
        self.assertNotIn("10 °C", friendly)
        self.assertNotIn("~5mm", friendly)
        self.assertNotIn("R$10,10", friendly)

    def test_voice_friendly_text_expands_dates_times_and_units(self):
        text = "Agenda em 19/05/2026 às 07h30, duração 250ms e arquivo de 2MB."

        friendly = _voice_friendly_text(text)

        self.assertIn("dezenove de maio de dois mil e vinte e seis", friendly)
        self.assertIn("sete horas e trinta minutos", friendly)
        self.assertIn("duzentos e cinquenta milissegundos", friendly)
        self.assertIn("dois megabytes", friendly)

    def test_voice_friendly_text_expands_weather_report_sample(self):
        text = (
            "Curitiba (PR) – domingo, 24/05/2026\n\n"
            "- Temperaturas: mínima entre 10 °C – 13 °C, máxima entre 15 °C – 16 °C.\n"
            "- Chuva: 0 % de probabilidade (0 mm), chance de chuva leve (~55 %) e precipitação de até 6 mm.\n"
            "- Umidade: cerca de 100 %.\n"
            "- Vento: fraco, leste-sudeste (ESE) a 6-7 km/h.\n"
            "- Sol: nascer às 06:50, pôr-sol às 17:36."
        )

        friendly = _voice_friendly_text(text)

        self.assertIn("Paraná", friendly)
        self.assertIn("vinte e quatro de maio de dois mil e vinte e seis", friendly)
        self.assertIn("entre dez e treze graus Celsius", friendly)
        self.assertIn("entre quinze e dezesseis graus Celsius", friendly)
        self.assertIn("zero por cento", friendly)
        self.assertIn("aproximadamente cinquenta e cinco por cento", friendly)
        self.assertIn("seis milímetros", friendly)
        self.assertIn("cem por cento", friendly)
        self.assertIn("seis a sete quilômetros por hora", friendly)
        self.assertIn("leste-sudeste", friendly)
        self.assertNotIn("(leste-sudeste)", friendly)
        self.assertIn("seis horas e cinquenta minutos", friendly)
        self.assertIn("dezessete horas e trinta e seis minutos", friendly)
        self.assertNotRegex(friendly, r"\d")
        self.assertNotIn("km/h", friendly)

    def test_voice_friendly_text_handles_connector_temperature_ranges(self):
        text = "Temperatura entre 10 °C e 13 °C e máxima entre 15 °C a 16 °C."

        friendly = _voice_friendly_text(text)

        self.assertIn("entre dez e treze graus Celsius", friendly)
        self.assertIn("entre quinze e dezesseis graus Celsius", friendly)
        self.assertNotIn("e e máxima", friendly)
        self.assertNotRegex(friendly, r"\d")

    def test_extract_native_audio_response(self):
        payload = {"choices": [{"message": {"audio": {"data": "QUJD", "format": "wav", "transcript": "OK"}}}]}

        audio = _extract_response_audio(payload)

        self.assertEqual(audio.mime_type, "audio/wav")
        self.assertEqual(audio.data, "QUJD")

    def test_extract_openclaw_transcription_output(self):
        payload = {"ok": True, "outputs": [{"kind": "audio.transcription", "text": "teste de voz"}]}

        self.assertEqual(_extract_transcription_text(payload), "teste de voz")

    def test_extract_openclaw_agent_payload_text(self):
        payload = {"ok": True, "result": {"payloads": [{"type": "text", "text": "[[tts:OK]]"}]}}

        self.assertEqual(_extract_openclaw_agent_answer(payload), "OK")

    def test_extract_openclaw_agent_prefers_final_visible_text(self):
        payload = {
            "ok": True,
            "result": {
                "payloads": [
                    {
                        "text": "Você tem guardada a seguinte ideia de projeto:\n\n"
                        "- **Plataforma de cursos online no modelo de streaming tipo Netflix**"
                    },
                    {
                        "text": "Listing shows many files: let's view.\nAGENTS.md\nMEMORY.md\n"
                        "Thus answer: list that idea."
                    },
                ],
                "meta": {
                    "finalAssistantVisibleText": "- **Plataforma de cursos online em modelo de streaming (tipo Netflix)**\n"
                    "- **Animação curta sobre a história do Thor**"
                },
            },
        }

        answer = _extract_openclaw_agent_answer(payload)

        self.assertIn("streaming", answer)
        self.assertIn("Thor", answer)
        self.assertNotIn("Listing shows", answer)

    def test_extract_openclaw_agent_skips_tool_artifact_payloads(self):
        payload = {
            "ok": True,
            "result": {
                "payloads": [
                    {"type": "tool_output", "text": json.dumps({"output": "AGENTS.md\nMEMORY.md\n", "exitCode": 0, "stderr": ""})},
                    {"type": "text", "text": "- **Animação curta sobre a história do Thor**"},
                ]
            },
        }

        self.assertEqual(_extract_openclaw_agent_answer(payload), "- **Animação curta sobre a história do Thor**")

    def test_canonical_memory_ideas_answer_uses_memory_section(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            workspace = Path(tmp_dir)
            (workspace / "MEMORY.md").write_text(
                "# MEMORY.md\n\n"
                "## Ideias de projetos\n\n"
                "- **Plataforma de cursos online em modelo de streaming (tipo Netflix)**\n"
                "  - Criadores hospedam seus cursos na plataforma.\n\n"
                "- **Animação curta sobre a história do Thor**\n"
                "  - Produzir um curta-metragem animado com IA.\n\n"
                "## Tarefas\n\n"
                "- **Data Center Strategy and Monetization**\n",
                encoding="utf-8",
            )
            settings = Settings(
                app_name="test",
                public_base_url="http://127.0.0.1:8000",
                agent_mode="http",
                agent_http_url=None,
                agent_http_api_key=None,
                agent_http_format="openclaw_cli",
                agent_model="openclaw/main",
                allow_remote_agent_http=False,
                agent_command=None,
                enable_agent_command=False,
                command_env_allowlist=(),
                request_timeout_seconds=1.0,
                max_message_chars=4000,
                rate_limit_per_minute=30,
                allowed_origins=(),
                log_sensitive_values=False,
                openclaw_workspace_dir=str(workspace),
            )

            answer = _canonical_memory_ideas_answer(settings, "Quais as minhas ideias de projetos que tenho guardado?")

            self.assertIn("duas ideias", answer)
            self.assertIn("Thor", answer)
            self.assertIn("streaming", answer)
            self.assertNotIn("Data Center", answer)

    def test_audio_request_accepts_base64_payload(self):
        payload = {
            "message": "",
            "audio": {
                "mime_type": "audio/webm",
                "data": base64.b64encode(b"audio").decode("ascii"),
                "duration_ms": 1200,
                "transcript": "teste de voz",
            },
        }

        request = ChatRequest.from_dict(payload)

        self.assertEqual(request.message, "teste de voz")
        self.assertEqual(request.audio.mime_type, "audio/webm")

    def test_openai_chat_body_includes_audio_part(self):
        request = ChatRequest.from_dict(
            {
                "message": "transcricao",
                "audio": {
                    "mime_type": "audio/wav",
                    "data": base64.b64encode(b"RIFF").decode("ascii"),
                    "duration_ms": 800,
                },
            }
        )
        settings = Settings(
            app_name="test",
            public_base_url="http://127.0.0.1:8000",
            agent_mode="mock",
            agent_http_url=None,
            agent_http_api_key=None,
            agent_http_format="openai_chat",
            agent_model="openclaw/main",
            allow_remote_agent_http=False,
            agent_command=None,
            enable_agent_command=False,
            command_env_allowlist=(),
            request_timeout_seconds=1.0,
            max_message_chars=4000,
            rate_limit_per_minute=30,
            allowed_origins=(),
            log_sensitive_values=False,
        )

        body = _openai_chat_body(settings, request)
        content = body["messages"][0]["content"]

        self.assertEqual(content[0]["type"], "text")
        self.assertEqual(content[1]["type"], "input_audio")
        self.assertEqual(content[1]["input_audio"]["format"], "wav")
        self.assertEqual(body["modalities"], ["text", "audio"])
        self.assertEqual(body["audio"]["format"], "wav")

    def test_browser_demo_session_is_tagged_for_openclaw_chat(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            store_path = Path(tmp_dir) / "sessions.json"
            settings = Settings(
                app_name="test",
                public_base_url="http://127.0.0.1:8000",
                agent_mode="http",
                agent_http_url=None,
                agent_http_api_key=None,
                agent_http_format="openclaw_cli",
                agent_model="openclaw/main",
                allow_remote_agent_http=False,
                agent_command=None,
                enable_agent_command=False,
                command_env_allowlist=(),
                request_timeout_seconds=1.0,
                max_message_chars=4000,
                rate_limit_per_minute=30,
                allowed_origins=(),
                log_sensitive_values=False,
                openclaw_cli_agent_id="main",
                openclaw_browser_session_id="browser-demo",
                openclaw_browser_display_name="Browser Demo",
                openclaw_session_store_path=str(store_path),
            )
            session_key = _openclaw_browser_session_key(settings, "browser-demo")
            store_path.write_text(json.dumps({session_key: {"sessionId": "browser-demo", "updatedAt": 1}}), encoding="utf-8")

            event = _tag_openclaw_browser_session(settings, "browser-demo")

            tagged = json.loads(store_path.read_text(encoding="utf-8"))[session_key]
            self.assertEqual(event.status, "pass")
            self.assertEqual(tagged["displayName"], "Browser Demo")
            self.assertEqual(tagged["origin"]["provider"], "webchat")
            self.assertEqual(tagged["deliveryContext"]["channel"], "webchat")
            self.assertEqual(tagged["lastTo"], "browser-demo")


if __name__ == "__main__":
    unittest.main()
