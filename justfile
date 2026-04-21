set shell := ["bash", "-eu", "-o", "pipefail", "-c"]

default:
  @just --list

# Update opencode release pin in nixos/flake.nix
opencode-update version:
  #!/usr/bin/env bash
  set -euo pipefail
  case "$1" in
    latest) ;;
    *[!a-zA-Z0-9.-]*)
      echo "Invalid version: $1" >&2
      echo "Usage: just opencode-update <version|latest>" >&2
      exit 1
      ;;
  esac
  bash scripts/update_opencode_release.sh "$1"

# Update opencode to latest GitHub release
opencode-update-latest:
  bash scripts/update_opencode_release.sh latest
