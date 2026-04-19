{ modulesPath, ... }:

{
  imports = [
    (modulesPath + "/virtualisation/proxmox-image.nix")
  ];

  proxmox.qemuConf = {
    name = "nixos-template";
    cores = 2;
    memory = 2048;
    bios = "ovmf";
    boot = "order=virtio0";
    net0 = "virtio=00:00:00:00:00:00,bridge=vmbr0,firewall=1";
    serial0 = "socket";
    agent = true;
  };

  proxmox.qemuExtraConf = {
    cpu = "x86-64-v2-AES";
    onboot = 1;
    vga = "serial0";
  };

  proxmox.cloudInit.enable = true;
}
