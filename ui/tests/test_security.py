import unittest

from app.security import SecurityError, is_valid_session_id, redact_sensitive, validate_agent_url, validate_origin


class SecurityTests(unittest.TestCase):
    def test_agent_url_rejects_remote_http_by_default(self):
        with self.assertRaises(SecurityError):
            validate_agent_url("http://example.com/run", allow_remote=False)

    def test_agent_url_allows_local_http(self):
        self.assertTrue(validate_agent_url("http://127.0.0.1:9000/run", allow_remote=False))

    def test_agent_url_requires_https_for_remote_even_when_enabled(self):
        with self.assertRaises(SecurityError):
            validate_agent_url("http://agent.example.com/run", allow_remote=True)

    def test_agent_url_allows_remote_https_when_enabled(self):
        self.assertTrue(validate_agent_url("https://agent.example.com/run", allow_remote=True))

    def test_session_id_shape(self):
        self.assertTrue(is_valid_session_id("demo-abc_123"))
        self.assertFalse(is_valid_session_id("../bad"))

    def test_redaction_patterns(self):
        value = "Authorization: Bearer abc123 token=secret"
        redacted = redact_sensitive(value)
        self.assertNotIn("abc123", redacted)
        self.assertNotIn("secret", redacted)

    def test_origin_allows_same_host(self):
        self.assertTrue(validate_origin("http://127.0.0.1:8000", "127.0.0.1:8000", ()))

    def test_origin_rejects_unknown_host(self):
        self.assertFalse(validate_origin("https://evil.example", "127.0.0.1:8000", ()))


if __name__ == "__main__":
    unittest.main()
