# Hermes Demo Console

## 1. Criar ambiente

```bash
cd ui
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
```

## 2. Configurar

```bash
cp .env.example .env
```

Para demo local:

```bash
HERMES_AGENT_MODE=mock
```

Para chamar o Hermes por HTTP local:

```bash
HERMES_AGENT_MODE=http
HERMES_HTTP_URL=http://127.0.0.1:9000/agent/run
HERMES_HTTP_API_KEY=
HERMES_HTTP_FORMAT=generic
HERMES_ALLOW_REMOTE_HTTP=false
```

Para chamar um endpoint OpenAI-compatible local:

```bash
HERMES_AGENT_MODE=http
HERMES_HTTP_URL=http://127.0.0.1:9000/v1
HERMES_HTTP_FORMAT=openai_chat
HERMES_MODEL=xai.grok-4-1-fast-reasoning
HERMES_ALLOW_REMOTE_HTTP=false
```

Para chamar um comando local:

```bash
HERMES_AGENT_MODE=command
HERMES_ENABLE_COMMAND=true
HERMES_COMMAND="python -m hermes.ui_adapter"
```

## 3. Rodar

```bash
./scripts/run_local.sh
```

Abra:

```text
http://127.0.0.1:8000
```

## 4. Testar

```bash
python3 -m unittest discover -s tests
PYTHONPYCACHEPREFIX=/private/tmp/oci-hermes-pycache python3 -m compileall -q app scripts
```

## 5. Empacotar

```bash
./scripts/package_for_oci.sh
```

Saida:

```text
dist/hermes-demo-ui.tar.gz
```
