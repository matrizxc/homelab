SHELL := /bin/bash
.SHELLFLAGS := -eu -o pipefail -c

ROOT_DIR := $(CURDIR)
TMP_DIR := $(ROOT_DIR)/.tmp
ANSIBLE_LOCAL_TEMP := $(TMP_DIR)/ansible-local

# Use uv locally with the script/runtime dependencies these generators need.
PYTHON_RUN := $(shell command -v uv >/dev/null 2>&1 && echo uv run --with PyYAML --with jinja2 python || echo python3)
PYTEST := $(shell command -v uv >/dev/null 2>&1 && echo uv run --with pytest --with PyYAML --with jinja2 pytest || echo python3 -m pytest)

.PHONY: deploy docs docs-check generate route-lock opencode-update opencode-update-latest openchamber-update openchamber-update-latest test validate

deploy:
	cd terraform && tofu apply -auto-approve
	cd ansible && ansible-playbook -i inventory.yml site.yml

nixos-template-build:
	nix build ./nixos#proxmox-image

docs:
	$(PYTHON_RUN) scripts/render_homelab_docs.py

docs-check:
	$(PYTHON_RUN) scripts/render_homelab_docs.py --check

generate: route-lock network-config docs

network-config:
	$(PYTHON_RUN) scripts/generate_network_config.py

route-lock:
	$(PYTHON_RUN) scripts/update_docker_app_route_lock.py

opencode-update:
	@case "$(VERSION)" in \
		latest) ;; \
		*[!a-zA-Z0-9.-]*) \
			echo "Invalid VERSION: $(VERSION)" >&2; \
			echo "Usage: make opencode-update VERSION=1.14.19|latest" >&2; \
			exit 1; \
			;; \
		"") \
			echo "Usage: make opencode-update VERSION=1.14.19|latest" >&2; \
			exit 1; \
			;; \
	esac
	bash scripts/update_opencode_release.sh '$(VERSION)'

opencode-update-latest:
	bash scripts/update_opencode_release.sh latest

openchamber-update:
	$(PYTHON_RUN) scripts/update_openchamber_release.py previous

openchamber-update-latest:
	$(PYTHON_RUN) scripts/update_openchamber_release.py latest

test:
	$(PYTEST) tests/ -v

validate: test
	mkdir -p "$(TMP_DIR)" "$(ANSIBLE_LOCAL_TEMP)"
	$(PYTHON_RUN) ansible/validate_infrastructure.py
	$(PYTHON_RUN) scripts/update_docker_app_route_lock.py --check
	$(PYTHON_RUN) scripts/render_homelab_docs.py --check
	cd terraform && tofu validate
	cd ansible && ANSIBLE_LOCAL_TEMP="$(ANSIBLE_LOCAL_TEMP)" TMPDIR="$(TMP_DIR)" ansible-inventory -i inventory.yml --graph >/dev/null
	cd ansible && ANSIBLE_LOCAL_TEMP="$(ANSIBLE_LOCAL_TEMP)" TMPDIR="$(TMP_DIR)" ansible-playbook -i inventory.yml site.yml --syntax-check >/dev/null
