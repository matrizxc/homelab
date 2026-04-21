#!/usr/bin/env bash

set -euo pipefail
shopt -s inherit_errexit

usage() {
  cat <<'EOF'
Usage:
  import_nixos_proxmox_template.sh --node <node> --template-vmid <vmid> --artifact <path>

Notes:
  --artifact accepts an exact file path or a glob pattern.
  If using a glob, it must match exactly one file.

Example:
  ./scripts/import_nixos_proxmox_template.sh \
    --node pve \
    --template-vmid 9000 \
    --artifact "result/vzdump-qemu-nixos-template.vma.zst"
EOF
}

NODE=""
TEMPLATE_VMID=""
ARTIFACT=""

resolve_artifact() {
  local artifact_input="$1"

  if [[ "$artifact_input" != *"*"* && "$artifact_input" != *"?"* && "$artifact_input" != *"["* ]]; then
    printf '%s\n' "$artifact_input"
    return
  fi

  local matches=()
  while IFS= read -r match; do
    matches+=("$match")
  done < <(compgen -G "$artifact_input" || true)

  if [[ ${#matches[@]} -eq 0 ]]; then
    echo "Artifact pattern did not match any files: $artifact_input" >&2
    exit 1
  fi

  if [[ ${#matches[@]} -gt 1 ]]; then
    echo "Artifact pattern matched multiple files; use an exact path:" >&2
    for match in "${matches[@]}"; do
      echo "  - $match" >&2
    done
    exit 1
  fi

  printf '%s\n' "${matches[0]}"
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --node)
      if [[ $# -lt 2 ]]; then
        echo "Missing value for --node" >&2
        usage
        exit 1
      fi
      NODE="$2"
      shift 2
      ;;
    --template-vmid)
      if [[ $# -lt 2 ]]; then
        echo "Missing value for --template-vmid" >&2
        usage
        exit 1
      fi
      TEMPLATE_VMID="$2"
      shift 2
      ;;
    --artifact)
      if [[ $# -lt 2 ]]; then
        echo "Missing value for --artifact" >&2
        usage
        exit 1
      fi
      ARTIFACT="$2"
      shift 2
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    *)
      echo "Unknown argument: $1" >&2
      usage
      exit 1
      ;;
  esac
done

if [[ -z "$NODE" || -z "$TEMPLATE_VMID" || -z "$ARTIFACT" ]]; then
  echo "Missing required arguments." >&2
  usage
  exit 1
fi

ARTIFACT="$(resolve_artifact "$ARTIFACT")"

if [[ ! -f "$ARTIFACT" ]]; then
  echo "Artifact not found: $ARTIFACT" >&2
  exit 1
fi

BASENAME="$(basename "$ARTIFACT")"
REMOTE_DUMP_PATH="/var/lib/vz/dump/$BASENAME"

# Escape remote arguments for safe embedding in single-quoted shell strings
_remote_dump_path_escaped=$(printf '%q' "$REMOTE_DUMP_PATH")
_remote_vmid_escaped=$(printf '%q' "$TEMPLATE_VMID")

echo "==> Uploading artifact to Proxmox node $NODE"
scp "$ARTIFACT" "root@$NODE:$REMOTE_DUMP_PATH"

echo "==> Restoring VMID $TEMPLATE_VMID from $REMOTE_DUMP_PATH"
ssh "root@$NODE" "qmrestore ${_remote_dump_path_escaped} ${_remote_vmid_escaped} --unique 1"

echo "==> Converting VMID $TEMPLATE_VMID to template"
ssh "root@$NODE" "qm template ${_remote_vmid_escaped}"

echo "==> Verifying template config"
ssh "root@$NODE" "qm config ${_remote_vmid_escaped}"

cat <<EOF

Template import complete.

Next steps:
1) Ensure terraform/terraform.tfvars has:
   - ssh_public_key_path
   - proxmox_password
2) Run:
   cd terraform
   tofu plan
   tofu apply

EOF
