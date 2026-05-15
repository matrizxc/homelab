{ pkgs, ... }:

let
  openchamberVersion = builtins.replaceStrings ["\n"] [""] (builtins.readFile ./openchamber-version.txt);
in

{
  # Open port 3000 on the VM's firewall
  networking.firewall.allowedTCPPorts = [ 3000 ];

  systemd.services.openchamber = {
    description = "OpenChamber Web Interface";
    after = [ "network-online.target" ];
    wants = [ "network-online.target" ];
    wantedBy = [ "multi-user.target" ];

    # Ensure OpenChamber can find the OpenCode CLI, node, git, ssh, and build tools for native modules!
    path = [ pkgs.opencode pkgs.nodejs_22 pkgs.git pkgs.openssh pkgs.bash pkgs.python3 pkgs.gnumake pkgs.gcc ];

    environment = {
      PORT = "3000";
      OPENCHAMBER_HOST = "0.0.0.0";
    };

    serviceConfig = {
      Type = "simple";
      User = "coder";
      Group = "users";
      WorkingDirectory = "/home/coder";
      EnvironmentFile = "/etc/openchamber.env";
      # Run the openchamber server in foreground (required for systemd Type=simple)
      ExecStart = "${pkgs.nodejs_22}/bin/npx -y @openchamber/web@${openchamberVersion} serve --foreground";
      Restart = "always";
      RestartSec = "5s";
      TimeoutStopSec = "40s";
    };
  };
}
