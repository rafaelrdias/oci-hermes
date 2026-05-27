import unittest

import app.agent_client as agent_client
from app.config import Settings
from app.guardrails import BLOCKED_MESSAGE, GuardrailDecision, _extract_findings, evaluate_guardrails
from app.models import ChatRequest


def base_settings(**overrides):
    values = {
        "app_name": "test",
        "public_base_url": "http://127.0.0.1:8000",
        "agent_mode": "mock",
        "agent_http_url": None,
        "agent_http_api_key": None,
        "agent_http_format": "generic",
        "agent_model": "openclaw/main",
        "allow_remote_agent_http": False,
        "agent_command": None,
        "enable_agent_command": False,
        "command_env_allowlist": (),
        "request_timeout_seconds": 1.0,
        "max_message_chars": 4000,
        "rate_limit_per_minute": 30,
        "allowed_origins": (),
        "log_sensitive_values": False,
    }
    values.update(overrides)
    return Settings(**values)


class GuardrailsTests(unittest.TestCase):
    def test_disabled_guardrails_are_skipped(self):
        decision = evaluate_guardrails(base_settings(), "input", "hello")

        self.assertTrue(decision.allowed)
        self.assertFalse(decision.active)
        self.assertEqual(decision.action, "disabled")

    def test_enabled_guardrails_fail_closed_without_compartment(self):
        decision = evaluate_guardrails(base_settings(oci_guardrails_enabled=True), "input", "hello")

        self.assertFalse(decision.allowed)
        self.assertTrue(decision.active)
        self.assertEqual(decision.action, "unavailable")

    def test_extract_findings_without_sensitive_text_leakage(self):
        settings = base_settings()
        findings = _extract_findings(
            settings,
            {
                "results": {
                    "contentModeration": {"categories": [{"name": "OVERALL", "score": 1.0}]},
                    "promptInjection": {"score": 1.0},
                    "personallyIdentifiableInformation": [
                        {"label": "EMAIL", "text": "person@example.com", "score": 0.95},
                        {"label": "PERSON", "text": "Jane Smith", "score": 0.5},
                    ],
                }
            },
        )

        self.assertIn("content:OVERALL=1.00", findings)
        self.assertIn("prompt-injection=1.00", findings)
        self.assertIn("pii:EMAIL(1)", findings)
        self.assertNotIn("person@example.com", ",".join(findings))

    def test_run_agent_blocks_when_input_guardrail_blocks(self):
        original = agent_client.evaluate_guardrails

        def blocked_guardrail(settings, stage, text):
            return GuardrailDecision(False, True, stage, "block", "blocked by test")

        agent_client.evaluate_guardrails = blocked_guardrail
        try:
            response = agent_client.run_agent(base_settings(), ChatRequest(message="hello"))
        finally:
            agent_client.evaluate_guardrails = original

        self.assertEqual(response.answer, BLOCKED_MESSAGE)
        self.assertEqual(response.metrics["safety"], "blocked")
        self.assertEqual(response.trace[0].label, "OCI Guardrails (input)")


if __name__ == "__main__":
    unittest.main()
