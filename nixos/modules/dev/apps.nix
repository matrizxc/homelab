{ pkgs, ... }:

{
  environment.systemPackages = with pkgs; [
    chromium
    firefox
    opencode
    vscode
    zen-browser
  ];
}
