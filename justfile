set shell := ["bash", "-eu", "-o", "pipefail", "-c"]

default:
  @just --list

# Update opencode release pin in nixos/flake.nix
opencode-update version:
  bash scripts/update_opencode_release.sh "{{version}}"

# Update opencode to latest GitHub release
opencode-update-latest:
  bash scripts/update_opencode_release.sh latest
