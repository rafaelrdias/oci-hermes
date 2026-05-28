# Configuracao Hermes

## 1. Arquivos locais

```text
~/.hermes/hermes.json
~/.hermes/history.jsonl
~/.hermes/logs/hermes.log
```

## 2. Variaveis

```bash
export OCI_RESPONSES_API_KEY="<sua-chave>"
export OCI_RESPONSES_REGION="us-chicago-1"
export OCI_RESPONSES_PROJECT_OCID="<ocid-opcional>"
export OPENAI_BASE_URL="https://inference.generativeai.us-chicago-1.oci.oraclecloud.com/openai/v1"
export HERMES_OCI_SSH_ALIAS="hermes-oci"
export HERMES_OCI_WORKDIR="~/hermes-tasks"
```

## 3. Comandos locais

```bash
hermes init
hermes config validate
hermes doctor
hermes chat "mensagem"
hermes task "tarefa"
```

## 4. Comandos OCI por SSH

```bash
ssh hermes-oci "mkdir -p ~/hermes-tasks"
hermes oci exec --alias hermes-oci -- "uname -a"
hermes oci exec --alias hermes-oci -- "pwd && ls -la"
```

## 5. Templates Hermes

```text
config/hermes/identity.md
config/hermes/guidelines.md
```
