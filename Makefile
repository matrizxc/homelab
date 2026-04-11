SHELL := /bin/bash

ROOT_DIR := $(CURDIR)
TMP_DIR := $(ROOT_DIR)/.tmp
ANSIBLE_LOCAL_TEMP := $(TMP_DIR)/ansible-local

.PHONY: docs docs-check validate

docs:
	python3 scripts/render_homelab_docs.py

docs-check:
	python3 scripts/render_homelab_docs.py --check

validate:
	mkdir -p "$(TMP_DIR)" "$(ANSIBLE_LOCAL_TEMP)"
	python3 ansible/validate_infrastructure.py
	python3 scripts/render_homelab_docs.py --check
	cd terraform && tofu validate
	cd ansible && ANSIBLE_LOCAL_TEMP="$(ANSIBLE_LOCAL_TEMP)" TMPDIR="$(TMP_DIR)" ansible-inventory -i inventory.yml --graph >/dev/null
	cd ansible && ANSIBLE_LOCAL_TEMP="$(ANSIBLE_LOCAL_TEMP)" TMPDIR="$(TMP_DIR)" ansible-playbook -i inventory.yml site.yml --syntax-check >/dev/null
