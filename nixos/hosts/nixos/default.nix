{ inputs, pkgs, ... }:

let
  # Network config generated from infrastructure.yml via `make generate`.
  # Falls back to defaults if the file doesn't exist yet (e.g., first boot).
  networkConfigPath = ../../../generated/network.json;
  networkConfig = builtins.fromJSON (builtins.readFile networkConfigPath);
  domain = networkConfig.domain;
  publicDomain = networkConfig.public_domain;
  dnsServer = networkConfig.dns_server;
  vaultAddr = networkConfig.vault_addr;
in
{
  imports = [
    ../../modules/dev/base.nix
    ../../modules/dev/gui.nix
    ../../modules/dev/apps.nix
    ../../modules/dev/playwright.nix
    ../../modules/services/windsurf-api.nix
    ../../modules/services/openchamber.nix
    inputs.home-manager.nixosModules.home-manager
  ];

  networking.hostName = "nixos";
  time.timeZone = "Asia/Singapore";

  # DNS configuration using dnsmasq for wildcard domain routing
  # All *.internal and *.1110836.xyz queries go to local DNS (from infrastructure.yml)
  # Everything else goes to public DNS (1.1.1.1, 8.8.8.8)
  networking.nameservers = [ "127.0.0.1" ];
  services.resolved.enable = false;
  services.dnsmasq = {
    enable = true;
    settings = {
      server = [
        "/${domain}/${dnsServer}"
        "/${publicDomain}/${dnsServer}"
        "1.1.1.1"
        "8.8.8.8"
      ];
      no-resolv = true;
    };
  };

  services.openssh.enable = true;
  services.openssh.settings = {
    PasswordAuthentication = false;
    PermitRootLogin = "prohibit-password";
  };
  # Persist host keys so SSH clients don't see changed fingerprints on rebuilds.
  # If the VM is ever destroyed and recreated from template, back these up first.
  services.openssh.hostKeys = [
    { path = "/etc/ssh/ssh_host_ed25519_key"; type = "ed25519"; }
    { path = "/etc/ssh/ssh_host_rsa_key"; type = "rsa"; bits = 4096; }
  ];

  services.qemuGuest.enable = true;
  services.cloud-init.network.enable = true;

  users.mutableUsers = false;
  users.allowNoPasswordLogin = true;

  users.users.coder = {
    isNormalUser = true;
    description = "Remote development user";
    extraGroups = [ "wheel" ];
    shell = pkgs.zsh;
    initialPassword = "nixos";
    openssh.authorizedKeys.keys = [
      "ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIGWyhIijVt8r7zGipLh9P6ZUjmGFmlfuzrQtG25L00IW homelab-ansible"
    ];
  };

  environment.systemPackages = with pkgs; [
    vault-bin
    gh
  ];

  environment.variables = {
    VAULT_ADDR = vaultAddr;
  };

  security.sudo.wheelNeedsPassword = false;

  home-manager.useGlobalPkgs = true;
  home-manager.useUserPackages = true;
  home-manager.users.coder = import ../../home/coder.nix;

  nix.settings.experimental-features = [ "nix-command" "flakes" ];

  nix.settings.substituters = [
    "https://cache.nixos.org"
    "https://attic.xuyh0120.win/lantian"
    "https://cache.garnix.io"
  ];

  programs.nix-ld = {
    enable = true;
    libraries = with pkgs; [
      stdenv.cc.cc
      zlib
      openssl
    ];
  };

  nix.settings.trusted-public-keys = [
    "cache.nixos.org-1:6NCHdD59X431o0gWypb4fY70M0V6w8iQd9fT5F0Q2fA="
    "lantian:EeAUQ+W+6r7EtwnmYjeVwx5kOGEBpjlBfPlzGlTNvHc="
    "cache.garnix.io:CTFPyKSLcx5RMJKfLo5EEPUObbA78b0YQ2DTCJXqr9g="
  ];

  system.stateVersion = "25.11";
}
