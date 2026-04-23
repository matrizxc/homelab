#!/usr/bin/env python3
"""
Setup script for Pocket ID OIDC clients.

Reads client configuration from a local JSON file and applies it to the
Pocket ID SQLite database.  This is idempotent: running it again updates
existing clients in place.

Usage (on the infra LXC):
    python3 /opt/pocket-id/scripts/setup-pocket-id-clients.py

The companion config file (setup-pocket-id-clients.json) lives next to this
script and is the single source of truth for client metadata including
launch URLs, callback URLs, PKCE settings, etc.
"""

import json
import sqlite3
import datetime
import pathlib
import bcrypt
import secrets

DB_PATH = "/data/pocket-id/pocket-id.db"
CONFIG_PATH = pathlib.Path(__file__).with_suffix(".json")

# If the config doesn't exist yet, seed it with the known homelab clients.
DEFAULT_CONFIG = {
    "clients": [
        {
            "id": "e881cd2b-f2f9-4595-83e7-c7bcb3b28c56",
            "name": "OpenCloud",
            "callback_urls": ["https://opencloud.1110836.xyz/oidc-callback.html"],
            "launch_url": "https://opencloud.1110836.xyz",
            "is_public": True,
            "pkce_enabled": True
        },
        {
            "id": "ad022846-a0fb-4b65-a891-ce2cd101aa1d",
            "name": "Gitea",
            "callback_urls": ["https://git.1110836.xyz/user/oauth2/pocket-id/callback"],
            "launch_url": "https://git.1110836.xyz",
            "is_public": False,
            "pkce_enabled": False
        },
        {
            "id": "38060de1-be9d-43c8-9e5f-86a8efbebab4",
            "name": "Proxmox",
            "callback_urls": ["https://pve.1110836.xyz"],
            "launch_url": "https://pve.1110836.xyz",
            "is_public": False,
            "pkce_enabled": False
        },
        {
            "id": "98901e95-95f3-473c-bf0b-52d7ad320832",
            "name": "Immich",
            "callback_urls": ["https://immich.1110836.xyz/auth/login"],
            "launch_url": "https://immich.1110836.xyz",
            "is_public": False,
            "pkce_enabled": True
        }
    ]
}


def ensure_config() -> dict:
    if not CONFIG_PATH.exists():
        CONFIG_PATH.write_text(json.dumps(DEFAULT_CONFIG, indent=2))
    return json.loads(CONFIG_PATH.read_text())


def get_admin_user_id(conn: sqlite3.Connection) -> str:
    c = conn.cursor()
    c.execute("SELECT id FROM users WHERE is_admin = 1 LIMIT 1")
    row = c.fetchone()
    if row:
        return row[0]
    raise RuntimeError("No admin user found in Pocket ID database.")


def upsert_client(conn: sqlite3.Connection, client: dict, admin_id: str):
    c = conn.cursor()
    now = datetime.datetime.now(datetime.timezone.utc).isoformat()

    # Preserve existing secret hash if client already exists
    c.execute("SELECT secret FROM oidc_clients WHERE id = ?", (client["id"],))
    row = c.fetchone()
    if row and row[0]:
        secret_hash = row[0]
    else:
        # Generate a new random secret and bcrypt-hash it
        raw_secret = secrets.token_urlsafe(32)
        secret_hash = bcrypt.hashpw(raw_secret.encode(), bcrypt.gensalt(rounds=10)).decode()
        print(f"  Generated new secret for {client['name']}: {raw_secret}")
        print(f"  -> Add this to your Ansible vault as appropriate.")

    c.execute(
        """
        INSERT INTO oidc_clients
        (id, created_at, name, secret, callback_urls, launch_url,
         is_public, pkce_enabled, created_by_id)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(id) DO UPDATE SET
            name=excluded.name,
            secret=excluded.secret,
            callback_urls=excluded.callback_urls,
            launch_url=excluded.launch_url,
            is_public=excluded.is_public,
            pkce_enabled=excluded.pkce_enabled
        """,
        (
            client["id"],
            now,
            client["name"],
            secret_hash,
            json.dumps(client["callback_urls"]),
            client.get("launch_url", ""),
            client.get("is_public", False),
            client.get("pkce_enabled", False),
            admin_id,
        ),
    )
    conn.commit()
    print(f"  Upserted {client['name']} (launch_url={client.get('launch_url')})")


def main():
    print(f"Using database: {DB_PATH}")
    print(f"Using config:   {CONFIG_PATH}")

    config = ensure_config()
    conn = sqlite3.connect(DB_PATH)

    admin_id = get_admin_user_id(conn)
    print(f"Admin user ID:  {admin_id}")

    for client in config["clients"]:
        print(f"Processing {client['name']} ...")
        upsert_client(conn, client, admin_id)

    print("\nDone. Current clients:")
    c = conn.cursor()
    c.execute("SELECT name, launch_url FROM oidc_clients ORDER BY name")
    for row in c.fetchall():
        print(f"  {row[0]} -> {row[1]}")


if __name__ == "__main__":
    main()
