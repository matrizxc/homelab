{ pkgs, ... }:

{
  environment.systemPackages = with pkgs; [
    chromium
    firefox
    opencode
    vscode
    windsurf
    zen-browser
  ];
}
