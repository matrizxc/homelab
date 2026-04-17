# Hardware Inventory

*Last updated: 2026-04-06*

## Server

| Component | Model | Notes |
|---|---|---|
| Motherboard | Onda Z790PRO DDR4 | |
| CPU | Intel Core i9-13850HX | 20 cores / 28 threads |
| RAM | 24GB DDR4 | |
| PSU | Seasonic 750W (2013) | |
| Enclosure | 6-bay | 2 bays used by U.2, 4 bays free for HDDs |

## Storage Drives

| Drive | Model | Capacity | Interface | Pool | Status |
|---|---|---|---|---|---|
| Samsung MZVLQ512HALU | NVMe (M.2) | 512GB | M.2 slot | `pve` (LVM) | Boot — 4% wear, 100% spare |
| Intel P3700 (SSDPE2MD800G4K) | U.2 NVMe | 800GB | AOC-SLG3-4E2P HBA | `tank-fast` | LXC/VM disks |
| Intel P4510 (SSDPE2KX020T8) ×2 | U.2 NVMe | 2TB each | AOC-SLG3-4E2P HBA | `tank-nvme` | ZFS mirror — NAS data |

## HBA Cards

| Card | Purpose | Status |
|---|---|---|
| AOC-SLG3-4E2P | NVMe U.2 (P3700 + P4510s) | Active |
| LSI 9207-8i (IT mode) | SATA backplane for HDDs | Pending — needed when HDDs arrive |

## Remote Access Devices

| Device | Tailscale IP | Purpose |
|---|---|---|
| NanoKVM (kvm-f982) | 100.100.34.47 | BIOS/console access via Tailscale |

## Future: HDD Candidates (4 drives for RAIDz2)

| Option | Model | Capacity | DOM | POH | Price |
|---|---|---|---|---|---|
| A | Toshiba MG08ACA14TE | 14TB | Jul 2021 | 0 | ~S$360/drive |
| B | WD Ultrastar HC530 (WUH721414ALE6L4) | 14TB | May 2024 | 0 | ~S$480/drive |

Both from same Taobao SG seller (100-200+ sold). Helium-filled enterprise drives.
