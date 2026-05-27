# Inventario Hermes OCI

Use este template depois do deploy para registrar o estado real do ambiente sem copiar segredos.

## Resumo Executivo

- Host remoto:
- Sistema operacional:
- Usuario operacional: `opc`
- Runtime: OpenClaw Gateway como `systemd --user`
- Agente principal: `hermes`
- Gateway: `127.0.0.1:18789`
- UI Hermes: `127.0.0.1:8000` ou caminho publico `/hermes-ui/`
- Observabilidade/Langfuse:
- Data da auditoria:

## Acesso SSH

- Alias local:
- Hostname/IP:
- Chave:
- LocalForward usado:

## Runtime OpenClaw

- Versao OpenClaw:
- Node.js:
- npm:
- Unit user-level:
- EnvironmentFile:
- Workspace Hermes: `/home/opc/.openclaw/workspace-hermes`
- Agent dir Hermes: `/home/opc/.openclaw/agents/hermes/agent`
- Plugins habilitados:

## Modelos

- Principal: `oci-grok41r-web`
- Provider/modelo: `oci-responses-grok-web/xai.grok-4-1-fast-reasoning`
- Fallback: `oci-gptoss`
- Web search: `duckduckgo`

## UI Hermes

- Unit systemd:
- WorkingDirectory:
- EnvironmentFile:
- Nginx path:
- Health check:
- Auth DB:

## Portas

- Publicas:
- Loopback:
- Firewalld:

## Variaveis Com Segredo

Liste somente nomes de variaveis, nunca valores:

- `OCI_RESPONSES_API_KEY`
- `OPENAI_API_KEY`
- `OPENCLAW_GATEWAY_TOKEN`
- outras:

## Validacoes

```bash
openclaw --version
openclaw config validate
openclaw gateway status
openclaw agents list --json
openclaw models list --status-plain
openclaw infer web providers --json
openclaw agent --agent hermes --message "Responda em uma frase se o Hermes esta ativo." --json
curl -fsS http://127.0.0.1:8000/health
```

## Pontos de Atencao

- Segredos em arquivos locais:
- Superficie publica nao intencional:
- Backup/retencao:
- Proximas acoes:
