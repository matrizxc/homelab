from __future__ import annotations

import json
from typing import Any
from urllib import error, request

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

        req = request.Request(
            f"{url}/v1/{mount}/{path}",
            headers={"X-Vault-Token": token},
            method="GET",
        )
        try:
            with request.urlopen(req, timeout=5) as response:
                raw = response.read().decode("utf-8")
        except error.HTTPError:
            return fallback
        except error.URLError:
            return fallback

        try:
            payload = json.loads(raw)
        except ValueError:
            return fallback

        value = payload.get("data", {}).get("data", {}).get(field)
        if value in (None, ""):
            return fallback
        return value
