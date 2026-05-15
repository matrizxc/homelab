{ pkgs, ... }:

{
  environment.systemPackages = with pkgs; [
    age
    ansible
    bat
    bun
    curl
    direnv
    fd
    fzf
    git
    git-lfs
    gnumake
    gnupg
    jq
    just
    lazygit
    neovim
    nix-direnv
    opentofu
    openssl
    python3
    vault-bin
    ripgrep
    sops
    tea
    tmux
    unzip
    uv
    wget
    yq-go
    zip
    zsh
  ];

  programs.direnv.enable = true;
  programs.direnv.nix-direnv.enable = true;
  programs.git.enable = true;
  programs.zsh.enable = true;

  environment.variables = {
    EDITOR = "nvim";
    VISUAL = "nvim";
  };
}
