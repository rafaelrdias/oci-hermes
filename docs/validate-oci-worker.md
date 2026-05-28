# Validar Worker OCI

## 1. Conferir alias SSH

```bash
ssh -G hermes-oci | grep '^user '
ssh -G hermes-oci | grep '^hostname '
```

## 2. Criar diretorio remoto

```bash
ssh hermes-oci "mkdir -p ~/hermes-tasks && chmod 700 ~/hermes-tasks"
```

## 3. Testar comandos basicos

```bash
hermes oci exec --alias hermes-oci -- "pwd"
hermes oci exec --alias hermes-oci -- "whoami"
hermes oci exec --alias hermes-oci -- "uname -a"
```

## 4. Testar escrita no diretorio de tarefas

```bash
hermes oci exec --alias hermes-oci -- "printf '%s\n' ok > ready.txt && cat ready.txt"
```

## 5. Testar timeout SSH

```bash
HERMES_OCI_WORKDIR="~/hermes-tasks" hermes oci exec --alias hermes-oci --timeout 30 -- "sleep 1 && echo ok"
```
