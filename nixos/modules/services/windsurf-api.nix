{ pkgs, lib, ... }:

let
  svc = import ./lib.nix { inherit lib; };
  windsurfApiDir = "/home/coder/projs/WindsurfAPI";
  stateDir = "/home/coder/.local/share/windsurf-api";
in

# WindsurfAPI runs from a live git checkout so the user can iterate
# without a full nixos-rebuild. Secrets are loaded from EnvironmentFile
# and must never be added to this Nix expression (the Nix store is
# world-readable).
svc.mkCoderService {
  name = "windsurf-api";
  description = "WindsurfAPI local proxy";
  port = 3003;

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
    # DASHBOARD_PASSWORD and API_KEY must be set in /etc/windsurf-api.env
  };

  serviceConfig = {
    WorkingDirectory = windsurfApiDir;
    ExecStart = "${pkgs.nodejs_22}/bin/node ${windsurfApiDir}/src/index.js";
    EnvironmentFile = "/etc/windsurf-api.env";
  };

  tmpfilesRules = [
    "d ${stateDir} 0750 coder users - -"
    "d ${stateDir}/data 0750 coder users - -"
    "d ${stateDir}/ls-data 0750 coder users - -"
  ];
}
