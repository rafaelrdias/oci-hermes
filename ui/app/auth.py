from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
import base64
import hashlib
import hmac
import json
import os
from pathlib import Path
import re
import secrets
import smtplib
import sqlite3
import string
import subprocess
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urlparse
import uuid

from .config import Settings


EMAIL_RE = re.compile(r"^[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+$")
PASSWORD_SCHEME = "pbkdf2_sha256"
PASSWORD_ITERATIONS = 260_000
PASSWORD_SALT_BYTES = 16
SESSION_TOKEN_BYTES = 32
TEMP_PASSWORD_ALPHABET = string.ascii_letters + string.digits + "!@#$%^&*+-_=."
COMMON_PASSWORDS = {
    "password",
    "password1",
    "senha",
    "senha123",
    "admin",
    "admin123",
    "oracle123",
    "rafa1313",
}
LEGACY_ADMIN_EMAIL = "raafel.dias@oracle.com"
DEFAULT_ADMIN_EMAIL = "rafael.dias@oracle.com"
SMTP_CONFIG_KEY = "smtp_config"


class AuthError(ValueError):
    pass


class EmailDeliveryError(RuntimeError):
    pass


@dataclass(frozen=True)
class AuthUser:
    id: str
    email: str
    display_name: str
    role: str
    must_change_password: bool
    active: bool
    created_at: str
    updated_at: str
    last_login_at: str

    @property
    def is_admin(self) -> bool:
        return self.role == "admin"

    def to_public_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "email": self.email,
            "display_name": self.display_name,
            "role": self.role,
            "must_change_password": self.must_change_password,
            "active": self.active,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "last_login_at": self.last_login_at,
        }


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def utc_iso() -> str:
    return utc_now().replace(microsecond=0).isoformat()


def normalize_email(email: str) -> str:
    normalized = (email or "").strip().lower()
    if not EMAIL_RE.fullmatch(normalized):
        raise AuthError("Email inválido.")
    return normalized


def validate_role(role: str) -> str:
    normalized = (role or "user").strip().lower()
    if normalized not in {"admin", "user"}:
        raise AuthError("Perfil inválido.")
    return normalized


def validate_password_strength(password: str, email: str = "", min_length: int = 10) -> None:
    if len(password or "") < min_length:
        raise AuthError(f"A senha deve ter pelo menos {min_length} caracteres.")
    if any(char.isspace() for char in password):
        raise AuthError("A senha não pode conter espaços.")
    checks = (
        any(char.islower() for char in password),
        any(char.isupper() for char in password),
        any(char.isdigit() for char in password),
        any(not char.isalnum() for char in password),
    )
    if not all(checks):
        raise AuthError("A senha deve conter letra maiúscula, minúscula, número e símbolo.")
    lowered = password.lower()
    if lowered in COMMON_PASSWORDS:
        raise AuthError("A senha é muito comum.")
    local_part = (email.split("@", 1)[0] if email else "").lower()
    if local_part and len(local_part) >= 6 and local_part in lowered:
        raise AuthError("A senha não pode conter o email do usuário.")


def hash_password(password: str, iterations: int = PASSWORD_ITERATIONS) -> str:
    salt = os.urandom(PASSWORD_SALT_BYTES)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations)
    salt_b64 = base64.urlsafe_b64encode(salt).decode("ascii").rstrip("=")
    digest_b64 = base64.urlsafe_b64encode(digest).decode("ascii").rstrip("=")
    return f"{PASSWORD_SCHEME}${iterations}${salt_b64}${digest_b64}"


def verify_password(password: str, encoded: str) -> bool:
    try:
        scheme, iterations_raw, salt_b64, digest_b64 = encoded.split("$", 3)
        if scheme != PASSWORD_SCHEME:
            return False
        iterations = int(iterations_raw)
        salt = base64.urlsafe_b64decode(salt_b64 + "=" * (-len(salt_b64) % 4))
        expected = base64.urlsafe_b64decode(digest_b64 + "=" * (-len(digest_b64) % 4))
    except Exception:
        return False
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations)
    return hmac.compare_digest(digest, expected)


def generate_temp_password(length: int = 18) -> str:
    while True:
        value = "".join(secrets.choice(TEMP_PASSWORD_ALPHABET) for _ in range(length))
        try:
            validate_password_strength(value, min_length=10)
        except AuthError:
            continue
        return value


def hash_session_token(token: str, secret: str) -> str:
    return hmac.new(secret.encode("utf-8"), token.encode("utf-8"), hashlib.sha256).hexdigest()


def user_from_row(row: sqlite3.Row) -> AuthUser:
    return AuthUser(
        id=row["id"],
        email=row["email"],
        display_name=row["display_name"] or "",
        role=row["role"],
        must_change_password=bool(row["must_change_password"]),
        active=bool(row["active"]),
        created_at=row["created_at"] or "",
        updated_at=row["updated_at"] or "",
        last_login_at=row["last_login_at"] or "",
    )


class EmailSender:
    def __init__(self, settings: Settings, email_config: Optional[Dict[str, Any]] = None) -> None:
        self.settings = settings
        self.email_config = email_config or {}

    def _value(self, key: str, fallback: Any = None) -> Any:
        if key in self.email_config:
            return self.email_config[key]
        return getattr(self.settings, key, fallback)

    @property
    def configured(self) -> bool:
        return bool((self._value("smtp_host") and self._value("smtp_from")) or self._sendmail_path())

    def send_temporary_password(self, to_email: str, temporary_password: str) -> None:
        login_url = self.settings.public_base_url.rstrip("/") + "/"
        message = EmailMessage()
        message["Subject"] = "Acesso provisório ao Hermes"
        message["To"] = to_email
        message["From"] = self._value("smtp_from") or "hermes-ui@localhost"
        message.set_content(
            "\n".join(
                [
                    "Seu acesso ao Hermes pela UI foi criado.",
                    "",
                    f"Login: {to_email}",
                    f"Senha provisória: {temporary_password}",
                    f"URL: {login_url}",
                    "",
                    "Você precisará trocar a senha no primeiro acesso.",
                    "Se você não solicitou esse acesso, ignore esta mensagem e avise o administrador.",
                ]
            )
        )
        if self._value("smtp_host"):
            self._send_smtp(message)
            return
        self._send_sendmail(message)

    def _send_smtp(self, message: EmailMessage) -> None:
        host = self._value("smtp_host")
        port = int(self._value("smtp_port", 587) or 587)
        timeout = float(self._value("smtp_timeout_seconds", 10.0) or 10.0)
        try:
            if bool(self._value("smtp_use_ssl", False)):
                with smtplib.SMTP_SSL(
                    host,
                    port,
                    timeout=timeout,
                ) as client:
                    self._login_and_send(client, message)
            else:
                with smtplib.SMTP(
                    host,
                    port,
                    timeout=timeout,
                ) as client:
                    if bool(self._value("smtp_use_starttls", True)):
                        client.starttls()
                    self._login_and_send(client, message)
        except Exception as exc:
            raise EmailDeliveryError("Falha ao enviar email provisório.") from exc

    def _login_and_send(self, client: smtplib.SMTP, message: EmailMessage) -> None:
        username = self._value("smtp_username")
        password = self._value("smtp_password")
        if username and password:
            client.login(username, password)
        client.send_message(message)

    def test_connection(self) -> None:
        host = self._value("smtp_host")
        if not host:
            raise EmailDeliveryError("SMTP host não configurado.")
        port = int(self._value("smtp_port", 587) or 587)
        timeout = float(self._value("smtp_timeout_seconds", 10.0) or 10.0)
        username = self._value("smtp_username")
        password = self._value("smtp_password")
        try:
            if bool(self._value("smtp_use_ssl", False)):
                with smtplib.SMTP_SSL(host, port, timeout=timeout) as client:
                    client.ehlo()
                    if username and password:
                        client.login(username, password)
                    client.noop()
            else:
                with smtplib.SMTP(host, port, timeout=timeout) as client:
                    client.ehlo()
                    if bool(self._value("smtp_use_starttls", True)):
                        client.starttls()
                        client.ehlo()
                    if username and password:
                        client.login(username, password)
                    client.noop()
        except Exception as exc:
            raise EmailDeliveryError("Falha no teste SMTP.") from exc

    def _send_sendmail(self, message: EmailMessage) -> None:
        sendmail = self._sendmail_path()
        if not sendmail:
            raise EmailDeliveryError("SMTP ou sendmail não configurado.")
        try:
            subprocess.run(
                [sendmail, "-t", "-oi"],
                input=message.as_bytes(),
                check=True,
                timeout=float(self._value("smtp_timeout_seconds", 10.0) or 10.0),
            )
        except Exception as exc:
            raise EmailDeliveryError("Falha ao enviar email provisório.") from exc

    @staticmethod
    def _sendmail_path() -> str:
        for path in ("/usr/sbin/sendmail", "/usr/lib/sendmail"):
            if Path(path).exists():
                return path
        return ""


class AuthStore:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.path = Path(settings.auth_db_path)

    def connect(self) -> sqlite3.Connection:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        connection = sqlite3.connect(str(self.path), timeout=10)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        try:
            self.path.chmod(0o600)
        except OSError:
            pass
        return connection

    def initialize(self) -> None:
        if not self.settings.auth_enabled:
            return
        if not self.settings.auth_session_secret:
            raise AuthError("AUTH_SESSION_SECRET precisa estar configurado.")
        with self.connect() as connection:
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS users (
                  id TEXT PRIMARY KEY,
                  email TEXT NOT NULL UNIQUE,
                  display_name TEXT NOT NULL DEFAULT '',
                  role TEXT NOT NULL CHECK(role IN ('admin', 'user')),
                  password_hash TEXT NOT NULL,
                  must_change_password INTEGER NOT NULL DEFAULT 1,
                  active INTEGER NOT NULL DEFAULT 1,
                  created_at TEXT NOT NULL,
                  updated_at TEXT NOT NULL,
                  last_login_at TEXT NOT NULL DEFAULT ''
                );
                CREATE TABLE IF NOT EXISTS sessions (
                  token_hash TEXT PRIMARY KEY,
                  user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                  created_at TEXT NOT NULL,
                  expires_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS app_settings (
                  key TEXT PRIMARY KEY,
                  value TEXT NOT NULL,
                  updated_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_sessions_expires ON sessions(expires_at);
                """
            )
            self._migrate_legacy_admin_email(connection)
            self._bootstrap_admin(connection)
            self.cleanup_expired_sessions(connection)

    def _migrate_legacy_admin_email(self, connection: sqlite3.Connection) -> None:
        legacy = connection.execute("SELECT id FROM users WHERE email = ?", (LEGACY_ADMIN_EMAIL,)).fetchone()
        if not legacy:
            return
        current = connection.execute("SELECT id FROM users WHERE email = ?", (DEFAULT_ADMIN_EMAIL,)).fetchone()
        if current:
            connection.execute("DELETE FROM users WHERE email = ?", (LEGACY_ADMIN_EMAIL,))
            return
        connection.execute(
            "UPDATE users SET email = ?, display_name = CASE WHEN display_name = '' THEN 'Rafael Dias' ELSE display_name END, updated_at = ? WHERE email = ?",
            (DEFAULT_ADMIN_EMAIL, utc_iso(), LEGACY_ADMIN_EMAIL),
        )

    def _bootstrap_admin(self, connection: sqlite3.Connection) -> None:
        email = (self.settings.auth_bootstrap_admin_email or "").strip().lower()
        password_hash = self.settings.auth_bootstrap_admin_password_hash
        password = self.settings.auth_bootstrap_admin_password
        if not email or not (password_hash or password):
            return
        normalized_email = normalize_email(email)
        if not password_hash:
            validate_password_strength(password or "", normalized_email, self.settings.auth_password_min_length)
            password_hash = hash_password(password or "")

        now = utc_iso()
        existing = connection.execute("SELECT id FROM users WHERE email = ?", (normalized_email,)).fetchone()
        if existing:
            connection.execute(
                "UPDATE users SET role = 'admin', active = 1, updated_at = ? WHERE email = ?",
                (now, normalized_email),
            )
            return
        connection.execute(
            """
            INSERT INTO users (id, email, display_name, role, password_hash, must_change_password, active, created_at, updated_at)
            VALUES (?, ?, ?, 'admin', ?, 0, 1, ?, ?)
            """,
            (str(uuid.uuid4()), normalized_email, "Rafael Dias", password_hash, now, now),
        )

    def cleanup_expired_sessions(self, connection: Optional[sqlite3.Connection] = None) -> None:
        owns_connection = connection is None
        connection = connection or self.connect()
        try:
            connection.execute("DELETE FROM sessions WHERE expires_at <= ?", (utc_iso(),))
            if owns_connection:
                connection.commit()
        finally:
            if owns_connection:
                connection.close()

    def authenticate(self, email: str, password: str) -> Tuple[AuthUser, str, datetime]:
        normalized_email = normalize_email(email)
        with self.connect() as connection:
            row = connection.execute("SELECT * FROM users WHERE email = ?", (normalized_email,)).fetchone()
            if not row or not row["active"] or not verify_password(password or "", row["password_hash"]):
                raise AuthError("Email ou senha inválidos.")
            user = user_from_row(row)
            now = utc_iso()
            connection.execute("UPDATE users SET last_login_at = ?, updated_at = ? WHERE id = ?", (now, now, user.id))
            token = secrets.token_urlsafe(SESSION_TOKEN_BYTES)
            expires_at = utc_now() + timedelta(hours=self.settings.auth_session_hours)
            connection.execute(
                "INSERT INTO sessions (token_hash, user_id, created_at, expires_at) VALUES (?, ?, ?, ?)",
                (hash_session_token(token, self.settings.auth_session_secret), user.id, now, expires_at.replace(microsecond=0).isoformat()),
            )
            fresh_row = connection.execute("SELECT * FROM users WHERE id = ?", (user.id,)).fetchone()
            return user_from_row(fresh_row), token, expires_at

    def user_for_session(self, token: str) -> Optional[AuthUser]:
        if not token:
            return None
        token_hash = hash_session_token(token, self.settings.auth_session_secret)
        with self.connect() as connection:
            row = connection.execute(
                """
                SELECT users.* FROM sessions
                JOIN users ON users.id = sessions.user_id
                WHERE sessions.token_hash = ? AND sessions.expires_at > ? AND users.active = 1
                """,
                (token_hash, utc_iso()),
            ).fetchone()
            return user_from_row(row) if row else None

    def revoke_session(self, token: str) -> None:
        if not token:
            return
        with self.connect() as connection:
            connection.execute("DELETE FROM sessions WHERE token_hash = ?", (hash_session_token(token, self.settings.auth_session_secret),))

    def list_users(self) -> List[Dict[str, Any]]:
        with self.connect() as connection:
            rows = connection.execute("SELECT * FROM users ORDER BY email").fetchall()
            return [user_from_row(row).to_public_dict() for row in rows]

    def create_user(self, email: str, display_name: str, role: str, temporary_password: str) -> AuthUser:
        normalized_email = normalize_email(email)
        normalized_role = validate_role(role)
        validate_password_strength(temporary_password, normalized_email, self.settings.auth_password_min_length)
        now = utc_iso()
        try:
            with self.connect() as connection:
                connection.execute(
                    """
                    INSERT INTO users (id, email, display_name, role, password_hash, must_change_password, active, created_at, updated_at)
                    VALUES (?, ?, ?, ?, ?, 1, 1, ?, ?)
                    """,
                    (
                        str(uuid.uuid4()),
                        normalized_email,
                        (display_name or "").strip(),
                        normalized_role,
                        hash_password(temporary_password),
                        now,
                        now,
                    ),
                )
                row = connection.execute("SELECT * FROM users WHERE email = ?", (normalized_email,)).fetchone()
                return user_from_row(row)
        except sqlite3.IntegrityError as exc:
            raise AuthError("Já existe um usuário com este email.") from exc

    def update_user(self, user_id: str, display_name: str, role: str, active: bool) -> AuthUser:
        normalized_role = validate_role(role)
        now = utc_iso()
        with self.connect() as connection:
            row = connection.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
            if not row:
                raise AuthError("Usuário não encontrado.")
            if row["role"] == "admin" and (normalized_role != "admin" or not active):
                admin_count = connection.execute("SELECT COUNT(*) AS total FROM users WHERE role = 'admin' AND active = 1").fetchone()["total"]
                if admin_count <= 1:
                    raise AuthError("Não é possível remover o último admin ativo.")
            connection.execute(
                "UPDATE users SET display_name = ?, role = ?, active = ?, updated_at = ? WHERE id = ?",
                ((display_name or "").strip(), normalized_role, 1 if active else 0, now, user_id),
            )
            if not active:
                connection.execute("DELETE FROM sessions WHERE user_id = ?", (user_id,))
            return user_from_row(connection.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone())

    def delete_user(self, user_id: str) -> None:
        with self.connect() as connection:
            row = connection.execute("SELECT role FROM users WHERE id = ?", (user_id,)).fetchone()
            if not row:
                raise AuthError("Usuário não encontrado.")
            if row["role"] == "admin":
                admin_count = connection.execute("SELECT COUNT(*) AS total FROM users WHERE role = 'admin' AND active = 1").fetchone()["total"]
                if admin_count <= 1:
                    raise AuthError("Não é possível excluir o último admin ativo.")
            connection.execute("DELETE FROM users WHERE id = ?", (user_id,))

    def change_password(self, user_id: str, current_password: str, new_password: str) -> AuthUser:
        with self.connect() as connection:
            row = connection.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
            if not row or not row["active"]:
                raise AuthError("Usuário não encontrado.")
            if not verify_password(current_password or "", row["password_hash"]):
                raise AuthError("Senha atual inválida.")
            validate_password_strength(new_password, row["email"], self.settings.auth_password_min_length)
            now = utc_iso()
            connection.execute(
                "UPDATE users SET password_hash = ?, must_change_password = 0, updated_at = ? WHERE id = ?",
                (hash_password(new_password), now, user_id),
            )
            return user_from_row(connection.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone())

    def reset_password(self, user_id: str, temporary_password: str) -> AuthUser:
        validate_password_strength(temporary_password, min_length=self.settings.auth_password_min_length)
        now = utc_iso()
        with self.connect() as connection:
            row = connection.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
            if not row:
                raise AuthError("Usuário não encontrado.")
            connection.execute(
                "UPDATE users SET password_hash = ?, must_change_password = 1, updated_at = ? WHERE id = ?",
                (hash_password(temporary_password), now, user_id),
            )
            connection.execute("DELETE FROM sessions WHERE user_id = ?", (user_id,))
            return user_from_row(connection.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone())

    def get_email_config(self, include_secret: bool = False) -> Dict[str, Any]:
        config = {
            "smtp_host": self.settings.smtp_host or "",
            "smtp_port": self.settings.smtp_port,
            "smtp_username": self.settings.smtp_username or "",
            "smtp_password": self.settings.smtp_password or "",
            "smtp_from": self.settings.smtp_from or "",
            "smtp_use_starttls": self.settings.smtp_use_starttls,
            "smtp_use_ssl": self.settings.smtp_use_ssl,
            "smtp_timeout_seconds": self.settings.smtp_timeout_seconds,
        }
        with self.connect() as connection:
            row = connection.execute("SELECT value FROM app_settings WHERE key = ?", (SMTP_CONFIG_KEY,)).fetchone()
            if row:
                stored = json.loads(row["value"])
                if isinstance(stored, dict):
                    config.update(stored)
        if not include_secret:
            config["smtp_password"] = ""
            config["smtp_password_configured"] = bool(self.get_email_config(include_secret=True).get("smtp_password"))
        return config

    def save_email_config(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        current = self.get_email_config(include_secret=True)
        password = str(payload.get("smtp_password", ""))
        if payload.get("clear_password"):
            current["smtp_password"] = ""
        elif password:
            current["smtp_password"] = password
        current.update(
            {
                "smtp_host": str(payload.get("smtp_host", "")).strip(),
                "smtp_port": int(payload.get("smtp_port") or 587),
                "smtp_username": str(payload.get("smtp_username", "")).strip(),
                "smtp_from": str(payload.get("smtp_from", "")).strip(),
                "smtp_use_starttls": bool(payload.get("smtp_use_starttls", True)),
                "smtp_use_ssl": bool(payload.get("smtp_use_ssl", False)),
                "smtp_timeout_seconds": float(payload.get("smtp_timeout_seconds") or 10.0),
            }
        )
        if current["smtp_port"] < 1 or current["smtp_port"] > 65535:
            raise AuthError("Porta SMTP inválida.")
        if current["smtp_timeout_seconds"] < 1 or current["smtp_timeout_seconds"] > 60:
            raise AuthError("Timeout SMTP inválido.")
        if current["smtp_from"]:
            normalize_email(current["smtp_from"])
        if current["smtp_use_ssl"] and current["smtp_use_starttls"]:
            raise AuthError("Escolha SSL ou STARTTLS, não ambos.")
        with self.connect() as connection:
            connection.execute(
                """
                INSERT INTO app_settings (key, value, updated_at) VALUES (?, ?, ?)
                ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at
                """,
                (SMTP_CONFIG_KEY, json.dumps(current, ensure_ascii=False), utc_iso()),
            )
        public = dict(current)
        public["smtp_password"] = ""
        public["smtp_password_configured"] = bool(current.get("smtp_password"))
        return public


def cookie_path_from_public_base_url(public_base_url: str) -> str:
    parsed = urlparse(public_base_url or "")
    path = parsed.path or "/"
    if not path.startswith("/"):
        return "/"
    normalized = path.rstrip("/")
    return normalized or "/"
