# Gerar Artefatos Hermes

## 1. Validar Python

```bash
python3 -m unittest discover
PYTHONPYCACHEPREFIX=/private/tmp/oci-hermes-pycache python3 -m compileall -q .
```

## 2. Validar wrappers

```bash
bash -n scripts/hermes-ssh-exec.sh
command -v pwsh >/dev/null && pwsh -NoProfile -Command '$null = [scriptblock]::Create((Get-Content -Raw scripts/hermes-ssh-exec.ps1))' || true
```

## 3. Validar Terraform

```bash
terraform fmt -check -recursive infra/terraform/oci-trial-deploy
terraform fmt -check -recursive ui/infra/terraform
```

## 4. Gerar ZIP do Resource Manager

```bash
infra/terraform/oci-trial-deploy/build-resource-manager-zip.sh
```

Saida:

```text
infra/terraform/oci-trial-deploy/dist/oci-hermes-resource-manager.zip
```

## 5. Gerar pacote da UI opcional

```bash
ui/scripts/package_for_oci.sh
```

Saida:

```text
ui/dist/hermes-demo-ui.tar.gz
```

## 6. Conferir arquivos fora do Git

```bash
find . \( -name '.terraform' -o -name '.DS_Store' -o -name '__pycache__' -o -name '.env' -o -name 'terraform.tfvars' -o -name '*.tfstate' -o -name '*.tfstate.*' \) -print
```
