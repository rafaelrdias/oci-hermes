import tempfile
import unittest

from app.auth import AuthError, AuthStore, generate_temp_password, hash_password, validate_password_strength, verify_password
from app.config import Settings


def auth_settings(db_path: str) -> Settings:
    return Settings(
        app_name="test",
        public_base_url="https://example.com/hermes-ui/",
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
        auth_enabled=True,
        auth_db_path=db_path,
        auth_session_secret="test-secret-with-enough-entropy",
        auth_bootstrap_admin_email="rafael.dias@oracle.com",
        auth_bootstrap_admin_password_hash=hash_password("Rafa1313++"),
    )


class AuthTests(unittest.TestCase):
    def test_password_hash_roundtrip(self):
        encoded = hash_password("Rafa1313++")

        self.assertTrue(verify_password("Rafa1313++", encoded))
        self.assertFalse(verify_password("wrong", encoded))

    def test_password_policy_accepts_requested_bootstrap_password(self):
        validate_password_strength("Rafa1313++", "raafel.dias@oracle.com", min_length=10)

        with self.assertRaises(AuthError):
            validate_password_strength("short1+", "user@example.com", min_length=10)

    def test_store_bootstraps_admin_and_sessions(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            store = AuthStore(auth_settings(f"{tmp_dir}/auth.sqlite3"))
            store.initialize()

            user, token, _expires_at = store.authenticate("rafael.dias@oracle.com", "Rafa1313++")

            self.assertEqual(user.role, "admin")
            self.assertFalse(user.must_change_password)
            self.assertEqual(store.user_for_session(token).email, "rafael.dias@oracle.com")

    def test_store_migrates_legacy_admin_email(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            store = AuthStore(auth_settings(f"{tmp_dir}/auth.sqlite3"))
            legacy_settings = auth_settings(f"{tmp_dir}/auth.sqlite3")
            legacy_store = AuthStore(legacy_settings)
            legacy_store.initialize()
            with legacy_store.connect() as connection:
                connection.execute("UPDATE users SET email = ? WHERE email = ?", ("raafel.dias@oracle.com", "rafael.dias@oracle.com"))

            store.initialize()

            user, _token, _expires_at = store.authenticate("rafael.dias@oracle.com", "Rafa1313++")
            self.assertEqual(user.email, "rafael.dias@oracle.com")

    def test_created_user_must_change_password(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            store = AuthStore(auth_settings(f"{tmp_dir}/auth.sqlite3"))
            store.initialize()
            temporary = generate_temp_password()

            user = store.create_user("new.user@example.com", "New User", "user", temporary)
            logged_user, _token, _expires_at = store.authenticate("new.user@example.com", temporary)

            self.assertEqual(user.role, "user")
            self.assertTrue(logged_user.must_change_password)


if __name__ == "__main__":
    unittest.main()
