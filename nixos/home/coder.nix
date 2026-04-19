{ ... }:

{
  home.stateVersion = "25.11";

  programs.git = {
    enable = true;
    lfs.enable = true;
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

  programs.ssh.enable = true;
}
