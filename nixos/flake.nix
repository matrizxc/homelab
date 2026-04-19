{
  description = "Homelab NixOS guest definitions";

  inputs = {
    nixpkgs.url = "github:NixOS/nixpkgs/nixos-25.11";
    home-manager = {
      url = "github:nix-community/home-manager/release-25.11";
      inputs.nixpkgs.follows = "nixpkgs";
    };
    nix-cachyos-kernel.url = "github:xddxdd/nix-cachyos-kernel/release";
    zen-browser.url = "github:0xc000022070/zen-browser-flake";
  };

  outputs = inputs@{
    self,
    nixpkgs,
    home-manager,
    nix-cachyos-kernel,
    zen-browser,
    ...
  }:
    let
      system = "x86_64-linux";
      lib = nixpkgs.lib;
    in {
      nixosConfigurations.nixos = lib.nixosSystem {
        inherit system;
        specialArgs = {
          inherit inputs;
        };
        modules = [
          ./hosts/nixos/default.nix
          ./modules/proxmox-image.nix
          ({ pkgs, ... }: {
            nixpkgs.config.allowUnfree = true;
            nixpkgs.overlays = [
              nix-cachyos-kernel.overlays.pinned
              (final: prev: {
                zen-browser = zen-browser.packages.${prev.system}.default;
              })
            ];
            boot.kernelPackages = pkgs.cachyosKernels.linuxPackages-cachyos-lts;
          })
        ];
      };

      packages.${system}.proxmox-image =
        self.nixosConfigurations.nixos.config.system.build.VMA;
    };
}
