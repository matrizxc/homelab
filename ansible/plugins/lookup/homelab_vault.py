from __future__ import annotations

import json
import subprocess
import sys
from collections.abc import Mapping
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:

    class LookupBase:
        pass
else:
    try:
        from ansible.plugins.lookup import LookupBase
    except ImportError:

        class LookupBase:
            pass


class LookupModule(LookupBase):
    def run(
        self, terms: list[str], variables: dict[str, Any] | None = None, **kwargs: Any
    ) -> list[Any]:
        token = str(kwargs.get("token") or "").strip()
        url = str(kwargs.get("url") or "").rstrip("/")
        field = str(kwargs.get("field") or "value")
        fallback = self._normalize_value(kwargs.get("fallback", ""))
        mount = str(kwargs.get("mount") or "homelab").strip("/")

        return [
            self._read_secret(url, token, mount, str(term).strip("/"), field, fallback)
            for term in terms
        ]

    def _normalize_value(self, value: Any) -> Any:
        if value is None:
            return ""
        if isinstance(value, bytes):
            return value.decode("utf-8")
        if isinstance(value, str):
            return str(value)
        if isinstance(value, Mapping):
            return {
                self._normalize_value(key): self._normalize_value(item)
                for key, item in value.items()
            }
        if isinstance(value, list):
            return [self._normalize_value(item) for item in value]
        if isinstance(value, tuple):
            return tuple(self._normalize_value(item) for item in value)
        if isinstance(value, set):
            return {self._normalize_value(item) for item in value}
        return value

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

        try:
            payload = self._fetch_secret_payload(url, token, mount, path)
        except (OSError, subprocess.SubprocessError):
            return fallback

        if payload is None:
            return fallback

        value = payload.get("data", {}).get("data", {}).get(field)
        if value in (None, ""):
            return fallback
        return self._normalize_value(value)

    def _fetch_secret_payload(
        self,
        url: str,
        token: str,
        mount: str,
        path: str,
    ) -> dict[str, Any] | None:
        probe = json.dumps(
            {
                "url": url,
                "token": token,
                "mount": mount,
                "path": path,
            }
        )
        script = """
import json
import sys
from urllib import error, request

payload = json.load(sys.stdin)
req = request.Request(
    f"{payload['url']}/v1/{payload['mount']}/{payload['path']}",
    headers={"X-Vault-Token": payload["token"]},
    method="GET",
)

try:
    with request.urlopen(req, timeout=5) as response:
        raw = response.read().decode("utf-8")
except (error.HTTPError, error.URLError, TimeoutError, OSError):
    sys.exit(0)

try:
    parsed = json.loads(raw)
except ValueError:
    sys.exit(0)

sys.stdout.write(json.dumps(parsed))
"""
        result = subprocess.run(
            [sys.executable, "-c", script],
            input=probe,
            capture_output=True,
            text=True,
            timeout=7,
            check=False,
        )
        if result.returncode != 0:
            return None

        stdout = result.stdout.strip()
        if not stdout:
            return None

        try:
            parsed = json.loads(stdout)
        except ValueError:
            return None

        return parsed if isinstance(parsed, dict) else None
