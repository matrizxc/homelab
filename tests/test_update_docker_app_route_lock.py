from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from update_docker_app_route_lock import (  # pyright: ignore[reportMissingImports]
    build_lock_entry,
    resolve_git_compose_path,
    validate_lock_data,
)
from docker_app_routes import DockerAppRouteError, sha256_text


def _init_git_repo(tmp_path: Path, files: dict[str, str]) -> Path:
    repo = tmp_path / "repo"
    repo.mkdir()
    for relative_path, content in files.items():
        target = repo / relative_path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")

    subprocess.run(["git", "init", "-b", "main"], cwd=repo, check=True)
    subprocess.run(["git", "config", "user.email", "tests@example.com"], cwd=repo, check=True)
    subprocess.run(["git", "config", "user.name", "Tests"], cwd=repo, check=True)
    subprocess.run(["git", "add", "."], cwd=repo, check=True)
    subprocess.run(
        ["git", "-c", "commit.gpgsign=false", "commit", "-m", "initial"],
        cwd=repo,
        check=True,
    )
    return repo


def test_resolve_git_compose_path_autodetects_single_candidate(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()
    (repo / "compose.yml").write_text("services: {}\n", encoding="utf-8")

    compose_path = resolve_git_compose_path(
        repo,
        {"name": "app", "source": "git", "repo_url": "https://example.com/repo.git", "ref": "main"},
        context="apps/app",
    )

    assert compose_path == "compose.yml"


def test_resolve_git_compose_path_rejects_ambiguous_default_candidates(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()
    (repo / "compose.yml").write_text("services: {}\n", encoding="utf-8")
    (repo / "docker-compose.yml").write_text("services: {}\n", encoding="utf-8")

    with pytest.raises(DockerAppRouteError, match="multiple compose candidates"):
        resolve_git_compose_path(
            repo,
            {"name": "app", "source": "git", "repo_url": "https://example.com/repo.git", "ref": "main"},
            context="apps/app",
        )


def test_build_lock_entry_for_git_autodetects_compose_path_and_services(tmp_path):
    repo = _init_git_repo(
        tmp_path,
        {
            "compose.yaml": """
            services:
              gitea:
                image: gitea/gitea:1.24
                ports:
                  - "3000:3000"
                labels:
                  - traefik.enable=true
                  - traefik.http.routers.gitea.rule=Host(`git.${PUBLIC_DOMAIN}`)
                  - traefik.http.routers.gitea.entrypoints=websecure
                  - traefik.http.routers.gitea.tls=true
                  - traefik.http.services.gitea.loadbalancer.server.port=3000
              postgres:
                image: postgres:16
            """,
        },
    )

    entry = build_lock_entry(
        "gitea",
        {
            "name": "gitea",
            "source": "git",
            "repo_url": str(repo),
            "ref": "HEAD",
        },
        {
            "hosts": {
                "gitea": {
                    "group": "apps",
                    "ip": "192.168.1.115",
                    "services": {},
                }
            }
        },
        {},
    )

    assert entry["compose_path"] == "compose.yaml"
    assert entry["compose_services"] == ["gitea", "postgres"]
    assert entry["routes"][0]["compose_service"] == "gitea"


def test_build_lock_entry_for_compose_url_verifies_sha256(monkeypatch):
    compose_text = """
    services:
      app:
        ports:
          - "3210:3210"
        labels:
          - traefik.enable=true
          - traefik.http.routers.app.rule=Host(`chat.${PUBLIC_DOMAIN}`)
          - traefik.http.routers.app.entrypoints=websecure
          - traefik.http.services.app.loadbalancer.server.port=3210
    """

    monkeypatch.setattr(
        "update_docker_app_route_lock.fetch_text",
        lambda url: compose_text,
    )

    entry = build_lock_entry(
        "apps",
        {
            "name": "lobechat",
            "source": "compose_url",
            "compose_url": "https://example.com/compose.yml",
            "sha256": sha256_text(compose_text),
        },
        {"hosts": {"apps": {"group": "apps", "ip": "192.168.1.50", "services": {}}}},
        {},
    )

    assert entry["compose_services"] == ["app"]


def test_validate_lock_data_requires_discovery_service_for_multi_route_app():
    config = {
        "hosts": {
            "infra": {
                "ansible_roles": ["homepage"],
                "docker_app": [
                    {
                        "name": "stack",
                        "source": "git",
                        "repo_url": "https://example.com/stack.git",
                        "ref": "main",
                    }
                ],
                "services": {},
            }
        }
    }
    lock_data = {
        "version": 2,
        "apps": [
            {
                "host": "infra",
                "app": "stack",
                "source": "git",
                "repo_url": "https://example.com/stack.git",
                "ref": "main",
                "compose_path": "compose.yml",
                "compose_services": ["api", "frontend"],
                "routes": [
                    {
                        "compose_service": "api",
                        "router": "api",
                        "service": "api",
                        "service_port": 8080,
                        "published_port": 8080,
                        "hostnames": ["api.${PUBLIC_DOMAIN}"],
                        "entrypoints": ["websecure"],
                        "tls": True,
                    },
                    {
                        "compose_service": "frontend",
                        "router": "frontend",
                        "service": "frontend",
                        "service_port": 3000,
                        "published_port": 3000,
                        "hostnames": ["app.${PUBLIC_DOMAIN}"],
                        "entrypoints": ["websecure"],
                        "tls": True,
                    },
                ],
            }
        ],
    }

    with pytest.raises(DockerAppRouteError, match="must declare discovery_service"):
        validate_lock_data(config, lock_data)


def test_validate_lock_data_accepts_single_route_without_discovery_service():
    config = {
        "hosts": {
            "infra": {
                "ansible_roles": ["homepage"],
                "docker_app": [
                    {
                        "name": "stack",
                        "source": "git",
                        "repo_url": "https://example.com/stack.git",
                        "ref": "main",
                    }
                ],
                "services": {},
            }
        }
    }
    lock_data = {
        "version": 2,
        "apps": [
            {
                "host": "infra",
                "app": "stack",
                "source": "git",
                "repo_url": "https://example.com/stack.git",
                "ref": "main",
                "compose_path": "compose.yml",
                "compose_services": ["app", "db"],
                "routes": [
                    {
                        "compose_service": "app",
                        "router": "app",
                        "service": "app",
                        "service_port": 3000,
                        "published_port": 3000,
                        "hostnames": ["app.${PUBLIC_DOMAIN}"],
                        "entrypoints": ["websecure"],
                        "tls": True,
                    }
                ],
            }
        ],
    }

    validate_lock_data(config, lock_data)


def test_validate_lock_data_accepts_homepage_role_as_string():
    config = {
        "hosts": {
            "infra": {
                "ansible_roles": "homepage",
                "docker_app": [
                    {
                        "name": "stack",
                        "source": "git",
                        "repo_url": "https://example.com/stack.git",
                        "ref": "main",
                    }
                ],
                "services": {},
            }
        }
    }
    lock_data = {
        "version": 2,
        "apps": [
            {
                "host": "infra",
                "app": "stack",
                "source": "git",
                "repo_url": "https://example.com/stack.git",
                "ref": "main",
                "compose_path": "compose.yml",
                "compose_services": ["app", "db"],
                "routes": [
                    {
                        "compose_service": "app",
                        "router": "app",
                        "service": "app",
                        "service_port": 3000,
                        "published_port": 3000,
                        "hostnames": ["app.${PUBLIC_DOMAIN}"],
                        "entrypoints": ["websecure"],
                        "tls": True,
                    }
                ],
            }
        ],
    }

    validate_lock_data(config, lock_data)


def test_validate_lock_data_rejects_ambiguous_homepage_hosts():
    config = {
        "hosts": {
            "infra-a": {
                "ansible_roles": ["homepage"],
                "docker_app": [{"name": "app", "source": "compose_url"}],
                "services": {},
            },
            "infra-b": {
                "ansible_roles": ["homepage"],
                "services": {},
            },
        }
    }
    lock_data = {"version": 2, "apps": []}

    with pytest.raises(DockerAppRouteError, match="exactly one Homepage host"):
        validate_lock_data(config, lock_data)
