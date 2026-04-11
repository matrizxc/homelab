locals {
  infrastructure_allowed_top_level_keys = toset([
    "dns_server",
    "domain",
    "gateway",
    "hosts",
    "subnet",
  ])
  infrastructure_required_top_level_keys = toset([
    "dns_server",
    "domain",
    "gateway",
    "hosts",
    "subnet",
  ])
  infrastructure_allowed_host_keys = toset([
    "ansible_common",
    "ansible_roles",
    "bridge",
    "cores",
    "datastore",
    "description",
    "disk",
    "dns_servers",
    "docker_app",
    "group",
    "interface_name",
    "ip",
    "mounts",
    "nesting",
    "privileged",
    "ram",
    "services",
    "start_on_boot",
    "swap",
    "tags",
    "vmid",
  ])
  infrastructure_required_host_keys = toset([
    "description",
    "group",
    "ip",
    "services",
  ])
  infrastructure_allowed_service_keys = toset([
    "description",
    "icon",
    "port",
    "proto",
    "proxy",
    "proxy_hostname",
    "tls",
  ])
  infrastructure_required_service_keys = toset([
    "description",
    "port",
    "proto",
  ])
  infrastructure_allowed_service_protocols = toset([
    "dns",
    "http",
    "https",
    "smb",
  ])
  infrastructure_allowed_tls_modes = toset([
    "dns",
    "internal",
  ])
  available_ansible_roles = toset([
    for role_file in fileset("${path.module}/../ansible/roles", "*/tasks/main.yml") :
    split("/", role_file)[0]
  ])

  infrastructure_top_level_unknown_keys = sort(tolist(
    setsubtract(
      toset(keys(local.infrastructure)),
      local.infrastructure_allowed_top_level_keys
    )
  ))
  infrastructure_top_level_missing_keys = sort(tolist(
    setsubtract(
      local.infrastructure_required_top_level_keys,
      toset(keys(local.infrastructure))
    )
  ))

  infrastructure_host_errors = flatten([
    for hostname, host in local.infrastructure.hosts : concat(
      [
        for key in sort(tolist(setsubtract(toset(keys(host)), local.infrastructure_allowed_host_keys))) :
        "Host '${hostname}' contains unsupported key '${key}'"
      ],
      [
        for key in sort(tolist(setsubtract(local.infrastructure_required_host_keys, toset(keys(host))))) :
        "Host '${hostname}' is missing required key '${key}'"
      ],
      try(host.group, "") == "proxmox_host" && can(host.vmid) ? [
        "Host '${hostname}' uses group 'proxmox_host' and must not define vmid"
      ] : [],
      try(host.group, "") != "proxmox_host" && try(host.ip, "") != "dhcp" && !can(host.vmid) ? [
        "Host '${hostname}' requires vmid for a managed static-IP LXC"
      ] : [],
      try(host.ip, "") == "dhcp" && length(keys(try(host.services, {}))) > 0 ? [
        "Host '${hostname}' cannot define services when ip is dhcp"
      ] : [],
      try(host.group, "") == "proxmox_host" && try(host.ansible_common, false) ? [
        "Host '${hostname}' cannot set ansible_common: true because it is not an LXC"
      ] : [],
      can(host.ansible_roles) ? [
        for role in(
          can(tolist(host.ansible_roles))
          ? [for item in tolist(host.ansible_roles) : tostring(item)]
          : [tostring(host.ansible_roles)]
        ) :
        "Host '${hostname}' references missing Ansible role '${role}'"
        if !contains(local.available_ansible_roles, role)
      ] : [],
      can(host.mounts) && !can(host.vmid) ? [
        "Host '${hostname}' cannot define mounts without vmid"
      ] : []
    )
  ])

  infrastructure_service_errors = flatten([
    for hostname, host in local.infrastructure.hosts : flatten([
      for service_name, service in try(host.services, {}) : concat(
        [
          for key in sort(tolist(setsubtract(toset(keys(service)), local.infrastructure_allowed_service_keys))) :
          "Service '${hostname}.${service_name}' contains unsupported key '${key}'"
        ],
        [
          for key in sort(tolist(setsubtract(local.infrastructure_required_service_keys, toset(keys(service))))) :
          "Service '${hostname}.${service_name}' is missing required key '${key}'"
        ],
        can(service.proto) && !contains(local.infrastructure_allowed_service_protocols, service.proto) ? [
          "Service '${hostname}.${service_name}' has unsupported proto '${service.proto}'"
        ] : [],
        can(service.proxy_hostname) && !try(service.proxy, false) ? [
          "Service '${hostname}.${service_name}' sets proxy_hostname without proxy: true"
        ] : [],
        can(service.tls) && !try(service.proxy, false) ? [
          "Service '${hostname}.${service_name}' sets tls without proxy: true"
        ] : [],
        try(service.proxy, false) && !contains(toset(["http", "https"]), try(service.proto, "")) ? [
          "Service '${hostname}.${service_name}' can only proxy http/https backends"
        ] : [],
        can(service.tls) && !contains(local.infrastructure_allowed_tls_modes, service.tls) ? [
          "Service '${hostname}.${service_name}' has unsupported tls mode '${service.tls}'"
        ] : []
      )
    ])
  ])

  infrastructure_duplicate_static_ips = sort(distinct([
    for ip in [
      for host in values(local.infrastructure.hosts) : host.ip
      if try(host.ip, null) != null && host.ip != "dhcp"
    ] :
    ip
    if length([
      for other in values(local.infrastructure.hosts) : 1
      if try(other.ip, null) == ip
    ]) > 1
  ]))
  infrastructure_duplicate_vmids = sort(distinct([
    for vmid in [
      for host in values(local.infrastructure.hosts) : tostring(host.vmid)
      if can(host.vmid)
    ] :
    vmid
    if length([
      for other in values(local.infrastructure.hosts) : 1
      if can(other.vmid) && tostring(other.vmid) == vmid
    ]) > 1
  ]))

  infrastructure_allowed_docker_app_keys = toset([
    "compose_flags",
    "compose_patch",
    "compose_source",
    "env",
    "name",
    "pre_deploy_commands",
    "volumes",
  ])
  infrastructure_required_docker_app_keys = toset([
    "compose_source",
    "name",
  ])

  infrastructure_docker_app_errors = flatten([
    for hostname, host in local.infrastructure.hosts : concat(
      try(host.group, "") == "proxmox_host" && can(host.docker_app) ? [
        "Host '${hostname}' cannot define docker_app (not valid for proxmox_host)"
      ] : [],
      try(host.ip, "") == "dhcp" && can(host.docker_app) ? [
        "Host '${hostname}' cannot define docker_app when ip is dhcp"
      ] : [],
      can(host.docker_app) && !try(length(host.docker_app), 0) > 0 ? [
        "Host '${hostname}'.docker_app must be a non-empty list"
      ] : [],
      [
        for app_index, app in try(host.docker_app, []) : concat(
          [
            for key in sort(tolist(setsubtract(toset(keys(app)), local.infrastructure_allowed_docker_app_keys))) :
            "Host '${hostname}'.docker_app[${app_index}] contains unsupported key '${key}'"
          ],
          [
            for key in sort(tolist(setsubtract(local.infrastructure_required_docker_app_keys, toset(keys(app))))) :
            "Host '${hostname}'.docker_app[${app_index}] is missing required key '${key}'"
          ],
          can(app.compose_source) && app.compose_source != "local" && app.compose_source != "url" && !can(regex("^https?://", app.compose_source)) ? [
            "Host '${hostname}'.docker_app[${app_index}].compose_source must be 'local', 'url', or a full URL"
          ] : []
        )
      ]
    )
  ])
}

check "infrastructure_top_level_keys" {
  assert {
    condition = length(local.infrastructure_top_level_unknown_keys) == 0 && length(local.infrastructure_top_level_missing_keys) == 0
    error_message = join("\n", concat(
      [
        for key in local.infrastructure_top_level_unknown_keys :
        "infrastructure.yml contains unsupported top-level key '${key}'"
      ],
      [
        for key in local.infrastructure_top_level_missing_keys :
        "infrastructure.yml is missing required top-level key '${key}'"
      ]
    ))
  }
}

check "infrastructure_host_schema" {
  assert {
    condition     = length(local.infrastructure_host_errors) == 0
    error_message = join("\n", local.infrastructure_host_errors)
  }
}

check "infrastructure_service_schema" {
  assert {
    condition     = length(local.infrastructure_service_errors) == 0
    error_message = join("\n", local.infrastructure_service_errors)
  }
}

check "infrastructure_docker_app_schema" {
  assert {
    condition     = length(local.infrastructure_docker_app_errors) == 0
    error_message = join("\n", local.infrastructure_docker_app_errors)
  }
}

check "infrastructure_uniqueness" {
  assert {
    condition = length(local.infrastructure_duplicate_static_ips) == 0 && length(local.infrastructure_duplicate_vmids) == 0
    error_message = join("\n", concat(
      [
        for ip in local.infrastructure_duplicate_static_ips :
        "Duplicate static IP declared in infrastructure.yml: ${ip}"
      ],
      [
        for vmid in local.infrastructure_duplicate_vmids :
        "Duplicate VMID declared in infrastructure.yml: ${vmid}"
      ]
    ))
  }
}
