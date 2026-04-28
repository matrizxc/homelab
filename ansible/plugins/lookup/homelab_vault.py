from __future__ import annotations

import json
import subprocess
from typing import Any

from ansible.plugins.lookup import LookupBase


class LookupModule(LookupBase):
    def run(self, terms: list[str], variables: dict[str, Any] | None = None, **kwargs: Any) -> list[Any]:
        token = str(kwargs.get("token") or "").strip()
        url = str(kwargs.get("url") or "").rstrip("/")
        field = str(kwargs.get("field") or "value")
        fallback = kwargs.get("fallback", "")
        mount = str(kwargs.get("mount") or "homelab").strip("/")

        return [
            self._read_secret(url, token, mount, str(term).strip("/"), field, fallback)
            for term in terms
        ]

    def _read_secret(
        self,
        url: str,
        token: str,
        mount: str,
        path: str,
        field: str,
        fallback: Any,
    ) -> Any:
        if not url or not token or token == "ci-placeholder" or not path:
            return fallback

        result = subprocess.run(
            [
                "curl",
                "--fail",
                "--silent",
                "--show-error",
                "--max-time",
                "5",
                "--header",
                "X-Vault-Token: " + token,
                f"{url}/v1/{mount}/{path}",
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        if result.returncode != 0:
            return fallback

        try:
            payload = json.loads(result.stdout)
        except ValueError:
            return fallback

        value = payload.get("data", {}).get("data", {}).get(field)
        if value in (None, ""):
            return fallback
        return value
