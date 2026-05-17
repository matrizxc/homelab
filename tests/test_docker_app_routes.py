from __future__ import annotations

import json

import pytest

from docker_app_routes import (
    DockerAppRouteError,
    build_lock_entry_from_compose,
    compose_data_from_text,
    default_discovery_service,
    dump_lock,
    load_docker_app_route_lock,
    parse_compose_routes,
    route_alias_records,
    routed_compose_services,
)


def test_parse_compose_routes_accepts_supported_traefik_labels():
    compose = compose_data_from_text(
        """
        services:
          app:
            ports:
              - "3210:3210"
            labels:
              - traefik.enable=true
              - traefik.http.routers.app.rule=Host(`chat.${PUBLIC_DOMAIN}`)
              - traefik.http.routers.app.entrypoints=websecure
              - traefik.http.routers.app.tls=true
              - traefik.http.services.app.loadbalancer.server.port=3210
        """,
        "compose.yml",
    )

    routes = parse_compose_routes(compose, "compose.yml")

    assert routes == [
        {
            "compose_service": "app",
            "router": "app",
            "service": "app",
            "service_port": 3210,
            "published_port": 3210,
            "hostnames": ["chat.${PUBLIC_DOMAIN}"],
            "entrypoints": ["websecure"],
            "tls": True,
        }
    ]


def test_parse_compose_routes_skips_traefik_disabled_services():
    compose = compose_data_from_text(
        """
        services:
          app:
            ports:
              - "3210:3210"
            labels:
              - traefik.enable=false
              - traefik.http.routers.app.rule=Host(`chat.${PUBLIC_DOMAIN}`)
              - traefik.http.routers.app.entrypoints=websecure
              - traefik.http.services.app.loadbalancer.server.port=3210
        """,
        "compose.yml",
    )

    assert parse_compose_routes(compose, "compose.yml") == []


def test_parse_compose_routes_rejects_unpublished_backend_port():
    compose = compose_data_from_text(
        """
        services:
          app:
            labels:
              - traefik.enable=true
              - traefik.http.routers.app.rule=Host(`chat.${PUBLIC_DOMAIN}`)
              - traefik.http.routers.app.entrypoints=websecure
              - traefik.http.services.app.loadbalancer.server.port=3210
        """,
        "compose.yml",
    )

    with pytest.raises(DockerAppRouteError, match="must expose host port 3210"):
        parse_compose_routes(compose, "compose.yml")


def test_parse_compose_routes_rejects_unsupported_middlewares():
    compose = compose_data_from_text(
        """
        services:
          app:
            ports:
              - "3210:3210"
            labels:
              - traefik.enable=true
              - traefik.http.routers.app.rule=Host(`chat.${PUBLIC_DOMAIN}`)
              - traefik.http.routers.app.entrypoints=websecure
              - traefik.http.routers.app.middlewares=auth
              - traefik.http.services.app.loadbalancer.server.port=3210
        """,
        "compose.yml",
    )

    with pytest.raises(DockerAppRouteError, match="unsupported middlewares"):
        parse_compose_routes(compose, "compose.yml")


def test_build_lock_entry_from_compose_and_dump_round_trip(tmp_path):
    compose = compose_data_from_text(
        """
        services:
          app:
            ports:
              - "3210:3210"
            labels:
              - traefik.enable=true
              - traefik.http.routers.app.rule=Host(`chat.${PUBLIC_DOMAIN}`)
              - traefik.http.routers.app.entrypoints=websecure
              - traefik.http.routers.app.tls=true
              - traefik.http.services.app.loadbalancer.server.port=3210
        """,
        "compose.yml",
    )
    app_spec = {
        "name": "lobechat",
        "source": "compose_url",
        "compose_url": "https://example.com/compose.yml",
        "sha256": "a" * 64,
    }

    lock_text = dump_lock(
        [build_lock_entry_from_compose("apps", app_spec, compose, "compose.yml")]
    )
    lock_path = tmp_path / "docker-app-route-lock.json"
    lock_path.write_text(lock_text, encoding="utf-8")

    loaded = load_docker_app_route_lock(lock_path)

    assert loaded["apps"][0]["app"] == "lobechat"
    assert loaded["apps"][0]["compose_services"] == ["app"]
    assert loaded["apps"][0]["routes"][0]["published_port"] == 3210


def test_load_docker_app_route_lock_rejects_missing_file(tmp_path):
    missing_path = tmp_path / "docker-app-route-lock.json"

    with pytest.raises(DockerAppRouteError, match="does not exist; run make route-lock"):
        load_docker_app_route_lock(missing_path)


def test_load_docker_app_route_lock_rejects_invalid_json(tmp_path):
    lock_path = tmp_path / "docker-app-route-lock.json"
    lock_path.write_text("{ this is not json", encoding="utf-8")

    with pytest.raises(DockerAppRouteError, match="is not valid JSON"):
        load_docker_app_route_lock(lock_path)


def test_build_lock_entry_tracks_all_compose_services():
    compose = compose_data_from_text(
        """
        services:
          app:
            ports:
              - "3210:3210"
            labels:
              - traefik.enable=true
              - traefik.http.routers.app.rule=Host(`chat.${PUBLIC_DOMAIN}`)
              - traefik.http.routers.app.entrypoints=websecure
              - traefik.http.services.app.loadbalancer.server.port=3210
          db:
            image: postgres:16
        """,
        "compose.yml",
    )

    entry = build_lock_entry_from_compose(
        "apps",
        {
            "name": "chat",
            "source": "git",
            "repo_url": "https://github.com/example/chat",
            "ref": "main",
        },
        compose,
        "compose.yml",
        compose_path="compose.yml",
    )

    assert entry["compose_path"] == "compose.yml"
    assert entry["compose_services"] == ["app", "db"]


def test_default_discovery_service_uses_single_routed_service():
    lock_entry = {
        "compose_services": ["app", "worker"],
        "routes": [
            {
                "compose_service": "app",
                "router": "app",
                "service": "app",
                "service_port": 3210,
                "published_port": 3210,
                "hostnames": ["chat.${PUBLIC_DOMAIN}"],
                "entrypoints": ["websecure"],
                "tls": True,
            }
        ],
    }

    assert routed_compose_services(lock_entry) == ["app"]
    assert default_discovery_service(lock_entry) == "app"


def test_default_discovery_service_returns_none_for_multiple_routed_services():
    lock_entry = {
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

    assert default_discovery_service(lock_entry) is None


def test_route_alias_records_only_generates_internal_aliases():
    lock_data = json.loads(
        """
        {
          "version": 2,
          "apps": [
            {
              "host": "infra",
              "app": "homepage",
              "source": "homelab_template",
              "compose_template": "packages/platform/homepage/compose.yml.j2",
              "compose_services": ["homepage"],
              "routes": [
                {
                  "compose_service": "homepage",
                  "router": "homepage",
                  "service": "homepage",
                  "service_port": 3000,
                  "published_port": 3000,
                  "hostnames": ["home.${PUBLIC_DOMAIN}", "home.${INTERNAL_DOMAIN}"],
                  "entrypoints": ["websecure"],
                  "tls": true
                }
              ]
            }
          ]
        }
        """
    )

    records = route_alias_records(
        lock_data,
        {
            "domain": "internal",
            "dns_server": "192.168.1.120",
            "hosts": {"infra": {"ip": "192.168.1.120"}},
        },
        "example.com",
    )

    assert records == [
        {
            "alias": "home",
            "host": "infra",
            "service": "homepage:homepage",
            "ip": "192.168.1.120",
        }
    ]


def test_route_alias_records_skips_host_alias_and_deduplicates():
    lock_data = {
        "version": 2,
        "apps": [
            {
                "host": "apps",
                "app": "chat",
                "source": "git",
                "repo_url": "https://example.com/chat.git",
                "ref": "main",
                "compose_services": ["chat"],
                "routes": [
                    {
                        "compose_service": "chat",
                        "router": "chat",
                        "service": "chat",
                        "service_port": 3000,
                        "published_port": 3000,
                        "hostnames": [
                            "apps.${INTERNAL_DOMAIN}",
                            "chat.${INTERNAL_DOMAIN}",
                            "chat.${INTERNAL_DOMAIN}",
                        ],
                        "entrypoints": ["websecure"],
                        "tls": True,
                    }
                ],
            }
        ],
    }

    records = route_alias_records(
        lock_data,
        {
            "domain": "internal",
            "dns_server": "192.168.1.120",
            "hosts": {"apps": {"ip": "192.168.1.50"}},
        },
        "example.com",
    )

    assert records == [
        {
            "alias": "chat",
            "host": "apps",
            "service": "chat:chat",
            "ip": "192.168.1.120",
        }
    ]


def test_parse_compose_routes_rejects_port_zero():
    compose = compose_data_from_text(
        """
        services:
          app:
            ports:
              - "3210:3210"
            labels:
              - traefik.enable=true
              - traefik.http.routers.app.rule=Host(`chat.${PUBLIC_DOMAIN}`)
              - traefik.http.routers.app.entrypoints=websecure
              - traefik.http.services.app.loadbalancer.server.port=0
        """,
        "compose.yml",
    )

    with pytest.raises(DockerAppRouteError, match="must declare an explicit positive load balancer port"):
        parse_compose_routes(compose, "compose.yml")


def test_parse_compose_routes_skips_services_without_explicit_traefik_enable():
    compose = compose_data_from_text(
        """
        services:
          app:
            ports:
              - "3210:3210"
            labels:
              - traefik.http.routers.app.rule=Host(`chat.${PUBLIC_DOMAIN}`)
              - traefik.http.routers.app.entrypoints=websecure
              - traefik.http.services.app.loadbalancer.server.port=3210
        """,
        "compose.yml",
    )

    assert parse_compose_routes(compose, "compose.yml") == []
