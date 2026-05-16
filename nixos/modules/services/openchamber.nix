{ pkgs, lib, ... }:

let
  svc = import ./lib.nix { inherit lib; };
  openchamberVersion =
    let
      lines = lib.splitString "\n" (builtins.readFile ./openchamber-version.txt);
      versionLine = lib.findFirst (line: line != "" && !lib.strings.hasPrefix "#" line) "" lines;
    in
      lib.trim versionLine;
in

# OpenChamber is distributed as an npm package and has no Nix derivation.
# We run it via npx so the pinned version is fetched on first start and
# cached in the npm cache thereafter. Build tools are on PATH in case any
# native modules need compilation during that first fetch.
svc.mkCoderService {
  name = "openchamber";
  description = "OpenChamber Web Interface";
  port = 3000;

  # Ensure OpenChamber can find the OpenCode CLI, node, git, ssh, and build tools for native modules!
  path = [ pkgs.opencode pkgs.nodejs_22 pkgs.git pkgs.openssh pkgs.bash pkgs.python3 pkgs.gnumake pkgs.gcc ];

  environment = {
    PORT = "3000";
    OPENCHAMBER_HOST = "0.0.0.0";
  };

  serviceConfig = {
    WorkingDirectory = "/home/coder";
    EnvironmentFile = "/etc/openchamber.env";
    # Run the openchamber server in foreground (required for systemd Type=simple)
    ExecStart = "${pkgs.nodejs_22}/bin/npx -y @openchamber/web@${openchamberVersion} serve --foreground";
  };
}
