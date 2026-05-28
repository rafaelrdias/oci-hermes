# Pos-Deploy Hermes OCI Worker

## 1. Configure SSH

```bash
terraform output ssh_config_entry
vi "$HOME/.ssh/config"
chmod 600 "$HOME/.ssh/config"
chmod 600 "$HOME/.ssh/hermes_trial"
```

## 2. Teste login

```bash
ssh hermes-oci "whoami"
ssh hermes-oci "pwd"
```

## 3. Valide o diretorio de tarefas

```bash
ssh hermes-oci "mkdir -p ~/hermes-tasks && chmod 700 ~/hermes-tasks"
ssh hermes-oci "ls -ld ~/hermes-tasks"
```

## 4. Valide pelo Hermes local

```bash
hermes doctor
hermes oci exec --alias hermes-oci -- "uname -a"
hermes oci exec --alias hermes-oci -- "hermes-worker-ready"
```

## 5. Execute tarefa de teste

```bash
hermes oci exec --alias hermes-oci -- "printf '%s\n' ok > result.txt && cat result.txt"
```

## 6. Leia logs de bootstrap

```bash
ssh hermes-oci "sudo tail -n 200 /var/log/cloud-init-output.log"
```
