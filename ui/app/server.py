from __future__ import annotations

import argparse
from datetime import datetime
import json
import logging
import mimetypes
from http.cookies import SimpleCookie
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse

from .agent_client import run_agent
from .auth import AuthError, AuthStore, AuthUser, EmailDeliveryError, EmailSender, cookie_path_from_public_base_url, generate_temp_password
from .config import settings
from .models import ChatRequest, PublicConfig
from .security import RateLimiter, SecurityError, validate_origin


BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"
MAX_BODY_BYTES = 64 * 1024

logger = logging.getLogger("hermes-demo-ui")
rate_limiter = RateLimiter(settings.rate_limit_per_minute)
login_rate_limiter = RateLimiter(8, 300)
auth_store = AuthStore(settings)


def email_sender() -> EmailSender:
    config = auth_store.get_email_config(include_secret=True) if settings.auth_enabled else None
    return EmailSender(settings, config)


class DemoHandler(BaseHTTPRequestHandler):
    server_version = "HermesDemoUI/1.0"

    def log_message(self, fmt: str, *args: Any) -> None:
        logger.info("%s - %s", self.address_string(), fmt % args)

    def end_headers(self) -> None:
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; "
            "media-src 'self' blob: data:; connect-src 'self'; base-uri 'self'; frame-ancestors 'none'; form-action 'self'",
        )
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Permissions-Policy", "camera=(), microphone=(self), geolocation=(), payment=()")
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def do_GET(self) -> None:
        path = self._path()
        if path == "/health":
            self._send_json({"status": "ok", "mode": settings.agent_mode})
            return
        if path == "/api/auth/me":
            self._handle_me()
            return
        if path == "/api/config":
            if not self._require_ready_user():
                return
            self._send_json(self._public_config().to_dict())
            return
        if path == "/api/agent/connection":
            if not self._require_ready_user():
                return
            self._send_json(self._connection_status())
            return
        if path == "/api/admin/users":
            if not self._require_admin():
                return
            self._send_json({"users": auth_store.list_users(), "email_delivery_configured": email_sender().configured})
            return
        if path == "/api/admin/email-config":
            if not self._require_admin():
                return
            config = auth_store.get_email_config(include_secret=False)
            self._send_json({"config": config, "email_delivery_configured": email_sender().configured})
            return
        self._serve_static()

    def do_HEAD(self) -> None:
        path = self._path()
        if path == "/health":
            self._send_json({"status": "ok", "mode": settings.agent_mode}, head_only=True)
            return
        if path == "/api/config":
            if not self._require_ready_user():
                return
            self._send_json(self._public_config().to_dict(), head_only=True)
            return
        if path == "/api/agent/connection":
            if not self._require_ready_user():
                return
            self._send_json(self._connection_status(), head_only=True)
            return
        self._serve_static(head_only=True)

    def do_POST(self) -> None:
        if not self._origin_allowed():
            self._send_json({"detail": "Origin is not allowed."}, HTTPStatus.FORBIDDEN)
            return
        path = self._path()
        if path == "/api/auth/login":
            self._handle_login()
            return
        if path == "/api/auth/logout":
            self._handle_logout()
            return
        if path == "/api/auth/change-password":
            self._handle_change_password()
            return
        if path == "/api/admin/users":
            self._handle_create_user()
            return
        if path == "/api/admin/email-config":
            self._handle_save_email_config()
            return
        if path == "/api/admin/email-config/test":
            self._handle_test_email_config()
            return
        if path.startswith("/api/admin/users/") and path.endswith("/reset-password"):
            self._handle_reset_password(path)
            return
        if path.startswith("/api/admin/users/"):
            self._handle_update_or_delete_user(path)
            return
        if path != "/api/agent/message":
            self._send_json({"detail": "Not found."}, HTTPStatus.NOT_FOUND)
            return
        if not self._require_ready_user():
            return
        if not rate_limiter.allow(self.client_address[0]):
            self._send_json({"detail": "Rate limit exceeded."}, HTTPStatus.TOO_MANY_REQUESTS)
            return

        try:
            payload = ChatRequest.from_dict(self._read_json_body())
            response = run_agent(settings, payload)
            self._send_json(response.to_dict())
        except ValueError as exc:
            self._send_json({"detail": str(exc)}, HTTPStatus.BAD_REQUEST)
        except SecurityError as exc:
            logger.warning("Blocked agent request: %s", exc)
            self._send_json({"detail": str(exc)}, HTTPStatus.BAD_REQUEST)
        except Exception:
            logger.exception("Agent request failed")
            self._send_json({"detail": "Agent execution failed."}, HTTPStatus.INTERNAL_SERVER_ERROR)

    def do_DELETE(self) -> None:
        if not self._origin_allowed():
            self._send_json({"detail": "Origin is not allowed."}, HTTPStatus.FORBIDDEN)
            return
        path = self._path()
        if path.startswith("/api/admin/users/"):
            self._handle_update_or_delete_user(path, delete=True)
            return
        self._send_json({"detail": "Not found."}, HTTPStatus.NOT_FOUND)

    def _path(self) -> str:
        return self.path.split("?", 1)[0]

    def _origin_allowed(self) -> bool:
        origin = self.headers.get("Origin")
        host = self.headers.get("Host", "")
        return validate_origin(origin, host, settings.allowed_origins)

    def _read_json_body(self) -> Dict[str, Any]:
        length = int(self.headers.get("Content-Length", "0"))
        if length <= 0:
            return {}
        max_body_bytes = MAX_BODY_BYTES
        if settings.audio_input_enabled:
            max_body_bytes = max(max_body_bytes, int(settings.max_audio_bytes * 1.45) + settings.max_message_chars + 8192)
        if length > max_body_bytes:
            raise ValueError("Request body is too large.")
        raw = self.rfile.read(length).decode("utf-8")
        payload = json.loads(raw)
        if not isinstance(payload, dict):
            raise ValueError("JSON body must be an object.")
        return payload

    def _session_cookie_value(self) -> str:
        raw = self.headers.get("Cookie", "")
        if not raw:
            return ""
        cookie = SimpleCookie()
        try:
            cookie.load(raw)
        except Exception:
            return ""
        morsel = cookie.get(settings.auth_cookie_name)
        return morsel.value if morsel else ""

    def _cookie_attrs(self, expires_at: Optional[datetime] = None, clear: bool = False) -> str:
        path = cookie_path_from_public_base_url(settings.public_base_url)
        secure = "Secure; " if self._is_https_request() else ""
        if clear:
            return (
                f"{settings.auth_cookie_name}=; Path={path}; Max-Age=0; "
                f"{secure}HttpOnly; SameSite=Lax"
            )
        max_age = max(0, int((expires_at - datetime.now(expires_at.tzinfo)).total_seconds())) if expires_at else settings.auth_session_hours * 3600
        return f"Path={path}; Max-Age={max_age}; {secure}HttpOnly; SameSite=Lax"

    def _is_https_request(self) -> bool:
        if self.headers.get("X-Forwarded-Proto", "").lower() == "https":
            return True
        return urlparse(settings.public_base_url).scheme == "https"

    def _set_session_cookie_header(self, token: str, expires_at: datetime) -> str:
        return f"{settings.auth_cookie_name}={token}; {self._cookie_attrs(expires_at)}"

    def _clear_session_cookie_header(self) -> str:
        return self._cookie_attrs(clear=True)

    def _current_user(self) -> Optional[AuthUser]:
        if not settings.auth_enabled:
            return AuthUser(
                id="local",
                email="local@localhost",
                display_name="Local Admin",
                role="admin",
                must_change_password=False,
                active=True,
                created_at="",
                updated_at="",
                last_login_at="",
            )
        return auth_store.user_for_session(self._session_cookie_value())

    def _require_user(self) -> Optional[AuthUser]:
        user = self._current_user()
        if not user:
            self._send_json({"detail": "Autenticação necessária.", "code": "unauthenticated"}, HTTPStatus.UNAUTHORIZED)
            return None
        return user

    def _require_ready_user(self) -> Optional[AuthUser]:
        user = self._require_user()
        if not user:
            return None
        if user.must_change_password:
            self._send_json(
                {"detail": "Troca de senha obrigatória.", "code": "password_change_required", "user": user.to_public_dict()},
                HTTPStatus.FORBIDDEN,
            )
            return None
        return user

    def _require_admin(self) -> Optional[AuthUser]:
        user = self._require_ready_user()
        if not user:
            return None
        if not user.is_admin:
            self._send_json({"detail": "Acesso admin necessário.", "code": "forbidden"}, HTTPStatus.FORBIDDEN)
            return None
        return user

    def _handle_me(self) -> None:
        user = self._current_user()
        if not user:
            self._send_json({"authenticated": False, "auth_enabled": settings.auth_enabled})
            return
        self._send_json(
            {
                "authenticated": True,
                "auth_enabled": settings.auth_enabled,
                "user": user.to_public_dict(),
                "email_delivery_configured": email_sender().configured,
            }
        )

    def _handle_login(self) -> None:
        if not settings.auth_enabled:
            self._send_json({"authenticated": True})
            return
        if not login_rate_limiter.allow(self.client_address[0]):
            self._send_json({"detail": "Muitas tentativas de login. Aguarde alguns minutos."}, HTTPStatus.TOO_MANY_REQUESTS)
            return
        try:
            payload = self._read_json_body()
            user, token, expires_at = auth_store.authenticate(str(payload.get("email", "")), str(payload.get("password", "")))
            self._send_json(
                {"authenticated": True, "user": user.to_public_dict()},
                extra_headers=[("Set-Cookie", self._set_session_cookie_header(token, expires_at))],
            )
        except (AuthError, ValueError) as exc:
            self._send_json({"detail": str(exc)}, HTTPStatus.UNAUTHORIZED)

    def _handle_logout(self) -> None:
        token = self._session_cookie_value()
        if token and settings.auth_enabled:
            auth_store.revoke_session(token)
        self._send_json({"ok": True}, extra_headers=[("Set-Cookie", self._clear_session_cookie_header())])

    def _handle_change_password(self) -> None:
        user = self._require_user()
        if not user:
            return
        try:
            payload = self._read_json_body()
            changed_user = auth_store.change_password(
                user.id,
                str(payload.get("current_password", "")),
                str(payload.get("new_password", "")),
            )
            self._send_json({"user": changed_user.to_public_dict()})
        except (AuthError, ValueError) as exc:
            self._send_json({"detail": str(exc)}, HTTPStatus.BAD_REQUEST)

    def _handle_create_user(self) -> None:
        admin = self._require_admin()
        if not admin:
            return
        try:
            payload = self._read_json_body()
            temporary_password = generate_temp_password()
            user = auth_store.create_user(
                str(payload.get("email", "")),
                str(payload.get("display_name", "")),
                str(payload.get("role", "user")),
                temporary_password,
            )
            email_sent = False
            email_error = ""
            try:
                email_sender().send_temporary_password(user.email, temporary_password)
                email_sent = True
            except EmailDeliveryError as exc:
                email_error = str(exc)
            self._send_json(
                {
                    "user": user.to_public_dict(),
                    "email_sent": email_sent,
                    "email_error": email_error,
                    "email_delivery_configured": email_sender().configured,
                },
                HTTPStatus.CREATED,
            )
        except (AuthError, ValueError) as exc:
            self._send_json({"detail": str(exc)}, HTTPStatus.BAD_REQUEST)

    def _user_id_from_admin_path(self, path: str) -> str:
        parts = [part for part in path.split("/") if part]
        if len(parts) < 4:
            raise AuthError("Usuário não informado.")
        return parts[3]

    def _handle_update_or_delete_user(self, path: str, delete: bool = False) -> None:
        admin = self._require_admin()
        if not admin:
            return
        try:
            user_id = self._user_id_from_admin_path(path)
            if delete or self.command == "DELETE":
                if user_id == admin.id:
                    raise AuthError("O admin logado não pode excluir a si mesmo.")
                auth_store.delete_user(user_id)
                self._send_json({"ok": True})
                return
            payload = self._read_json_body()
            if user_id == admin.id and (payload.get("role", admin.role) != "admin" or payload.get("active") is False):
                raise AuthError("O admin logado não pode remover o próprio acesso admin.")
            user = auth_store.update_user(
                user_id,
                str(payload.get("display_name", "")),
                str(payload.get("role", "user")),
                bool(payload.get("active", True)),
            )
            self._send_json({"user": user.to_public_dict()})
        except (AuthError, ValueError) as exc:
            self._send_json({"detail": str(exc)}, HTTPStatus.BAD_REQUEST)

    def _handle_reset_password(self, path: str) -> None:
        admin = self._require_admin()
        if not admin:
            return
        try:
            user_id = self._user_id_from_admin_path(path)
            temporary_password = generate_temp_password()
            user = auth_store.reset_password(user_id, temporary_password)
            email_sent = False
            email_error = ""
            try:
                email_sender().send_temporary_password(user.email, temporary_password)
                email_sent = True
            except EmailDeliveryError as exc:
                email_error = str(exc)
            self._send_json(
                {
                    "user": user.to_public_dict(),
                    "email_sent": email_sent,
                    "email_error": email_error,
                    "email_delivery_configured": email_sender().configured,
                }
            )
        except (AuthError, ValueError) as exc:
            self._send_json({"detail": str(exc)}, HTTPStatus.BAD_REQUEST)

    def _handle_save_email_config(self) -> None:
        admin = self._require_admin()
        if not admin:
            return
        try:
            config = auth_store.save_email_config(self._read_json_body())
            self._send_json({"config": config, "email_delivery_configured": email_sender().configured})
        except (AuthError, ValueError) as exc:
            self._send_json({"detail": str(exc)}, HTTPStatus.BAD_REQUEST)

    def _handle_test_email_config(self) -> None:
        admin = self._require_admin()
        if not admin:
            return
        try:
            payload = self._read_json_body()
            candidate = auth_store.get_email_config(include_secret=True)
            password = str(payload.get("smtp_password", ""))
            if payload.get("clear_password"):
                candidate["smtp_password"] = ""
            elif password:
                candidate["smtp_password"] = password
            for key in (
                "smtp_host",
                "smtp_port",
                "smtp_username",
                "smtp_from",
                "smtp_use_starttls",
                "smtp_use_ssl",
                "smtp_timeout_seconds",
            ):
                if key in payload:
                    candidate[key] = payload[key]
            EmailSender(settings, candidate).test_connection()
            self._send_json({"ok": True, "detail": "Conexão SMTP validada."})
        except (AuthError, ValueError, EmailDeliveryError) as exc:
            self._send_json({"detail": str(exc)}, HTTPStatus.BAD_REQUEST)

    def _send_json(
        self,
        payload: Dict[str, Any],
        status_code: HTTPStatus = HTTPStatus.OK,
        head_only: bool = False,
        extra_headers: Optional[List[tuple[str, str]]] = None,
    ) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status_code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        for name, value in extra_headers or []:
            self.send_header(name, value)
        self.end_headers()
        if not head_only:
            self.wfile.write(body)

    def _serve_static(self, head_only: bool = False) -> None:
        path = self.path.split("?", 1)[0]
        if path in {"", "/"}:
            target = STATIC_DIR / "index.html"
        elif path.startswith("/static/"):
            target = (STATIC_DIR / path.removeprefix("/static/")).resolve()
            try:
                target.relative_to(STATIC_DIR.resolve())
            except ValueError:
                self._send_json({"detail": "Not found."}, HTTPStatus.NOT_FOUND)
                return
        else:
            self._send_json({"detail": "Not found."}, HTTPStatus.NOT_FOUND)
            return

        if not target.exists() or not target.is_file():
            self._send_json({"detail": "Not found."}, HTTPStatus.NOT_FOUND)
            return

        content_type = mimetypes.guess_type(target.name)[0] or "application/octet-stream"
        body = target.read_bytes()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if not head_only:
            self.wfile.write(body)

    @staticmethod
    def _public_config() -> PublicConfig:
        agent_configured = settings.agent_mode == "mock" or bool(
            settings.agent_http_url or settings.agent_command or settings.openclaw_cli_helper
        )
        return PublicConfig(
            app_name=settings.app_name,
            mode=settings.agent_mode,
            agent_model=settings.agent_model,
            agent_display_name=settings.agent_display_name,
            browser_session_id=settings.openclaw_browser_session_id if settings.openclaw_browser_demo_enabled else "",
            browser_display_name=settings.openclaw_browser_display_name if settings.openclaw_browser_demo_enabled else "",
            agent_http_format=settings.agent_http_format,
            agent_configured=agent_configured,
            command_enabled=settings.enable_agent_command,
            guardrails_enabled=settings.oci_guardrails_enabled,
            guardrails_mode=settings.oci_guardrails_mode,
            guardrails_stages=list(settings.oci_guardrails_stages),
            max_message_chars=settings.max_message_chars,
            audio_input_enabled=settings.audio_input_enabled,
            audio_response_enabled=settings.audio_response_enabled and bool(settings.tts_command),
            max_audio_bytes=settings.max_audio_bytes,
            rate_limit_per_minute=settings.rate_limit_per_minute,
            public_base_url=settings.public_base_url,
        )

    @staticmethod
    def _connection_status() -> Dict[str, Any]:
        if settings.agent_mode == "mock":
            return {"ok": True, "mode": "mock", "detail": DemoHandler._connection_detail("Demo mock mode is active.")}
        if settings.agent_mode == "http":
            if settings.agent_http_format == "openclaw_cli":
                return {
                    "ok": bool(settings.openclaw_cli_helper),
                    "mode": "http",
                    "detail": DemoHandler._connection_detail("OpenClaw CLI helper is configured server-side."),
                }
            return {
                "ok": bool(settings.agent_http_url),
                "mode": "http",
                "detail": DemoHandler._connection_detail("HTTP adapter is configured server-side."),
            }
        return {
            "ok": bool(settings.agent_command and settings.enable_agent_command),
            "mode": "command",
            "detail": DemoHandler._connection_detail(
                "Command adapter is enabled." if settings.enable_agent_command else "Command adapter is disabled."
            ),
        }

    @staticmethod
    def _connection_detail(detail: str) -> str:
        if not settings.oci_guardrails_enabled:
            return detail
        stages = ",".join(settings.oci_guardrails_stages)
        return f"{detail} OCI Guardrails is {settings.oci_guardrails_mode} for {stages}."


def run(host: str, port: int) -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    auth_store.initialize()
    server = ThreadingHTTPServer((host, port), DemoHandler)
    logger.info("Serving Hermes Demo UI on http://%s:%s", host, port)
    server.serve_forever()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", default=8000, type=int)
    args = parser.parse_args()
    run(args.host, args.port)


if __name__ == "__main__":
    main()
