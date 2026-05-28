# Instalar Hermes no Windows

## 1. Instale dependencias

Abra o PowerShell como usuario normal.

```powershell
winget install --id Python.Python.3.11 -e
winget install --id Git.Git -e
```

Feche e abra o PowerShell novamente.

## 2. Clone o repositorio

```powershell
New-Item -ItemType Directory -Force "$HOME\code" | Out-Null
Set-Location "$HOME\code"
git clone https://github.com/rafaelrdias/oci-hermes.git
Set-Location oci-hermes
```

## 3. Crie o ambiente Python

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
```

## 4. Instale o comando `hermes`

```powershell
New-Item -ItemType Directory -Force "$HOME\bin" | Out-Null
Copy-Item .\bin\hermes.ps1 "$HOME\bin\hermes.ps1" -Force
[Environment]::SetEnvironmentVariable("HERMES_REPO_DIR", (Get-Location).Path, "User")
$env:HERMES_REPO_DIR = (Get-Location).Path
$UserPath = [Environment]::GetEnvironmentVariable("Path", "User")
if ($UserPath -notlike "*$HOME\bin*") {
    [Environment]::SetEnvironmentVariable("Path", "$HOME\bin;$UserPath", "User")
}
$env:Path = "$HOME\bin;$env:Path"
hermes.ps1 --version
```

## 5. Configure o modelo

```powershell
[Environment]::SetEnvironmentVariable("OCI_RESPONSES_API_KEY", "<sua-chave>", "User")
[Environment]::SetEnvironmentVariable("OCI_RESPONSES_REGION", "us-chicago-1", "User")
[Environment]::SetEnvironmentVariable("OCI_RESPONSES_PROJECT_OCID", "<ocid-opcional>", "User")
[Environment]::SetEnvironmentVariable("OPENAI_BASE_URL", "https://inference.generativeai.us-chicago-1.oci.oraclecloud.com/openai/v1", "User")
```

Feche e abra o PowerShell novamente.

## 6. Inicialize

```powershell
hermes.ps1 init
hermes.ps1 config validate
hermes.ps1 doctor
```

## 7. Teste local

```powershell
hermes.ps1 chat "Responda em uma frase se o Hermes esta ativo."
```

## 8. Configure o alias SSH OCI

Edite `$HOME\.ssh\config`:

```sshconfig
Host hermes-oci
  HostName <public_ip>
  User opc
  IdentityFile ~/.ssh/hermes_trial
  IdentitiesOnly yes
  StrictHostKeyChecking accept-new
  UpdateHostKeys no
```

```powershell
ssh hermes-oci "mkdir -p ~/hermes-tasks && pwd"
```

## 9. Execute tarefa remota

```powershell
hermes.ps1 oci exec --alias hermes-oci -- "uname -a"
.\scripts\hermes-ssh-exec.ps1 -Alias hermes-oci -- "pwd && touch ready.txt && ls -la"
```
