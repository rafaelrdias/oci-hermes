# Hermes Demo Console

UI em Python para demonstrar um agente OpenClaw no browser, com backend local seguro e uma base Terraform para OCI em Oracle Linux 9.

O runtime local não depende de pacotes de terceiros: usa apenas a biblioteca padrão do Python para facilitar demonstrações offline e reduzir risco de supply chain. Em produção na OCI, o pacote `requirements-prod.txt` instala o SDK oficial da OCI para usar o serviço OCI Generative AI Guardrails.

## Rodar no notebook

```bash
cd ui
cp .env.example .env
./scripts/run_local.sh
```

Acesse `http://127.0.0.1:8000`.

Por padrão o app roda em `OPENCLAW_AGENT_MODE=mock`, útil para palestras sem depender de rede. Para plugar o agente real, use uma das opções abaixo no `.env`.

## Adapter HTTP

```bash
OPENCLAW_AGENT_MODE=http
OPENCLAW_HTTP_URL=http://127.0.0.1:9000/agent/run
OPENCLAW_HTTP_API_KEY=...
OPENCLAW_HTTP_FORMAT=generic
OPENCLAW_ALLOW_REMOTE_HTTP=false
```

O browser nunca chama o agente diretamente. A UI chama o backend, e o backend chama a URL configurada no servidor. HTTP remoto é bloqueado; endpoints remotos exigem HTTPS e `OPENCLAW_ALLOW_REMOTE_HTTP=true`.

Para usar o gateway OpenClaw OpenAI-compatible:

```bash
OPENCLAW_AGENT_MODE=http
OPENCLAW_AGENT_DISPLAY_NAME=Hermes
OPENCLAW_HTTP_URL=http://127.0.0.1:18789/v1
OPENCLAW_HTTP_API_KEY=...
OPENCLAW_HTTP_FORMAT=openai_chat
OPENCLAW_MODEL=openclaw/main
OPENCLAW_ALLOW_REMOTE_HTTP=false
```

No servidor OCI com Hermes, prefira o modo `openclaw_cli`: ele chama um helper
local restrito, executado pelo mesmo usuário `opc` do OpenClaw, para executar `openclaw agent`, grava as sessões em
`/home/opc/.openclaw/agents/hermes/sessions` e usa o STT do OpenClaw antes de
enviar áudio ao agente. O instalador cria o helper em
`/opt/hermes-demo-ui/hermes-ui-helper` com dono `root:opc`.

```bash
OPENCLAW_AGENT_MODE=http
OPENCLAW_HTTP_FORMAT=openclaw_cli
OPENCLAW_CLI_HELPER=/opt/hermes-demo-ui/hermes-ui-helper
OPENCLAW_CLI_AGENT_ID=hermes
OPENCLAW_CLI_USE_SUDO=false
OPENCLAW_CLI_TIMEOUT_SECONDS=180
OPENCLAW_STT_TIMEOUT_SECONDS=120
OPENCLAW_BROWSER_DEMO_ENABLED=true
OPENCLAW_BROWSER_SESSION_ID=browser-demo
OPENCLAW_BROWSER_DISPLAY_NAME="Browser Demo"
```

Com `OPENCLAW_BROWSER_DEMO_ENABLED=true`, a UI usa uma sessão estável
`browser-demo` e marca o store do OpenClaw com `origin.provider=webchat` e
`displayName=Browser Demo`. Isso faz as trocas do browser aparecerem como uma
conversa separada no Chat do Control UI, sem misturar com o WhatsApp.

Formato enviado para o agente:

```json
{
  "message": "texto do usuário",
  "session_id": "demo-...",
  "scenario_id": "oci-architecture",
  "controls": {
    "temperature": 0.2,
    "audio_response": true
  },
  "source": "hermes-demo-ui"
}
```

Quando o usuário grava áudio no browser, o backend valida MIME type e tamanho antes de encaminhar para o adapter. Em `openclaw_cli`, o backend grava o áudio em `/tmp`, chama `openclaw infer audio transcribe --json` pelo helper e envia a transcrição ao Hermes como uma sessão OpenClaw normal. Para o gateway OpenAI-compatible legado, o áudio é enviado como parte `input_audio`; se o gateway recusar áudio mas houver texto/transcrição, o backend faz fallback seguro para texto.

```bash
AUDIO_INPUT_ENABLED=true
MAX_AUDIO_BYTES=5000000
OPENCLAW_AUDIO_RESPONSE_ENABLED=true
OPENCLAW_AUDIO_RESPONSE_FORMAT=wav
OPENCLAW_TTS_COMMAND=/opt/hermes-demo-ui/elevenlabs-tts
OPENCLAW_TTS_OUTPUT_FORMAT=opus
```

Quando o Hermes retorna `[[tts:...]]`, o backend sintetiza esse texto com o mesmo provedor TTS configurado no OpenClaw e devolve o áudio para o browser reproduzir. A fala não é gerada pelo `speechSynthesis` do navegador.

## Adapter por comando local

```bash
OPENCLAW_AGENT_MODE=command
OPENCLAW_ENABLE_COMMAND=true
OPENCLAW_COMMAND="/usr/local/bin/openclaw-agent --json"
```

O comando recebe o payload JSON por `stdin`; o backend executa com `shell=False`, timeout, allowlist de variáveis de ambiente e sem interpolation de shell.

## OCI Generative AI Guardrails

O backend pode avaliar entrada e saída com `ApplyGuardrails` antes e depois do agente OpenClaw. A configuração é server-side; a UI apenas exibe o estado da política e não permite desativar guardrails pelo browser quando `OCI_GUARDRAILS_ENABLED=true`.

```bash
OCI_GUARDRAILS_ENABLED=true
OCI_GUARDRAILS_MODE=block
OCI_GUARDRAILS_STAGES=input,output
OCI_GUARDRAILS_AUTH=instance_principal
OCI_GUARDRAILS_COMPARTMENT_OCID=ocid1.compartment.oc1..example
OCI_GUARDRAILS_REGION=sa-saopaulo-1
OCI_GUARDRAILS_LANGUAGE_CODE=pt-BR
OCI_GUARDRAILS_FAIL_CLOSED=true
```

Por padrão a camada ativa content moderation e prompt injection para português. PII detection fica desativado porque a documentação OCI informa suporte apenas para inglês; para demos em inglês, habilite:

```bash
OCI_GUARDRAILS_ENABLE_PII=true
OCI_GUARDRAILS_PII_TYPES=PERSON,EMAIL,TELEPHONE_NUMBER
```

Em `block`, qualquer finding bloqueia a entrada ou substitui a saída por uma mensagem segura. Em `monitor`, a execução segue e o trace registra os achados sem exibir o texto sensível detectado.

## Segurança aplicada no MVP

- Segredos ficam no backend por variáveis de ambiente, não no browser.
- Guardrails OCI opcionais em entrada e saída, com fail-closed para produção.
- CSP, `X-Frame-Options`, `nosniff`, `Referrer-Policy` e `Permissions-Policy`; microfone é permitido somente para a própria origem.
- Proteção básica de origem para chamadas mutáveis.
- Limite de tamanho de prompt, validação de áudio de entrada, limite de áudio de saída e rate limit em memória por IP.
- Bloqueio de URL remota por padrão para reduzir risco de SSRF.
- Comando local desabilitado por padrão e executado sem shell.
- Integração OpenClaw CLI feita por helper root-owned com allowlist de ações, ids validados e arquivo de áudio restrito a `/tmp`/`/var/tmp`.
- Nginx e systemd endurecidos na base OCI.

## Terraform OCI / OL9

Arquivos em `infra/terraform` criam:

- Compartimento opcional.
- VCN, subnet pública, internet gateway, route table e security list.
- Instância Compute com Oracle Linux 9.
- Cloud-init com Python venv, SDK OCI de produção, Nginx, systemd service e firewall.
- Dynamic group e policies opcionais para Vault, Object Storage e OCI Generative AI Guardrails.

Exemplo:

```bash
cd infra/terraform
cp terraform.tfvars.example terraform.tfvars
terraform init
terraform plan
terraform apply
```

Para empacotar o app:

```bash
cd ui
./scripts/package_for_oci.sh
```

Depois suba `dist/hermes-demo-ui.tar.gz` para Object Storage e defina:

```hcl
app_source_mode = "archive"
app_archive_url = "https://objectstorage.<region>.oraclecloud.com/n/<namespace>/b/<bucket>/o/hermes-demo-ui.tar.gz"
```

Para produção exposta à internet, adicione TLS antes de demos externas. A base atual abre HTTP para validação inicial; o caminho recomendado é terminar TLS em Load Balancer/Certificate Service ou configurar certificado no Nginx e liberar `allowed_https_cidrs`.

### Postura recomendada para produção

- Use `ssh_allowed_cidr` e `allowed_http_cidrs` restritos ao seu IP, VPN ou load balancer.
- Prefira `create_compartment=true` para isolar a dynamic group do workload.
- Mantenha `guardrails_enabled=true`, `guardrails_mode="block"` e `guardrails_fail_closed=true`.
- Use Vault para segredos do OpenClaw quando o adapter HTTP exigir credenciais.
- Coloque TLS antes de tráfego externo de cliente ou palestra pública.

### Referências OCI

- Guardrails for OCI Generative AI: https://docs.oracle.com/en-us/iaas/Content/generative-ai/guardrails.htm
- Python SDK `GenerativeAiInferenceClient.apply_guardrails`: https://docs.oracle.com/en-us/iaas/tools/python/latest/api/generative_ai_inference/client/oci.generative_ai_inference.GenerativeAiInferenceClient.html
