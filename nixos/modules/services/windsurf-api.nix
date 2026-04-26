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
