SHELL := /bin/bash

ROOT_DIR := $(CURDIR)
TMP_DIR := $(ROOT_DIR)/.tmp
ANSIBLE_LOCAL_TEMP := $(TMP_DIR)/ansible-local

# Use uv run locally (venv), fall back to python3 -m pytest in CI where pip installs pytest
PYTEST := $(shell command -v uv >/dev/null 2>&1 && echo uv run pytest || echo python3 -m pytest)

.PHONY: docs docs-check test validate

docs:
	python3 scripts/render_homelab_docs.py

docs-check:
	python3 scripts/render_homelab_docs.py --check

test:
	$(PYTEST) tests/ -v

validate: test
	mkdir -p "$(TMP_DIR)" "$(ANSIBLE_LOCAL_TEMP)"
	python3 ansible/validate_infrastructure.py
	python3 scripts/check_docker_app_route_lock.py
	python3 scripts/render_homelab_docs.py --check
	cd terraform && tofu validate
	cd ansible && ANSIBLE_LOCAL_TEMP="$(ANSIBLE_LOCAL_TEMP)" TMPDIR="$(TMP_DIR)" ansible-inventory -i inventory.yml --graph >/dev/null
	cd ansible && ANSIBLE_LOCAL_TEMP="$(ANSIBLE_LOCAL_TEMP)" TMPDIR="$(TMP_DIR)" ansible-playbook -i inventory.yml site.yml --syntax-check >/dev/null
