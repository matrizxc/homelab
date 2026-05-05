#!/usr/bin/env python3
from __future__ import annotations

import base64
import json
import os
import pathlib
import secrets
import sys
from typing import Any
from urllib import error, request

CONFIG_PATH = pathlib.Path(__file__).with_suffix(".json")
STATE_PATH = pathlib.Path("/data/pocket-id/generated-clients.json")
API_URL = os.environ.get("POCKET_ID_API_URL", "http://127.0.0.1:1411").rstrip("/")
API_KEY = os.environ.get("POCKET_ID_API_KEY", "").strip()

VAULT_ADDR = os.environ.get("VAULT_ADDR", "").rstrip("/")
VAULT_TOKEN = os.environ.get("VAULT_TOKEN", "").strip()

VAULT_PATH_MAP: dict[str, dict[str, str]] = {
    "actual-budget": {
        "client_id": "data/apps/actual-budget/oidc_client_id",
        "client_secret": "data/apps/actual-budget/oidc_client_secret",
    },
    "immich": {
        "client_id": "data/apps/immich/oidc_client_id",
        "client_secret": "data/apps/immich/oidc_client_secret",
    },
    "gitea": {
        "client_id": "data/apps/gitea/oidc_client_id",
        "client_secret": "data/apps/gitea/oidc_client_secret",
    },
    "sure": {
        "client_id": "data/apps/sure/oidc_client_id",
        "client_secret": "data/apps/sure/oidc_client_secret",
    },
    "opencloud": {
        "client_id": "data/apps/opencloud/oidc_client_id",
        "client_secret": "data/apps/opencloud/oidc_client_secret",
    },
    "vault": {
        "client_id": "data/apps/vault/oidc_client_id",
        "client_secret": "data/apps/vault/oidc_client_secret",
    },
    "oauth2-proxy": {
        "client_id": "data/apps/oauth2-proxy/client_id",
        "client_secret": "data/apps/oauth2-proxy/client_secret",
        "cookie_secret": "data/apps/oauth2-proxy/cookie_secret",
    },
    "proxmox": {
        "client_id": "data/apps/proxmox/oidc_client_id",
        "client_secret": "data/apps/proxmox/oidc_client_secret",
    },
}


class ApiError(RuntimeError):
    def __init__(self, status: int, body: str) -> None:
        super().__init__(f"Pocket ID API returned HTTP {status}: {body}")
        self.status = status
        self.body = body


def load_json(path: pathlib.Path, default: dict[str, Any]) -> dict[str, Any]:
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: pathlib.Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    path.chmod(0o600)


def api_request(method: str, path: str, payload: dict[str, Any] | None = None) -> Any:
    if not API_KEY:
        raise RuntimeError("POCKET_ID_API_KEY is required")

    body = None
    headers = {"X-API-KEY": API_KEY}
    if payload is not None:
        body = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"

    req = request.Request(
        f"{API_URL}{path}",
        data=body,
        headers=headers,
        method=method,
    )
    try:
        with request.urlopen(req, timeout=30) as response:  # noqa: S310
            raw = response.read().decode("utf-8")
    except error.HTTPError as exc:
        raise ApiError(exc.code, exc.read().decode("utf-8")) from exc

    if not raw:
        return None
    return json.loads(raw)


def client_payload(client: dict[str, Any], *, include_id: bool) -> dict[str, Any]:
    payload = {
        "name": client["name"],
        "callbackURLs": client.get("callback_urls", []),
        "logoutCallbackURLs": client.get("logout_callback_urls", []),
        "isPublic": bool(client.get("is_public", False)),
        "pkceEnabled": bool(client.get("pkce_enabled", False)),
        "requiresReauthentication": bool(client.get("requires_reauthentication", False)),
        "launchURL": client.get("launch_url") or None,
        "hasLogo": False,
        "hasDarkLogo": False,
        "isGroupRestricted": False,
    }
    if include_id:
        payload["id"] = client["id"]
        # Only send empty credentials on CREATE so Pocket ID generates the
        # initial secret.  On UPDATE this must be omitted or the API resets
        # the secret, breaking every SSO consumer.
        payload["credentials"] = {}
    return payload


def ensure_client(client: dict[str, Any]) -> bool:
    client_id = client["id"]
    try:
        api_request("GET", f"/api/oidc/clients/{client_id}")
    except ApiError as exc:
        if exc.status != 404:
            raise
        api_request("POST", "/api/oidc/clients", client_payload(client, include_id=True))
        print(f"  Created {client['name']} ({client_id}).")
        return True

    api_request("PUT", f"/api/oidc/clients/{client_id}", client_payload(client, include_id=False))
    print(f"  Updated {client['name']} ({client_id}).")
    return False


def generate_client_secret(client_id: str) -> str:
    response = api_request("POST", f"/api/oidc/clients/{client_id}/secret")
    secret = str((response or {}).get("secret", "")).strip()
    if not secret:
        raise RuntimeError(f"Pocket ID did not return a secret for {client_id}")
    return secret


def cookie_secret() -> str:
    return base64.urlsafe_b64encode(secrets.token_bytes(32)).decode("ascii").rstrip("=")


def vault_kv_put(path: str, data: dict[str, str]) -> None:
    if not VAULT_TOKEN or not VAULT_ADDR:
        return
    payload = json.dumps({"data": data}).encode("utf-8")
    req = request.Request(
        f"{VAULT_ADDR}/v1/homelab/{path}",
        data=payload,
        headers={
            "X-Vault-Token": VAULT_TOKEN,
            "Content-Type": "application/json",
        },
        method="POST",
    )
    try:
        with request.urlopen(req, timeout=10) as response:  # noqa: S310
            response.read()
        print(f"  Written to Vault: homelab/{path}")
    except error.HTTPError as exc:
        print(f"  WARNING: Vault write failed for {path}: HTTP {exc.code}", file=sys.stderr)
    except Exception as exc:
        print(f"  WARNING: Vault write failed for {path}: {exc}", file=sys.stderr)


def vault_kv_get_value(path: str, key: str = "value") -> str:
    if not VAULT_TOKEN or not VAULT_ADDR or not path:
        return ""

    req = request.Request(
        f"{VAULT_ADDR}/v1/homelab/{path}",
        headers={"X-Vault-Token": VAULT_TOKEN},
        method="GET",
    )
    try:
        with request.urlopen(req, timeout=10) as response:  # noqa: S310
            payload = json.loads(response.read().decode("utf-8"))
    except error.HTTPError as exc:
        if exc.code != 404:
            print(f"  WARNING: Vault read failed for {path}: HTTP {exc.code}", file=sys.stderr)
        return ""
    except Exception as exc:
        print(f"  WARNING: Vault read failed for {path}: {exc}", file=sys.stderr)
        return ""

    value = payload.get("data", {}).get("data", {}).get(key, "")
    return str(value).strip()


def ensure_state_entry(state: dict[str, Any], client: dict[str, Any], *, created: bool) -> None:
    clients = state.setdefault("clients", {})
    client_id = client["id"]
    package_name = client.get("package") or client_id
    entry = clients.setdefault(package_name, {})
    entry["client_id"] = client_id

    vault_paths = VAULT_PATH_MAP.get(package_name, {})

    if client.get("is_public", False):
        entry.pop("client_secret", None)
    elif not entry.get("client_secret"):
        vault_secret = vault_kv_get_value(vault_paths.get("client_secret", ""))
        if vault_secret:
            entry["client_secret"] = vault_secret
            print(f"  Restored stored secret for {client['name']} from Vault.")
        elif created:
            entry["client_secret"] = generate_client_secret(client_id)
            print(f"  Generated initial secret for {client['name']}.")
        else:
            vault_path = vault_paths.get("client_secret", "the matching Vault path")
            raise RuntimeError(
                f"No stored secret for existing Pocket ID client {client['name']} ({client_id}). "
                f"Refusing to rotate it automatically; restore {STATE_PATH} or homelab/{vault_path}."
            )

    if package_name == "oauth2-proxy" and not entry.get("cookie_secret"):
        vault_cookie_secret = vault_kv_get_value(vault_paths.get("cookie_secret", ""))
        if vault_cookie_secret:
            entry["cookie_secret"] = vault_cookie_secret
            print("  Restored OAuth2 Proxy cookie secret from Vault.")
        else:
            entry["cookie_secret"] = cookie_secret()
            print("  Generated OAuth2 Proxy cookie secret.")

    # Sync generated values to their individual Vault KV v2 paths.
    if vault_paths and VAULT_TOKEN:
        vault_kv_put(vault_paths["client_id"], {"value": client_id})
        if entry.get("client_secret") and vault_paths.get("client_secret"):
            vault_kv_put(vault_paths["client_secret"], {"value": entry["client_secret"]})
        if entry.get("cookie_secret") and vault_paths.get("cookie_secret"):
            vault_kv_put(vault_paths["cookie_secret"], {"value": entry["cookie_secret"]})


def main() -> int:
    config = load_json(CONFIG_PATH, {"clients": []})
    state = load_json(STATE_PATH, {"version": 1, "clients": {}})
    state["version"] = 1

    clients = config.get("clients", [])
    if not isinstance(clients, list):
        raise RuntimeError(f"{CONFIG_PATH} clients must be a list")

    print(f"Using API:      {API_URL}")
    print(f"Using config:   {CONFIG_PATH}")
    print(f"Using state:    {STATE_PATH}")

    for client in clients:
        if not isinstance(client, dict):
            raise RuntimeError("client entries must be objects")
        if not client.get("id"):
            print(f"Skipping {client.get('name', 'unnamed client')} (missing id).")
            continue
        print(f"Processing {client['name']} ...")
        created = ensure_client(client)
        ensure_state_entry(state, client, created=created)

    write_json(STATE_PATH, state)
    print("Done.")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        raise SystemExit(1)
