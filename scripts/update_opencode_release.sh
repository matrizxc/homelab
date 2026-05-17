#!/usr/bin/env bash

set -euo pipefail
shopt -s inherit_errexit

usage() {
  cat <<'EOF'
Usage:
  ./scripts/update_opencode_release.sh <version|latest>

Examples:
  ./scripts/update_opencode_release.sh latest
  ./scripts/update_opencode_release.sh v1.14.19
  ./scripts/update_opencode_release.sh 1.14.19

This updates the opencode flake input in nixos/flake.lock.
  latest   — track the default branch (github:anomalyco/opencode)
  vX.Y.Z   — pin to a specific release tag
EOF
}

if [[ $# -ne 1 ]]; then
  usage
  exit 1
fi

input_version="$1"

script_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
repo_root="$(cd "$script_dir/.." && pwd)"
flake_dir="$repo_root/nixos"
flake_nix="$flake_dir/flake.nix"

if [[ ! -f "$flake_nix" ]]; then
  echo "flake.nix not found at: $flake_nix" >&2
  exit 1
fi

if [[ "$input_version" == "latest" ]]; then
  new_url='opencode.url = "github:anomalyco/opencode";'
  sed -E -i.bak "s|opencode\.url = \"github:anomalyco/opencode(/[^\"]*)?\";|$new_url|" "$flake_nix"
  rm -f "$flake_nix.bak"

  if ! grep -Fq "$new_url" "$flake_nix"; then
    echo "Failed to reset opencode.url to default branch in $flake_nix" >&2
    exit 1
  fi

  (cd "$flake_dir" && nix flake update opencode)
  echo "Updated opencode to latest default branch"
else
  version="${input_version#v}"
  tag="v${version}"
  new_url="opencode.url = \"github:anomalyco/opencode/${tag}\";"

  sed -E -i.bak "s|opencode\.url = \"github:anomalyco/opencode(/[^\"]*)?\";|$new_url|" "$flake_nix"
  rm -f "$flake_nix.bak"

  if ! grep -Fq "$new_url" "$flake_nix"; then
    echo "Failed to pin opencode.url to ${tag} in $flake_nix" >&2
    exit 1
  fi

  (cd "$flake_dir" && nix flake lock)
  echo "Pinned opencode to release ${tag}"
fi

echo
echo "Next steps:"
echo "  1) git diff -- nixos/flake.nix nixos/flake.lock"
echo "  2) cd nixos"
echo "  3) sudo nixos-rebuild switch --flake .#nixos"
echo "  4) opencode --version"
