# Commands Runbook

## Repository Validation

```bash
make test
make validate
```

## Build NixOS Proxmox Image (from repo)

Requires `nix` to be installed locally and flakes enabled.

If missing on macOS:

```bash
curl -L https://install.determinate.systems/nix | sh -s -- install
# open a new shell session
nix --version
```

```bash
make nixos-template-build
```

Expected artifact path (example):

- `result/vzdump-qemu-*.vma.zst`

## Import Template into Proxmox (VMID 9000)

```bash
./scripts/import_nixos_proxmox_template.sh \
  --node pve \
  --template-vmid 9000 \
  --artifact "result/vzdump-qemu-*.vma.zst"
```

Manual equivalent:

```bash
scp result/vzdump-qemu-*.vma.zst root@192.168.1.100:/var/lib/vz/dump/
ssh root@192.168.1.100 "qmrestore /var/lib/vz/dump/vzdump-qemu-*.vma.zst 9000 --unique 1"
ssh root@192.168.1.100 "qm template 9000"
```

## OpenTofu Plan and Apply

```bash
cd terraform
cp terraform.tfvars.example terraform.tfvars
# edit terraform.tfvars (password, ssh key path)

tofu init
tofu validate
tofu plan
tofu apply
```

## Inventory/Playbook Sanity

```bash
cd ansible
ansible-inventory -i inventory.yml --graph
ansible-playbook -i inventory.yml site.yml --syntax-check
```

## Post-Deploy Guest Verification

From Proxmox console or SSH:

```bash
systemctl status qemu-guest-agent --no-pager
uname -r
ip -4 addr show
```
