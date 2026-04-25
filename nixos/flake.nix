{
  description = "Homelab NixOS guest definitions";

  inputs = {
    nixpkgs.url = "github:NixOS/nixpkgs/nixos-25.11";
    nixpkgs-unstable.url = "github:NixOS/nixpkgs/nixos-unstable";
    home-manager = {
      url = "github:nix-community/home-manager/release-25.11";
      inputs.nixpkgs.follows = "nixpkgs";
    };
    nix-cachyos-kernel.url = "github:xddxdd/nix-cachyos-kernel/release";
    zen-browser = {
        url = "github:0xc000022070/zen-browser-flake";
        inputs = {
          nixpkgs.follows = "nixpkgs-unstable";
          home-manager.follows = "home-manager";
        };
      };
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
      opencodeVersion = "1.14.18";
      opencodeTarballUrl = "https://github.com/anomalyco/opencode/releases/download/v${opencodeVersion}/opencode-linux-x64.tar.gz";
      opencodeTarballHash = "sha256-HxtnN3uJj0d2koeTGCMvrlbby5z/k1jLFqYPlYD0dac=";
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
                opencode = final.stdenvNoCC.mkDerivation {
                  pname = "opencode";
                  version = opencodeVersion;
                  src = final.fetchurl {
                    url = opencodeTarballUrl;
                    sha256 = opencodeTarballHash;
                  };
                  dontUnpack = true;
                  nativeBuildInputs = [ final.gnutar ];
                  installPhase = ''
                    ${final.gnutar}/bin/tar -xzf "$src" -C "$TMPDIR"
                    install -Dm755 "$TMPDIR/opencode" "$out/bin/opencode"
                  '';
                  meta = with final.lib; {
                    description = "The open source coding agent";
                    homepage = "https://opencode.ai/";
                    license = licenses.mit;
                    mainProgram = "opencode";
                    platforms = platforms.linux;
                  };
                };
                zen-browser = zen-browser.packages.${prev.stdenv.hostPlatform.system}.default;
                windsurf = (import inputs.nixpkgs-unstable {
                  system = prev.stdenv.hostPlatform.system;
                  config.allowUnfree = true;
                }).windsurf;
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
