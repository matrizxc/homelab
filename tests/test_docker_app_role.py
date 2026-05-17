from __future__ import annotations

from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parent.parent


def _load_yaml(path: Path):
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def test_git_source_compose_apps_are_rebuilt_after_source_update():
    tasks = _load_yaml(
        REPO_ROOT / "ansible" / "roles" / "docker-app" / "tasks" / "deploy_app.yml"
    )
    build_task = next(
        task
        for task in tasks
        if task.get("name", "").startswith("Build docker compose argv")
    )
    argv_expression = build_task["set_fact"]["_docker_app_compose_up_argv"]

    assert "_app.source == 'git'" in argv_expression
    assert "['--build']" in argv_expression
    assert argv_expression.index("_app.source == 'git'") < argv_expression.index(
        "_app.compose_flags"
    )


def test_pipefail_shell_tasks_use_bash():
    task_files = [
        REPO_ROOT / "ansible" / "roles" / "docker-app" / "tasks" / "main.yml",
        *sorted((REPO_ROOT / "packages" / "platform").glob("*/pre-deploy.yml")),
        *sorted((REPO_ROOT / "packages" / "apps").glob("*/pre-deploy.yml")),
        *sorted((REPO_ROOT / "packages" / "platform").glob("*/post-deploy.yml")),
        *sorted((REPO_ROOT / "packages" / "apps").glob("*/post-deploy.yml")),
    ]

    offenders = []
    for task_file in task_files:
        for task in _load_yaml(task_file):
            shell = task.get("shell")
            shell_text = shell if isinstance(shell, str) else ""
            if "set -euo pipefail" not in shell_text:
                continue
            executable = task.get("args", {}).get("executable")
            if executable != "/bin/bash":
                offenders.append(
                    f"{task_file.relative_to(REPO_ROOT)}:{task.get('name')}"
                )

    assert offenders == []


def test_immich_restart_runs_after_compose_up():
    pre_deploy = _load_yaml(
        REPO_ROOT / "packages" / "apps" / "immich" / "pre-deploy.yml"
    )
    post_deploy = _load_yaml(
        REPO_ROOT / "packages" / "apps" / "immich" / "post-deploy.yml"
    )

    assert all("docker restart immich_server" not in str(task) for task in pre_deploy)
    restart_task = next(
        task
        for task in post_deploy
        if task.get("command") == "docker restart immich_server"
    )
    assert "_immich_oidc_config is changed" in restart_task["when"]


def test_circles_proxy_requires_resolved_secret_variables():
    package = _load_yaml(
        REPO_ROOT / "packages" / "apps" / "circles-proxy" / "package.yml"
    )

    assert package["secrets"] == [
        "circles_local_api_keys",
        "circles_session_cookie",
        "circles_refresh_cookie",
    ]


def test_package_predeploy_runs_before_required_secret_validation():
    tasks = _load_yaml(
        REPO_ROOT / "ansible" / "roles" / "docker-app" / "tasks" / "deploy_app.yml"
    )
    task_names = [task.get("name", "") for task in tasks]

    predeploy_index = task_names.index(
        "Run package pre-deploy tasks for {{ _app.name }}"
    )
    render_index = task_names.index("Render compose template for {{ _app.name }}")
    validate_index = task_names.index(
        "Validate required package secrets for {{ _app.name }}"
    )

    assert predeploy_index < render_index < validate_index
