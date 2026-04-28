from __future__ import annotations

from pathlib import Path

import yaml


REPO_ROOT = Path(__file__).resolve().parent.parent


def test_git_source_compose_apps_are_rebuilt_after_source_update():
    tasks = yaml.safe_load(
        (REPO_ROOT / "ansible" / "roles" / "docker-app" / "tasks" / "deploy_app.yml")
        .read_text(encoding="utf-8")
    )
    build_task = next(
        task for task in tasks if task.get("name", "").startswith("Build docker compose argv")
    )
    argv_expression = build_task["set_fact"]["_docker_app_compose_up_argv"]

    assert "_app.source == 'git'" in argv_expression
    assert "['--build']" in argv_expression
    assert argv_expression.index("_app.source == 'git'") < argv_expression.index("_app.compose_flags")
