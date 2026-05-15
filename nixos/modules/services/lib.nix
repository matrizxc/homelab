{ lib }:

rec {
  # Standard systemd service helper for coder-run homelab services.
  # Provides common defaults: network-online target, restart policy,
  # user/group, firewall port, and optional tmpfiles rules.
  mkCoderService = { name, description, port ? null, path ? [], environment ? {}, serviceConfig, tmpfilesRules ? [] }:
    {
      networking.firewall.allowedTCPPorts = lib.optional (port != null) port;

      systemd.tmpfiles.rules = tmpfilesRules;

      systemd.services.${name} = {
        inherit description environment;
        after = [ "network-online.target" ];
        wants = [ "network-online.target" ];
        wantedBy = [ "multi-user.target" ];

        inherit path;

        serviceConfig = {
          Type = "simple";
          User = "coder";
          Group = "users";
          Restart = "always";
          RestartSec = "5s";
          TimeoutStopSec = "40s";
        } // serviceConfig;
      };
    };
}
