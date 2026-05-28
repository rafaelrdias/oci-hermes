param(
    [string]$Alias = $env:HERMES_OCI_SSH_ALIAS,
    [string]$Workdir = $env:HERMES_OCI_WORKDIR,
    [int]$Timeout = 120,
    [Parameter(ValueFromRemainingArguments = $true)]
    [string[]]$Command
)

if ([string]::IsNullOrWhiteSpace($Alias)) {
    $Alias = "hermes-oci"
}

if ([string]::IsNullOrWhiteSpace($Workdir)) {
    $Workdir = "~/hermes-tasks"
}

if ($Alias -notmatch '^[A-Za-z0-9_.:-]{1,80}$') {
    Write-Error "invalid SSH alias"
    exit 2
}

if (-not $Command -or $Command.Count -eq 0) {
    Write-Error "remote command is required"
    exit 2
}

if ($Command[0] -eq "--") {
    if ($Command.Count -eq 1) {
        Write-Error "remote command is required"
        exit 2
    }
    $Command = $Command[1..($Command.Count - 1)]
}

$RemoteCommand = ($Command -join " ")
if ($Workdir -eq "~") {
    $SafeWorkdir = '$HOME'
} elseif ($Workdir.StartsWith("~/")) {
    $Suffix = $Workdir.Substring(2)
    $SafeSuffix = "'" + ($Suffix -replace "'", "'\''") + "'"
    $SafeWorkdir = '$HOME/' + $SafeSuffix
} else {
    $SafeWorkdir = "'" + ($Workdir -replace "'", "'\''") + "'"
}
$SafeCommand = "'" + ($RemoteCommand -replace "'", "'\''") + "'"
$RemoteScript = "mkdir -p $SafeWorkdir && cd $SafeWorkdir && exec bash -lc $SafeCommand"

ssh `
    -o BatchMode=yes `
    -o IdentitiesOnly=yes `
    -o StrictHostKeyChecking=accept-new `
    -o "ConnectTimeout=$Timeout" `
    $Alias `
    $RemoteScript

exit $LASTEXITCODE
