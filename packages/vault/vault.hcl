storage "raft" {
  path    = "/vault/file"
  node_id = "infra"
}

listener "tcp" {
  address     = "0.0.0.0:8200"
  tls_disable = true
}

api_addr     = "http://192.168.1.120:8200"
cluster_addr = "http://192.168.1.120:8201"

ui = true
disable_mlock = true
