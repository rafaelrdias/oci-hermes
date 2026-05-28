#!/usr/bin/env bash
set -euo pipefail

alias_name="${HERMES_OCI_SSH_ALIAS:-hermes-oci}"
workdir="${HERMES_OCI_WORKDIR:-~/hermes-tasks}"
timeout_seconds="${HERMES_OCI_SSH_TIMEOUT:-120}"

while [[ $# -gt 0 ]]; do
  case "$1" in
    --alias)
      alias_name="${2:?missing value for --alias}"
      shift 2
      ;;
    --workdir)
      workdir="${2:?missing value for --workdir}"
      shift 2
      ;;
    --timeout)
      timeout_seconds="${2:?missing value for --timeout}"
      shift 2
      ;;
    --)
      shift
      break
      ;;
    *)
      break
      ;;
  esac
done

if [[ "$alias_name" != opc@* && ! "$alias_name" =~ ^[A-Za-z0-9_.:-]{1,80}$ ]]; then
  printf '%s\n' "invalid SSH alias" >&2
  exit 2
fi

if [[ $# -eq 0 ]]; then
  printf '%s\n' "remote command is required" >&2
  exit 2
fi

remote_command="$*"
if [[ "$workdir" == "~" ]]; then
  quoted_workdir='$HOME'
elif [[ "$workdir" == "~/"* ]]; then
  quoted_workdir="\$HOME/$(printf '%q' "${workdir#~/}")"
else
  quoted_workdir="$(printf '%q' "$workdir")"
fi
quoted_command="$(printf '%q' "$remote_command")"

ssh \
  -o BatchMode=yes \
  -o IdentitiesOnly=yes \
  -o StrictHostKeyChecking=accept-new \
  -o ConnectTimeout="$timeout_seconds" \
  "$alias_name" \
  "mkdir -p $quoted_workdir && cd $quoted_workdir && exec bash -lc $quoted_command"
