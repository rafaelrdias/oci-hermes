# Terraform Hermes OCI Worker

## 1. Gere chave SSH

```bash
mkdir -p "$HOME/.ssh"
ssh-keygen -t ed25519 -C "hermes-oci" -f "$HOME/.ssh/hermes_trial"
cat "$HOME/.ssh/hermes_trial.pub"
```

## 2. Configure variaveis

```bash
cd infra/terraform/oci-trial-deploy
cp terraform.tfvars.example terraform.tfvars
vi terraform.tfvars
```

Preencha:

```hcl
region           = "us-chicago-1"
compartment_ocid = "ocid1.compartment.oc1..example"
ssh_public_key   = "ssh-ed25519 AAAA..."
ssh_allowed_cidr = "203.0.113.10/32"
ssh_config_alias = "hermes-oci"
remote_workdir   = "/home/opc/hermes-tasks"
```

## 3. Aplique

```bash
terraform init
terraform fmt
terraform validate
terraform plan
terraform apply
```

## 4. Configure o alias SSH local

```bash
terraform output ssh_config_entry
```

Copie o bloco para `~/.ssh/config` e substitua `<private-key-file>` por:

```text
~/.ssh/hermes_trial
```

## 5. Valide o worker

```bash
ssh hermes-oci "mkdir -p ~/hermes-tasks && pwd"
hermes oci exec --alias hermes-oci -- "uname -a"
hermes oci exec --alias hermes-oci -- "hermes-worker-ready"
```

## 6. Gerar ZIP para OCI Resource Manager

```bash
./build-resource-manager-zip.sh
```

Envie:

```text
dist/oci-hermes-resource-manager.zip
```

## 7. Executar pela OCI Console

1. Abra **Developer Services**.
2. Abra **Resource Manager**.
3. Abra **Stacks**.
4. Clique em **Create stack**.
5. Escolha **My configuration**.
6. Escolha **.Zip file**.
7. Envie `dist/oci-hermes-resource-manager.zip`.
8. Preencha as variaveis.
9. Clique em **Plan**.
10. Clique em **Apply**.
11. Abra **Outputs**.
12. Configure `ssh_config_entry`.
13. Rode os comandos de validacao.

## 8. Destruir

```bash
terraform destroy
```
