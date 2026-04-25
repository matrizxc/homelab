{ pkgs, ... }:

{
  services.xserver.enable = true;
  services.xserver.displayManager.lightdm.enable = true;
  services.xserver.desktopManager.xfce.enable = true;

  services.spice-vdagentd.enable = true;

  # XRDP for remote desktop from Windows/macOS clients
  services.xrdp.enable = true;
  services.xrdp.defaultWindowManager = "xfce4-session";
  services.xrdp.openFirewall = true;

  environment.systemPackages = with pkgs; [
    xfce.thunar
    xfce.xfce4-terminal
    xdg-utils
  ];
}
