#!/usr/bin/env bash
set -euo pipefail

APP_ARCHIVE="${1:-/tmp/hermes-demo-ui.tar.gz}"
APP_BASE="/opt/hermes-demo-ui"
RELEASE_ID="$(date +%Y%m%d%H%M%S)"
RELEASE_DIR="$APP_BASE/releases/$RELEASE_ID"
APP_ENV="/etc/hermes-demo-ui/app.env"

if [ -f "$APP_ENV" ]; then
  while IFS='=' read -r key value; do
    case "$key" in
      APP_NAME|PUBLIC_BASE_URL|OPENCLAW_AGENT_MODE|OPENCLAW_AGENT_DISPLAY_NAME|OPENCLAW_HTTP_URL|OPENCLAW_HTTP_API_KEY|OPENCLAW_HTTP_FORMAT|OPENCLAW_MODEL|OPENCLAW_ALLOW_REMOTE_HTTP|OPENCLAW_AUDIO_RESPONSE_ENABLED|OPENCLAW_AUDIO_RESPONSE_FORMAT|OPENCLAW_AUDIO_VOICE|OPENCLAW_CLI_HELPER|OPENCLAW_CLI_AGENT_ID|OPENCLAW_CLI_USE_SUDO|OPENCLAW_CLI_TIMEOUT_SECONDS|OPENCLAW_STT_TIMEOUT_SECONDS|OPENCLAW_BROWSER_DEMO_ENABLED|OPENCLAW_BROWSER_SESSION_ID|OPENCLAW_BROWSER_DISPLAY_NAME|OPENCLAW_BROWSER_CHANNEL|OPENCLAW_BROWSER_TARGET|OPENCLAW_BROWSER_ACCOUNT_ID|OPENCLAW_SESSION_STORE_PATH|OPENCLAW_WORKSPACE_DIR|OPENCLAW_TTS_COMMAND|OPENCLAW_TTS_OUTPUT_FORMAT|OPENCLAW_TTS_TIMEOUT_SECONDS|OPENCLAW_TTS_MAX_CHARS|VOICE_FRIENDLY_TEXT_ENABLED|AUTH_ENABLED|AUTH_DB_PATH|AUTH_SESSION_SECRET|AUTH_SESSION_HOURS|AUTH_COOKIE_NAME|AUTH_BOOTSTRAP_ADMIN_EMAIL|AUTH_BOOTSTRAP_ADMIN_PASSWORD_HASH|AUTH_PASSWORD_MIN_LENGTH|SMTP_HOST|SMTP_PORT|SMTP_USERNAME|SMTP_PASSWORD|SMTP_FROM|SMTP_USE_STARTTLS|SMTP_USE_SSL|SMTP_TIMEOUT_SECONDS|OPENCLAW_ENABLE_COMMAND|AGENT_TIMEOUT_SECONDS|MAX_MESSAGE_CHARS|AUDIO_INPUT_ENABLED|MAX_AUDIO_BYTES|RATE_LIMIT_PER_MINUTE|ALLOWED_ORIGINS|LOG_SENSITIVE_VALUES|ELEVENLABS_API_KEY|OCI_GUARDRAILS_ENABLED|OCI_GUARDRAILS_MODE|OCI_GUARDRAILS_STAGES|OCI_GUARDRAILS_AUTH|OCI_GUARDRAILS_COMPARTMENT_OCID|OCI_GUARDRAILS_REGION|OCI_GUARDRAILS_SERVICE_ENDPOINT|OCI_GUARDRAILS_LANGUAGE_CODE|OCI_GUARDRAILS_FAIL_CLOSED|OCI_GUARDRAILS_TIMEOUT_SECONDS|OCI_GUARDRAILS_ENABLE_CONTENT_MODERATION|OCI_GUARDRAILS_CONTENT_CATEGORIES|OCI_GUARDRAILS_ENABLE_PROMPT_INJECTION|OCI_GUARDRAILS_ENABLE_PII|OCI_GUARDRAILS_PII_TYPES)
        printf -v "$key" '%s' "$value"
        ;;
    esac
  done <"$APP_ENV"
fi

APP_NAME="${APP_NAME:-Hermes Demo Console}"
PUBLIC_BASE_URL="${PUBLIC_BASE_URL:-https://langfuse.ai-lad.com/hermes-ui/}"
ALLOWED_ORIGINS="${ALLOWED_ORIGINS:-https://langfuse.ai-lad.com}"
OPENCLAW_AGENT_MODE="${OPENCLAW_AGENT_MODE:-mock}"
OPENCLAW_AGENT_DISPLAY_NAME="${OPENCLAW_AGENT_DISPLAY_NAME:-Hermes}"
OPENCLAW_HTTP_URL="${OPENCLAW_HTTP_URL:-}"
OPENCLAW_HTTP_API_KEY="${OPENCLAW_HTTP_API_KEY:-}"
OPENCLAW_HTTP_FORMAT="${OPENCLAW_HTTP_FORMAT:-generic}"
OPENCLAW_MODEL="${OPENCLAW_MODEL:-openclaw/main}"
OPENCLAW_ALLOW_REMOTE_HTTP="${OPENCLAW_ALLOW_REMOTE_HTTP:-false}"
OPENCLAW_AUDIO_RESPONSE_ENABLED="${OPENCLAW_AUDIO_RESPONSE_ENABLED:-true}"
OPENCLAW_AUDIO_RESPONSE_FORMAT="${OPENCLAW_AUDIO_RESPONSE_FORMAT:-wav}"
OPENCLAW_AUDIO_VOICE="${OPENCLAW_AUDIO_VOICE:-alloy}"
OPENCLAW_CLI_HELPER="${OPENCLAW_CLI_HELPER:-$APP_BASE/hermes-ui-helper}"
OPENCLAW_CLI_AGENT_ID="${OPENCLAW_CLI_AGENT_ID:-hermes}"
OPENCLAW_CLI_USE_SUDO="${OPENCLAW_CLI_USE_SUDO:-false}"
OPENCLAW_CLI_TIMEOUT_SECONDS="${OPENCLAW_CLI_TIMEOUT_SECONDS:-180}"
OPENCLAW_STT_TIMEOUT_SECONDS="${OPENCLAW_STT_TIMEOUT_SECONDS:-120}"
OPENCLAW_BROWSER_DEMO_ENABLED="${OPENCLAW_BROWSER_DEMO_ENABLED:-true}"
OPENCLAW_BROWSER_SESSION_ID="${OPENCLAW_BROWSER_SESSION_ID:-browser-demo}"
OPENCLAW_BROWSER_DISPLAY_NAME="${OPENCLAW_BROWSER_DISPLAY_NAME:-Browser Demo}"
OPENCLAW_BROWSER_CHANNEL="${OPENCLAW_BROWSER_CHANNEL:-webchat}"
OPENCLAW_BROWSER_TARGET="${OPENCLAW_BROWSER_TARGET:-browser-demo}"
OPENCLAW_BROWSER_ACCOUNT_ID="${OPENCLAW_BROWSER_ACCOUNT_ID:-browser-demo}"
OPENCLAW_SESSION_STORE_PATH="${OPENCLAW_SESSION_STORE_PATH:-}"
OPENCLAW_WORKSPACE_DIR="${OPENCLAW_WORKSPACE_DIR:-/home/opc/.openclaw/workspace-hermes}"
OPENCLAW_TTS_COMMAND="${OPENCLAW_TTS_COMMAND:-}"
OPENCLAW_TTS_OUTPUT_FORMAT="${OPENCLAW_TTS_OUTPUT_FORMAT:-opus}"
OPENCLAW_TTS_TIMEOUT_SECONDS="${OPENCLAW_TTS_TIMEOUT_SECONDS:-120}"
OPENCLAW_TTS_MAX_CHARS="${OPENCLAW_TTS_MAX_CHARS:-4000}"
VOICE_FRIENDLY_TEXT_ENABLED="${VOICE_FRIENDLY_TEXT_ENABLED:-true}"
AUTH_ENABLED="${AUTH_ENABLED:-true}"
AUTH_DB_PATH="${AUTH_DB_PATH:-/home/opc/.openclaw/hermes-ui-auth.sqlite3}"
AUTH_SESSION_SECRET="${AUTH_SESSION_SECRET:-}"
AUTH_SESSION_HOURS="${AUTH_SESSION_HOURS:-12}"
AUTH_COOKIE_NAME="${AUTH_COOKIE_NAME:-hermes_ui_session}"
AUTH_BOOTSTRAP_ADMIN_EMAIL="${AUTH_BOOTSTRAP_ADMIN_EMAIL:-rafael.dias@oracle.com}"
if [ "$AUTH_BOOTSTRAP_ADMIN_EMAIL" = "raafel.dias@oracle.com" ]; then
  AUTH_BOOTSTRAP_ADMIN_EMAIL="rafael.dias@oracle.com"
fi
AUTH_BOOTSTRAP_ADMIN_PASSWORD="${AUTH_BOOTSTRAP_ADMIN_PASSWORD:-}"
AUTH_BOOTSTRAP_ADMIN_PASSWORD_HASH="${AUTH_BOOTSTRAP_ADMIN_PASSWORD_HASH:-}"
AUTH_PASSWORD_MIN_LENGTH="${AUTH_PASSWORD_MIN_LENGTH:-10}"
SMTP_HOST="${SMTP_HOST:-}"
SMTP_PORT="${SMTP_PORT:-587}"
SMTP_USERNAME="${SMTP_USERNAME:-}"
SMTP_PASSWORD="${SMTP_PASSWORD:-}"
SMTP_FROM="${SMTP_FROM:-}"
SMTP_USE_STARTTLS="${SMTP_USE_STARTTLS:-true}"
SMTP_USE_SSL="${SMTP_USE_SSL:-false}"
SMTP_TIMEOUT_SECONDS="${SMTP_TIMEOUT_SECONDS:-10}"
OPENCLAW_ENABLE_COMMAND="${OPENCLAW_ENABLE_COMMAND:-false}"
AGENT_TIMEOUT_SECONDS="${AGENT_TIMEOUT_SECONDS:-45}"
MAX_MESSAGE_CHARS="${MAX_MESSAGE_CHARS:-4000}"
AUDIO_INPUT_ENABLED="${AUDIO_INPUT_ENABLED:-true}"
MAX_AUDIO_BYTES="${MAX_AUDIO_BYTES:-5000000}"
RATE_LIMIT_PER_MINUTE="${RATE_LIMIT_PER_MINUTE:-60}"
LOG_SENSITIVE_VALUES="${LOG_SENSITIVE_VALUES:-false}"
OCI_GUARDRAILS_ENABLED="${OCI_GUARDRAILS_ENABLED:-false}"
OCI_GUARDRAILS_MODE="${OCI_GUARDRAILS_MODE:-block}"
OCI_GUARDRAILS_STAGES="${OCI_GUARDRAILS_STAGES:-input,output}"
OCI_GUARDRAILS_AUTH="${OCI_GUARDRAILS_AUTH:-instance_principal}"
OCI_GUARDRAILS_COMPARTMENT_OCID="${OCI_GUARDRAILS_COMPARTMENT_OCID:-}"
OCI_GUARDRAILS_REGION="${OCI_GUARDRAILS_REGION:-sa-saopaulo-1}"
OCI_GUARDRAILS_SERVICE_ENDPOINT="${OCI_GUARDRAILS_SERVICE_ENDPOINT:-}"
OCI_GUARDRAILS_LANGUAGE_CODE="${OCI_GUARDRAILS_LANGUAGE_CODE:-pt-BR}"
OCI_GUARDRAILS_FAIL_CLOSED="${OCI_GUARDRAILS_FAIL_CLOSED:-true}"
OCI_GUARDRAILS_TIMEOUT_SECONDS="${OCI_GUARDRAILS_TIMEOUT_SECONDS:-20}"
OCI_GUARDRAILS_ENABLE_CONTENT_MODERATION="${OCI_GUARDRAILS_ENABLE_CONTENT_MODERATION:-true}"
OCI_GUARDRAILS_CONTENT_CATEGORIES="${OCI_GUARDRAILS_CONTENT_CATEGORIES:-OVERALL,BLOCKLIST}"
OCI_GUARDRAILS_ENABLE_PROMPT_INJECTION="${OCI_GUARDRAILS_ENABLE_PROMPT_INJECTION:-true}"
OCI_GUARDRAILS_ENABLE_PII="${OCI_GUARDRAILS_ENABLE_PII:-false}"
OCI_GUARDRAILS_PII_TYPES="${OCI_GUARDRAILS_PII_TYPES:-PERSON,EMAIL,TELEPHONE_NUMBER}"
ELEVENLABS_API_KEY="${ELEVENLABS_API_KEY:-}"

case "$OPENCLAW_CLI_HELPER" in
  "$APP_BASE"/*) ;;
  *) OPENCLAW_CLI_HELPER="$APP_BASE/hermes-ui-helper" ;;
esac

if [ "$OPENCLAW_AGENT_MODE" = "http" ] && [ "$OPENCLAW_HTTP_FORMAT" = "openai_chat" ]; then
  OPENCLAW_HTTP_FORMAT="openclaw_cli"
fi

if [ ! -f "$APP_ARCHIVE" ]; then
  printf 'Archive not found: %s\n' "$APP_ARCHIVE" >&2
  exit 1
fi

id hermesui >/dev/null 2>&1 || useradd --system --create-home --home-dir "$APP_BASE" --shell /sbin/nologin hermesui
mkdir -p "$APP_BASE/releases" /etc/hermes-demo-ui /etc/nginx/default.d
mkdir -p "$(dirname "$AUTH_DB_PATH")"
chown opc:opc "$(dirname "$AUTH_DB_PATH")"
mkdir -p "$RELEASE_DIR"
chown root:root "$APP_BASE" "$APP_BASE/releases"
chmod 0755 "$APP_BASE" "$APP_BASE/releases"
tar -xzf "$APP_ARCHIVE" -C "$RELEASE_DIR"
chown -R hermesui:hermesui "$RELEASE_DIR"

if [ -z "$AUTH_SESSION_SECRET" ]; then
  AUTH_SESSION_SECRET="$(python3 -c 'import secrets; print(secrets.token_urlsafe(48))')"
fi

if [ -z "$AUTH_BOOTSTRAP_ADMIN_PASSWORD_HASH" ] && [ -n "$AUTH_BOOTSTRAP_ADMIN_PASSWORD" ]; then
  AUTH_BOOTSTRAP_ADMIN_PASSWORD_HASH="$(
    PYTHONPATH="$RELEASE_DIR" \
    AUTH_BOOTSTRAP_ADMIN_EMAIL="$AUTH_BOOTSTRAP_ADMIN_EMAIL" \
    AUTH_BOOTSTRAP_ADMIN_PASSWORD="$AUTH_BOOTSTRAP_ADMIN_PASSWORD" \
    AUTH_PASSWORD_MIN_LENGTH="$AUTH_PASSWORD_MIN_LENGTH" \
    python3 - <<'PY'
import os
from app.auth import hash_password, validate_password_strength

password = os.environ["AUTH_BOOTSTRAP_ADMIN_PASSWORD"]
email = os.environ.get("AUTH_BOOTSTRAP_ADMIN_EMAIL", "")
minimum = int(os.environ.get("AUTH_PASSWORD_MIN_LENGTH", "10"))
validate_password_strength(password, email, minimum)
print(hash_password(password))
PY
  )"
fi

if [ -x /home/opc/bin/elevenlabs-tts ]; then
  install -o root -g opc -m 0750 /home/opc/bin/elevenlabs-tts "$APP_BASE/elevenlabs-tts"
  if [ -z "$OPENCLAW_TTS_COMMAND" ]; then
    OPENCLAW_TTS_COMMAND="$APP_BASE/elevenlabs-tts"
  fi
fi

if [ -f "$RELEASE_DIR/scripts/voice_friendly_text.py" ]; then
  install -o root -g opc -m 0755 "$RELEASE_DIR/scripts/voice_friendly_text.py" "$APP_BASE/voice-friendly-text"
  install -o root -g opc -m 0755 "$RELEASE_DIR/scripts/voice_friendly_text.py" /home/opc/bin/voice-friendly-text
  if [ -f /home/opc/bin/elevenlabs-tts ] && ! grep -q 'voice-friendly-text' /home/opc/bin/elevenlabs-tts; then
    cp /home/opc/bin/elevenlabs-tts "/home/opc/bin/elevenlabs-tts.bak-voice-$(date +%Y%m%d%H%M%S)"
    python3 - <<'PY'
from pathlib import Path
path = Path("/home/opc/bin/elevenlabs-tts")
text = path.read_text(encoding="utf-8")
needle = 'TEXT="${2:?missing text}"\n'
insert = '''TEXT="${2:?missing text}"

NORMALIZER="/home/opc/bin/voice-friendly-text"
if [ -x "$NORMALIZER" ]; then
  TEXT="$("$NORMALIZER" -- <<<"$TEXT")"
fi
'''
if needle in text and "voice-friendly-text" not in text:
    path.write_text(text.replace(needle, insert, 1), encoding="utf-8")
PY
    chown opc:opc /home/opc/bin/elevenlabs-tts
    chmod 0750 /home/opc/bin/elevenlabs-tts
  fi
fi

cat >"$OPENCLAW_CLI_HELPER" <<'EOF'
#!/usr/bin/env bash
set -euo pipefail

export HOME=/home/opc
export PATH=/home/opc/.npm-global/bin:/usr/local/bin:/usr/bin:/bin

OPENCLAW_BIN="${OPENCLAW_BIN:-/home/opc/.npm-global/bin/openclaw}"
if [ ! -x "$OPENCLAW_BIN" ]; then
  OPENCLAW_BIN="$(command -v openclaw || true)"
fi
if [ -z "${OPENCLAW_BIN:-}" ] || [ ! -x "$OPENCLAW_BIN" ]; then
  printf 'OpenClaw CLI was not found.\n' >&2
  exit 127
fi

valid_id_re='^[A-Za-z0-9_.:-]{1,80}$'
action="${1:-}"

case "$action" in
  transcribe)
    if [ "$#" -ne 2 ]; then
      printf 'Usage: %s transcribe <audio-file>\n' "$0" >&2
      exit 2
    fi
    audio_file="$2"
    case "$audio_file" in
      /tmp/*|/var/tmp/*) ;;
      *)
        printf 'Audio file must be under /tmp or /var/tmp.\n' >&2
        exit 2
        ;;
    esac
    if [ ! -f "$audio_file" ]; then
      printf 'Audio file was not found.\n' >&2
      exit 2
    fi
    exec "$OPENCLAW_BIN" infer audio transcribe --file "$audio_file" --json
    ;;
  agent)
    if [ "$#" -ne 3 ]; then
      printf 'Usage: %s agent <agent-id> <session-id>\n' "$0" >&2
      exit 2
    fi
    agent_id="$2"
    session_id="$3"
    if [[ ! "$agent_id" =~ $valid_id_re ]] || [[ ! "$session_id" =~ $valid_id_re ]]; then
      printf 'Invalid agent or session id.\n' >&2
      exit 2
    fi
    message="$(cat)"
    if [ -z "$message" ]; then
      printf 'Message is required.\n' >&2
      exit 2
    fi
    if [ "${#message}" -gt 20000 ]; then
      printf 'Message is too large.\n' >&2
      exit 2
    fi
    exec "$OPENCLAW_BIN" agent --agent "$agent_id" --session-id "$session_id" --message "$message" --json --timeout 180
    ;;
  *)
    printf 'Unsupported helper action.\n' >&2
    exit 2
    ;;
esac
EOF
chown root:opc "$OPENCLAW_CLI_HELPER"
chmod 0750 "$OPENCLAW_CLI_HELPER"
if [ "$OPENCLAW_CLI_USE_SUDO" = "true" ]; then
  chown root:hermesui "$OPENCLAW_CLI_HELPER"
  cat >/etc/sudoers.d/hermes-demo-ui-openclaw <<EOF
Defaults:hermesui !requiretty
hermesui ALL=(opc) NOPASSWD: $OPENCLAW_CLI_HELPER *
EOF
  chmod 0440 /etc/sudoers.d/hermes-demo-ui-openclaw
  visudo -cf /etc/sudoers.d/hermes-demo-ui-openclaw >/dev/null
else
  rm -f /etc/sudoers.d/hermes-demo-ui-openclaw
fi

if [ -z "$ELEVENLABS_API_KEY" ] && [ -f /home/opc/.openclaw/openclaw.json ]; then
  ELEVENLABS_API_KEY="$(python3 - <<'PY'
import json
from pathlib import Path
path = Path("/home/opc/.openclaw/openclaw.json")
try:
    data = json.loads(path.read_text())
except Exception:
    print("")
else:
    print(data.get("env", {}).get("ELEVENLABS_API_KEY", ""))
PY
)"
fi

sudo -u hermesui /usr/bin/python3 -m venv "$RELEASE_DIR/.venv"
sudo -u hermesui "$RELEASE_DIR/.venv/bin/python" -m pip install --upgrade pip wheel
if [ -f "$RELEASE_DIR/requirements-prod.txt" ]; then
  sudo -u hermesui "$RELEASE_DIR/.venv/bin/python" -m pip install --requirement "$RELEASE_DIR/requirements-prod.txt"
else
  sudo -u hermesui "$RELEASE_DIR/.venv/bin/python" -m pip install --requirement "$RELEASE_DIR/requirements.txt"
fi

chown -R root:root "$RELEASE_DIR"
find "$RELEASE_DIR" -type d -exec chmod 0755 {} +
find "$RELEASE_DIR" -type f -exec chmod u=rw,go=r {} +
find "$RELEASE_DIR/.venv/bin" -type f -exec chmod u=rwx,go=rx {} +
ln -sfn "$RELEASE_DIR" "$APP_BASE/current"
chown -h root:root "$APP_BASE/current"

cat >"$APP_ENV" <<EOF
APP_NAME=$APP_NAME
PUBLIC_BASE_URL=$PUBLIC_BASE_URL
OPENCLAW_AGENT_MODE=$OPENCLAW_AGENT_MODE
OPENCLAW_AGENT_DISPLAY_NAME=$OPENCLAW_AGENT_DISPLAY_NAME
OPENCLAW_HTTP_URL=$OPENCLAW_HTTP_URL
OPENCLAW_HTTP_API_KEY=$OPENCLAW_HTTP_API_KEY
OPENCLAW_HTTP_FORMAT=$OPENCLAW_HTTP_FORMAT
OPENCLAW_MODEL=$OPENCLAW_MODEL
OPENCLAW_ALLOW_REMOTE_HTTP=$OPENCLAW_ALLOW_REMOTE_HTTP
OPENCLAW_AUDIO_RESPONSE_ENABLED=$OPENCLAW_AUDIO_RESPONSE_ENABLED
OPENCLAW_AUDIO_RESPONSE_FORMAT=$OPENCLAW_AUDIO_RESPONSE_FORMAT
OPENCLAW_AUDIO_VOICE=$OPENCLAW_AUDIO_VOICE
OPENCLAW_CLI_HELPER=$OPENCLAW_CLI_HELPER
OPENCLAW_CLI_AGENT_ID=$OPENCLAW_CLI_AGENT_ID
OPENCLAW_CLI_USE_SUDO=$OPENCLAW_CLI_USE_SUDO
OPENCLAW_CLI_TIMEOUT_SECONDS=$OPENCLAW_CLI_TIMEOUT_SECONDS
OPENCLAW_STT_TIMEOUT_SECONDS=$OPENCLAW_STT_TIMEOUT_SECONDS
OPENCLAW_BROWSER_DEMO_ENABLED=$OPENCLAW_BROWSER_DEMO_ENABLED
OPENCLAW_BROWSER_SESSION_ID=$OPENCLAW_BROWSER_SESSION_ID
OPENCLAW_BROWSER_DISPLAY_NAME=$OPENCLAW_BROWSER_DISPLAY_NAME
OPENCLAW_BROWSER_CHANNEL=$OPENCLAW_BROWSER_CHANNEL
OPENCLAW_BROWSER_TARGET=$OPENCLAW_BROWSER_TARGET
OPENCLAW_BROWSER_ACCOUNT_ID=$OPENCLAW_BROWSER_ACCOUNT_ID
OPENCLAW_SESSION_STORE_PATH=$OPENCLAW_SESSION_STORE_PATH
OPENCLAW_WORKSPACE_DIR=$OPENCLAW_WORKSPACE_DIR
OPENCLAW_TTS_COMMAND=$OPENCLAW_TTS_COMMAND
OPENCLAW_TTS_OUTPUT_FORMAT=$OPENCLAW_TTS_OUTPUT_FORMAT
OPENCLAW_TTS_TIMEOUT_SECONDS=$OPENCLAW_TTS_TIMEOUT_SECONDS
OPENCLAW_TTS_MAX_CHARS=$OPENCLAW_TTS_MAX_CHARS
VOICE_FRIENDLY_TEXT_ENABLED=$VOICE_FRIENDLY_TEXT_ENABLED
AUTH_ENABLED=$AUTH_ENABLED
AUTH_DB_PATH=$AUTH_DB_PATH
AUTH_SESSION_SECRET=$AUTH_SESSION_SECRET
AUTH_SESSION_HOURS=$AUTH_SESSION_HOURS
AUTH_COOKIE_NAME=$AUTH_COOKIE_NAME
AUTH_BOOTSTRAP_ADMIN_EMAIL=$AUTH_BOOTSTRAP_ADMIN_EMAIL
AUTH_BOOTSTRAP_ADMIN_PASSWORD_HASH=$AUTH_BOOTSTRAP_ADMIN_PASSWORD_HASH
AUTH_PASSWORD_MIN_LENGTH=$AUTH_PASSWORD_MIN_LENGTH
SMTP_HOST=$SMTP_HOST
SMTP_PORT=$SMTP_PORT
SMTP_USERNAME=$SMTP_USERNAME
SMTP_PASSWORD=$SMTP_PASSWORD
SMTP_FROM=$SMTP_FROM
SMTP_USE_STARTTLS=$SMTP_USE_STARTTLS
SMTP_USE_SSL=$SMTP_USE_SSL
SMTP_TIMEOUT_SECONDS=$SMTP_TIMEOUT_SECONDS
OPENCLAW_ENABLE_COMMAND=$OPENCLAW_ENABLE_COMMAND
AGENT_TIMEOUT_SECONDS=$AGENT_TIMEOUT_SECONDS
MAX_MESSAGE_CHARS=$MAX_MESSAGE_CHARS
AUDIO_INPUT_ENABLED=$AUDIO_INPUT_ENABLED
MAX_AUDIO_BYTES=$MAX_AUDIO_BYTES
RATE_LIMIT_PER_MINUTE=$RATE_LIMIT_PER_MINUTE
ALLOWED_ORIGINS=$ALLOWED_ORIGINS
LOG_SENSITIVE_VALUES=$LOG_SENSITIVE_VALUES
ELEVENLABS_API_KEY=$ELEVENLABS_API_KEY
OCI_GUARDRAILS_ENABLED=$OCI_GUARDRAILS_ENABLED
OCI_GUARDRAILS_MODE=$OCI_GUARDRAILS_MODE
OCI_GUARDRAILS_STAGES=$OCI_GUARDRAILS_STAGES
OCI_GUARDRAILS_AUTH=$OCI_GUARDRAILS_AUTH
OCI_GUARDRAILS_COMPARTMENT_OCID=$OCI_GUARDRAILS_COMPARTMENT_OCID
OCI_GUARDRAILS_REGION=$OCI_GUARDRAILS_REGION
OCI_GUARDRAILS_SERVICE_ENDPOINT=$OCI_GUARDRAILS_SERVICE_ENDPOINT
OCI_GUARDRAILS_LANGUAGE_CODE=$OCI_GUARDRAILS_LANGUAGE_CODE
OCI_GUARDRAILS_FAIL_CLOSED=$OCI_GUARDRAILS_FAIL_CLOSED
OCI_GUARDRAILS_TIMEOUT_SECONDS=$OCI_GUARDRAILS_TIMEOUT_SECONDS
OCI_GUARDRAILS_ENABLE_CONTENT_MODERATION=$OCI_GUARDRAILS_ENABLE_CONTENT_MODERATION
OCI_GUARDRAILS_CONTENT_CATEGORIES=$OCI_GUARDRAILS_CONTENT_CATEGORIES
OCI_GUARDRAILS_ENABLE_PROMPT_INJECTION=$OCI_GUARDRAILS_ENABLE_PROMPT_INJECTION
OCI_GUARDRAILS_ENABLE_PII=$OCI_GUARDRAILS_ENABLE_PII
OCI_GUARDRAILS_PII_TYPES=$OCI_GUARDRAILS_PII_TYPES
EOF
chmod 0600 "$APP_ENV"
chown root:root "$APP_ENV"

cat >/etc/systemd/system/hermes-demo-ui.service <<'EOF'
[Unit]
Description=Hermes Demo UI
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=opc
Group=opc
WorkingDirectory=/opt/hermes-demo-ui/current
EnvironmentFile=/etc/hermes-demo-ui/app.env
Environment=PYTHONDONTWRITEBYTECODE=1
ExecStart=/opt/hermes-demo-ui/current/.venv/bin/python -m app.server --host 127.0.0.1 --port 8000
Restart=on-failure
RestartSec=3
NoNewPrivileges=true
CapabilityBoundingSet=
PrivateDevices=true
PrivateTmp=true
ProtectSystem=strict
ProtectHome=false
ReadWritePaths=/tmp /var/tmp /home/opc/.openclaw
ProtectControlGroups=true
ProtectKernelModules=true
ProtectKernelTunables=true
RestrictSUIDSGID=true
RestrictRealtime=true
SystemCallArchitectures=native
LockPersonality=true

[Install]
WantedBy=multi-user.target
EOF

cat >/etc/nginx/default.d/hermes-demo-ui.conf <<'EOF'
location = /hermes-ui {
  return 301 /hermes-ui/;
}

location /hermes-ui/ {
  proxy_pass http://127.0.0.1:8000/;
  proxy_http_version 1.1;
  proxy_set_header Host $host;
  proxy_set_header X-Real-IP $remote_addr;
  proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
  proxy_set_header X-Forwarded-Proto $scheme;
  proxy_set_header X-Forwarded-Prefix /hermes-ui;
  proxy_read_timeout 120s;
}
EOF

setsebool -P httpd_can_network_connect 1 >/dev/null 2>&1 || true
systemctl daemon-reload
systemctl enable --now hermes-demo-ui
systemctl restart hermes-demo-ui
nginx -t
systemctl reload nginx

for attempt in 1 2 3 4 5; do
  if curl -fsS http://127.0.0.1:8000/health; then
    break
  fi
  if [ "$attempt" = "5" ]; then
    printf 'Service did not answer /health after %s attempts.\n' "$attempt" >&2
    exit 1
  fi
  sleep 1
done
printf '\nInstalled release %s at %s\n' "$RELEASE_ID" "$PUBLIC_BASE_URL"
