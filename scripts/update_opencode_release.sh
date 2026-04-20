#!/usr/bin/env bash

set -euo pipefail

usage() {
  cat <<'EOF'
Usage:
  ./scripts/update_opencode_release.sh <version|latest>

Examples:
  ./scripts/update_opencode_release.sh 1.14.19
  ./scripts/update_opencode_release.sh v1.14.19
  ./scripts/update_opencode_release.sh latest

This updates nixos/flake.nix:
  - opencodeVersion
  - opencodeTarballHash
EOF
}

if [[ $# -ne 1 ]]; then
  usage
  exit 1
fi

input_version="$1"

if [[ "$input_version" == "latest" ]]; then
  input_version="$(
    curl -fsSL "https://api.github.com/repos/anomalyco/opencode/releases/latest" \
      | jq -r '.tag_name'
  )"
fi

version="${input_version#v}"

if ! command -v jq >/dev/null 2>&1; then
  echo "jq is required but not installed" >&2
  exit 1
fi

script_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
repo_root="$(cd "$script_dir/.." && pwd)"
flake_path="$repo_root/nixos/flake.nix"

if [[ ! -f "$flake_path" ]]; then
  echo "flake.nix not found at: $flake_path" >&2
  exit 1
fi

url="https://github.com/anomalyco/opencode/releases/download/v${version}/opencode-linux-x64.tar.gz"

hash="$(
  nix store prefetch-file --json "$url" \
    | jq -r '.hash'
)"

if ! grep -Eq 'opencodeVersion[[:space:]]*=[[:space:]]*"' "$flake_path"; then
  echo "Failed to locate opencodeVersion in $flake_path" >&2
  exit 1
fi

if ! grep -Eq 'opencodeTarballHash[[:space:]]*=[[:space:]]*"' "$flake_path"; then
  echo "Failed to locate opencodeTarballHash in $flake_path" >&2
  exit 1
fi

sed -E -i "s|opencodeVersion[[:space:]]*=[[:space:]]*\"[^\"]*\";|opencodeVersion = \"$version\";|" "$flake_path"
sed -E -i "s|opencodeTarballHash[[:space:]]*=[[:space:]]*\"[^\"]*\";|opencodeTarballHash = \"$hash\";|" "$flake_path"

echo "Updated opencode release metadata in nixos/flake.nix"
echo "  version: $version"
echo "  hash:    $hash"
echo
echo "Next steps:"
echo "  1) cd nixos"
echo "  2) sudo nixos-rebuild switch --flake .#nixos"
echo "  3) opencode --version"
