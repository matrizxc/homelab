{ pkgs, ... }:

let
  windsurfApiDir = "/home/coder/projs/WindsurfAPI";
  stateDir = "/home/coder/.local/share/windsurf-api";
in
{
  networking.firewall.allowedTCPPorts = [ 3003 ];

  systemd.tmpfiles.rules = [
    "d ${stateDir} 0750 coder users - -"
    "d ${stateDir}/data 0750 coder users - -"
    "d ${stateDir}/ls-data 0750 coder users - -"
  ];

  systemd.services.windsurf-api = {
    description = "WindsurfAPI local proxy";
    after = [ "network-online.target" ];
    wants = [ "network-online.target" ];
    wantedBy = [ "multi-user.target" ];

    path = [ pkgs.git ];

    environment = {
      NODE_ENV = "production";
      PORT = "3003";
      DATA_DIR = "${stateDir}/data";
      CODEIUM_API_URL = "https://server.self-serve.windsurf.com";
      DEFAULT_MODEL = "gpt-4o-mini";
      MAX_TOKENS = "8192";
      LOG_LEVEL = "info";
      LS_BINARY_PATH = "${pkgs.windsurf}/lib/windsurf/resources/app/extensions/windsurf/bin/language_server_linux_x64";
      LS_DATA_DIR = "${stateDir}/ls-data";
      LS_PORT = "42100";
      GIT_BINARY_PATH = "/etc/profiles/per-user/coder/bin/git";
      DASHBOARD_PASSWORD = "0d640170f9daced1a3d0bd5256ff17daef53";
      API_KEY = "2bfbb2bccfcfe2feb64d565c385484ac5955954b90c2acdc";
    };

    serviceConfig = {
      Type = "simple";
      User = "coder";
      Group = "users";
      WorkingDirectory = windsurfApiDir;
      ExecStart = "${pkgs.nodejs_22}/bin/node ${windsurfApiDir}/src/index.js";
      EnvironmentFile = "/etc/windsurf-api.env";
      Restart = "always";
      RestartSec = "5s";
      TimeoutStopSec = "40s";
      KillSignal = "SIGTERM";
    };
  };
}
