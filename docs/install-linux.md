# Instalar Hermes no Linux

## 1. Instale dependencias

Ubuntu/Debian:

```bash
sudo apt update
sudo apt install -y python3.11 python3.11-venv git openssh-client
```

Fedora/RHEL:

```bash
sudo dnf install -y python3.11 git openssh-clients
```

## 2. Clone o repositorio

```bash
mkdir -p "$HOME/code"
cd "$HOME/code"
git clone https://github.com/rafaelrdias/oci-hermes.git
cd oci-hermes
```

## 3. Crie o ambiente Python

```bash
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
```

## 4. Instale o comando `hermes`

```bash
mkdir -p "$HOME/bin"
ln -sf "$PWD/bin/hermes" "$HOME/bin/hermes"
grep -q 'export PATH="$HOME/bin:$PATH"' "$HOME/.bashrc" || printf '%s\n' 'export PATH="$HOME/bin:$PATH"' >> "$HOME/.bashrc"
export PATH="$HOME/bin:$PATH"
hermes --version
```

## 5. Configure o modelo

```bash
export OCI_RESPONSES_API_KEY="<sua-chave>"
export OCI_RESPONSES_REGION="us-chicago-1"
export OCI_RESPONSES_PROJECT_OCID="<ocid-opcional>"
export OPENAI_BASE_URL="https://inference.generativeai.us-chicago-1.oci.oraclecloud.com/openai/v1"
```

Para persistir:

```bash
printf '%s\n' 'export OCI_RESPONSES_API_KEY="<sua-chave>"' >> "$HOME/.bashrc"
printf '%s\n' 'export OCI_RESPONSES_REGION="us-chicago-1"' >> "$HOME/.bashrc"
```

## 6. Inicialize

```bash
hermes init
hermes config validate
hermes doctor
```

## 7. Teste local

```bash
hermes chat "Responda em uma frase se o Hermes esta ativo."
```

## 8. Configure o alias SSH OCI

```sshconfig
Host hermes-oci
  HostName <public_ip>
  User opc
  IdentityFile ~/.ssh/hermes_trial
  IdentitiesOnly yes
  StrictHostKeyChecking accept-new
  UpdateHostKeys no
```

```bash
chmod 600 "$HOME/.ssh/hermes_trial"
ssh hermes-oci "mkdir -p ~/hermes-tasks && pwd"
```

## 9. Execute tarefa remota

```bash
hermes oci exec --alias hermes-oci -- "uname -a"
hermes oci exec --alias hermes-oci -- "pwd && touch ready.txt && ls -la"
```
