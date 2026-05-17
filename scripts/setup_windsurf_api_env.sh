#!/usr/bin/env bash
# Populates /etc/windsurf-api.env from HashiCorp Vault.
# Run this on the NixOS host after writing the secrets to Vault.
#
# Prerequisites:
#   - vault-bin installed and on PATH
#   - VAULT_ADDR and VAULT_TOKEN set (or ~/.vault-token exists)
#   - Vault path homelab/data/apps/windsurf-api exists with fields:
#       dashboard_password
#       api_key

set -euo pipefail
shopt -s inherit_errexit

VAULT_ADDR="${VAULT_ADDR:-http://192.168.1.120:8200}"
ENV_FILE="/etc/windsurf-api.env"

echo "Fetching Windsurf API secrets from Vault..."

DASHBOARD_PASSWORD="$(vault kv get -field=dashboard_password homelab/data/apps/windsurf-api)"
API_KEY="$(vault kv get -field=api_key homelab/data/apps/windsurf-api)"

if [[ -z "$DASHBOARD_PASSWORD" || -z "$API_KEY" ]]; then
  echo "ERROR: One or both secrets are empty in Vault." >&2
  echo "Write them first with:" >&2
  echo "  vault kv put homelab/data/apps/windsurf-api dashboard_password=<pw> api_key=<key>" >&2
  exit 1
fi

cat > "$ENV_FILE" <<EOF
DASHBOARD_PASSWORD=${DASHBOARD_PASSWORD}
API_KEY=${API_KEY}
EOF

chmod 600 "$ENV_FILE"
echo "Wrote ${ENV_FILE}"

if systemctl is-active --quiet windsurf-api; then
  echo "Restarting windsurf-api..."
  systemctl restart windsurf-api
  echo "Done."
else
  echo "windsurf-api is not running; start it with: sudo systemctl start windsurf-api"
fi
