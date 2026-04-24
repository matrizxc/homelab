#!/usr/bin/env python3
"""
Setup script for Pocket ID OIDC clients.

Reads client configuration from a local JSON file and applies it to the
Pocket ID SQLite database. This is idempotent: running it again updates
existing clients in place.
"""

import datetime
import json
import pathlib
import secrets
import sqlite3

import bcrypt

DB_PATH = "/data/pocket-id/pocket-id.db"
CONFIG_PATH = pathlib.Path(__file__).with_suffix(".json")

DEFAULT_CONFIG = {"clients": []}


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


def upsert_client(conn: sqlite3.Connection, client: dict, admin_id: str) -> None:
    c = conn.cursor()
    now = datetime.datetime.now(datetime.timezone.utc).isoformat()

    c.execute("SELECT secret FROM oidc_clients WHERE id = ?", (client["id"],))
    row = c.fetchone()
    configured_secret = str(client.get("secret", "")).strip()
    if configured_secret:
        if row and row[0] and bcrypt.checkpw(configured_secret.encode(), row[0].encode()):
            secret_hash = row[0]
        else:
            secret_hash = bcrypt.hashpw(
                configured_secret.encode(), bcrypt.gensalt(rounds=10)
            ).decode()
            print(f"  Updated secret hash for {client['name']} from config.")
    elif row and row[0]:
        secret_hash = row[0]
    else:
        raw_secret = secrets.token_urlsafe(32)
        secret_hash = bcrypt.hashpw(raw_secret.encode(), bcrypt.gensalt(rounds=10)).decode()
        print(f"  Generated new secret for {client['name']}: {raw_secret}")
        print("  -> Add this to your Ansible vault as appropriate.")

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


def main() -> None:
    print(f"Using database: {DB_PATH}")
    print(f"Using config:   {CONFIG_PATH}")

    config = ensure_config()
    conn = sqlite3.connect(DB_PATH)

    admin_id = get_admin_user_id(conn)
    print(f"Admin user ID:  {admin_id}")

    for client in config["clients"]:
        if not client.get("id"):
            print(f"Skipping {client.get('name', 'unnamed client')} (missing id).")
            continue
        print(f"Processing {client['name']} ...")
        upsert_client(conn, client, admin_id)

    print("\nDone. Current clients:")
    c = conn.cursor()
    c.execute("SELECT name, launch_url FROM oidc_clients ORDER BY name")
    for row in c.fetchall():
        print(f"  {row[0]} -> {row[1]}")


if __name__ == "__main__":
    main()
