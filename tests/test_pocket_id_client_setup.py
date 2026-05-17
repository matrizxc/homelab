from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest


REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPT_PATH = REPO_ROOT / "packages" / "platform" / "pocket-id" / "files" / "setup-pocket-id-clients.py"


def load_setup_module():
    spec = importlib.util.spec_from_file_location("setup_pocket_id_clients", SCRIPT_PATH)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_existing_private_client_restores_missing_secret_from_vault(monkeypatch):
    module = load_setup_module()
    state = {"clients": {}}
    client = {"id": "gitea-client", "name": "Gitea", "package": "gitea"}

    monkeypatch.setattr(module, "vault_kv_get_value", lambda path, key="value": "vault-secret")
    monkeypatch.setattr(
        module,
        "generate_client_secret",
        lambda client_id: pytest.fail("existing client secret should not rotate"),
    )

    module.ensure_state_entry(state, client, created=False)

    assert state["clients"]["gitea"]["client_secret"] == "vault-secret"


def test_existing_private_client_refuses_implicit_secret_rotation(monkeypatch):
    module = load_setup_module()
    state = {"clients": {}}
    client = {"id": "gitea-client", "name": "Gitea", "package": "gitea"}

    monkeypatch.setattr(module, "vault_kv_get_value", lambda path, key="value": "")
    monkeypatch.setattr(
        module,
        "generate_client_secret",
        lambda client_id: pytest.fail("existing client secret should not rotate"),
    )

    with pytest.raises(RuntimeError, match="Refusing to rotate it automatically"):
        module.ensure_state_entry(state, client, created=False)


def test_new_private_client_generates_initial_secret(monkeypatch):
    module = load_setup_module()
    state = {"clients": {}}
    client = {"id": "gitea-client", "name": "Gitea", "package": "gitea"}

    monkeypatch.setattr(module, "vault_kv_get_value", lambda path, key="value": "")
    monkeypatch.setattr(module, "generate_client_secret", lambda client_id: "new-secret")

    module.ensure_state_entry(state, client, created=True)

    assert state["clients"]["gitea"]["client_secret"] == "new-secret"


def test_oauth2_proxy_cookie_secret_restores_from_vault(monkeypatch):
    module = load_setup_module()
    state = {"clients": {"oauth2-proxy": {"client_secret": "client-secret"}}}
    client = {"id": "oauth2-proxy", "name": "OAuth2 Proxy", "package": "oauth2-proxy"}

    def fake_vault_value(path: str, key: str = "value") -> str:
        if path.endswith("cookie_secret"):
            return "vault-cookie-secret"
        return ""

    monkeypatch.setattr(module, "vault_kv_get_value", fake_vault_value)
    monkeypatch.setattr(module, "cookie_secret", lambda: pytest.fail("cookie secret should restore"))

    module.ensure_state_entry(state, client, created=False)

    assert state["clients"]["oauth2-proxy"]["cookie_secret"] == "vault-cookie-secret"
