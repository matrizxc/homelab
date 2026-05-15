{ ... }:

{
  home.stateVersion = "25.11";
  home.sessionPath = [ "$HOME/.dual-graph" ];

  programs.git = {
    enable = true;
    lfs.enable = true;
    settings = {
      user.name = "Kelvin";
      user.email = "kelvin@local";
      url."git@git.1110836.xyz:".insteadOf = "gitea:";
      url."https://github.com/".insteadOf = "git@github.com:";
    };
  };

  programs.direnv.enable = true;
  programs.direnv.nix-direnv.enable = true;

  programs.zsh = {
    enable = true;
    autosuggestion.enable = true;
    syntaxHighlighting.enable = true;
  };

  programs.tmux = {
    enable = true;
    clock24 = true;
    terminal = "screen-256color";
  };

  programs.ssh = {
    enable = true;
    enableDefaultConfig = false;
    matchBlocks = {
      "git.1110836.xyz" = {
        hostname = "gitea.internal";
        port = 2222;
        user = "git";
        identityFile = "~/.ssh/id_ed25519";
        identitiesOnly = true;
      };
    };
  };
}
