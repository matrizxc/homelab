{ inputs, pkgs, ... }:

{
  imports = [
    ../../modules/dev/base.nix
    ../../modules/dev/gui.nix
    ../../modules/dev/apps.nix
    ../../modules/dev/playwright.nix
    inputs.home-manager.nixosModules.home-manager
  ];

  networking.hostName = "nixos";
  time.timeZone = "Asia/Singapore";

  services.openssh.enable = true;
  services.openssh.settings = {
    PasswordAuthentication = false;
    PermitRootLogin = "prohibit-password";
  };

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
