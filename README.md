# Hermes

## 1. Instale no sistema local

- macOS: [docs/install-macos.md](docs/install-macos.md)
- Linux: [docs/install-linux.md](docs/install-linux.md)
- Windows: [docs/install-windows.md](docs/install-windows.md)

## 2. Configure as credenciais do modelo

```bash
export OCI_RESPONSES_API_KEY="<sua-chave>"
export OCI_RESPONSES_REGION="us-chicago-1"
export OCI_RESPONSES_PROJECT_OCID="<ocid-opcional>"
export OPENAI_BASE_URL="https://inference.generativeai.us-chicago-1.oci.oraclecloud.com/openai/v1"
```

Use `OPENAI_BASE_URL` apenas quando o seu endpoint exigir uma URL diferente.

## 3. Inicialize o Hermes

```bash
hermes init
hermes config validate
hermes doctor
```

Arquivos criados:

```text
~/.hermes/hermes.json
~/.hermes/history.jsonl
~/.hermes/logs/hermes.log
```

## 4. Teste o chat local

```bash
hermes chat "Responda em uma frase se o Hermes esta ativo."
hermes task "Liste tres verificacoes locais antes de executar uma tarefa em OCI."
```

## 5. Crie a instancia OCI worker

```bash
cd infra/terraform/oci-trial-deploy
cp terraform.tfvars.example terraform.tfvars
terraform init
terraform fmt
terraform plan
terraform apply
terraform output ssh_config_entry
```

Adicione o bloco exibido por `ssh_config_entry` ao arquivo `~/.ssh/config` e use o alias `hermes-oci`.

## 6. Valide o worker OCI por SSH

```bash
ssh hermes-oci "mkdir -p ~/hermes-tasks && uname -a"
hermes oci exec --alias hermes-oci -- "pwd && ls -la"
hermes oci exec --alias hermes-oci -- "python3 --version"
```

## 7. Execute tarefas no worker OCI

```bash
hermes oci exec --alias hermes-oci -- "mkdir -p input output"
hermes oci exec --alias hermes-oci -- "echo tarefa-remota > output/status.txt && cat output/status.txt"
```

## 8. Use a UI opcional

```bash
cd ui
cp .env.example .env
./scripts/run_local.sh
```

Acesse `http://127.0.0.1:8000`.

## 9. Gere os artefatos

```bash
infra/terraform/oci-trial-deploy/build-resource-manager-zip.sh
ui/scripts/package_for_oci.sh
```

Arquivos gerados:

```text
infra/terraform/oci-trial-deploy/dist/oci-hermes-resource-manager.zip
ui/dist/hermes-demo-ui.tar.gz
```
