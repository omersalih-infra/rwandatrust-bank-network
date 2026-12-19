# DMZ server (Ubuntu VM, outside GNS3)

One VM provides both DMZ services, attached to the lab through a GNS3 Cloud node bound to a host-only VMware network.

| File | Purpose |
|---|---|
| `20-ens33-dmz.network` | systemd-networkd config for `ens33`: web address 10.10.50.10, mail address 10.10.50.11, default route via HQ-EDGE 10.10.50.1 |
| `10-ens37-mgmt.network` | out-of-band management NIC (no gateway, so it cannot bypass the firewall path) |
| `smtp-banner.py` and `smtp-banner.service` | tiny SMTP listener that answers with a `220` banner on 10.10.50.11:25, started by systemd at boot |

The web service is the VM's existing web server listening on port 80. Copy the files to `/etc/systemd/network/`, `/usr/local/bin/` and `/etc/systemd/system/`, then `systemctl enable --now smtp-banner`.
