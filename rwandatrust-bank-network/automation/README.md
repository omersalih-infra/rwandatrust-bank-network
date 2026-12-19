# Automation: push_configs.py

A small Python tool (standard library only, Python 3.8 or newer) that configured the whole lab and backed it up.
It asks the GNS3 server for each node's console port, then types the commands from a step file one line at a time and waits for the device prompt after every line,
so no line is lost (large pastes into emulated consoles drop lines). It answers `[confirm]` prompts, runs `write memory` and checks the saved hostname.
If a router stalls, it wakes the console and retries the same command.

## Usage

```
# preview what would be sent (does not need GNS3)
py push_configs.py steps/step2-vlans-trunks-mgmt.txt --dry-run

# send a step file to the running nodes
py push_configs.py steps/step2-vlans-trunks-mgmt.txt --project "RwandaTrust Bank network" --user admin --password <GNS3-SERVER-PASSWORD> --delay 0.3

# only some devices, with a longer wait (RSA key generation is slow on emulated routers)
py push_configs.py steps/step7-hardening.txt --project "..." --user admin --password <...> --only HQ-CORE,HQ-EDGE --timeout 300

# back up every router and switch (secrets and pre-shared keys are redacted)
py push_configs.py --backup configs-final --project "..." --user admin --password <...> --enable-pass <ENABLE-SECRET>
```

The GNS3 server password is in the server settings file (`gns3_server.ini`) of your GNS3 installation. After the hardening step every device has an enable secret, so later runs need `--enable-pass`.
Each run writes a console transcript (`push_log_*.txt`); these are ignored by git.

## Step files (in the order they were applied)

| File | Purpose |
|---|---|
| `step2-vlans-trunks-mgmt.txt` | VLANs, trunks, access ports, management addresses, branch router subinterfaces |
| `step3-routing-dhcp.txt` | HQ routed links, OSPF, loopbacks, DHCP |
| `step4-isp-bgp.txt`, `step4b-isp-fix.txt` | Simulated Internet, dual-ISP eBGP, branch WAN ports, fix for the EtherSwitch ports |
| `step5-ipsec-tunnels.txt` | GRE over IPsec tunnels and OSPF over them |
| `step6-acl-perimeter.txt` | Perimeter ACLs with reflexive ACLs (NAT was applied from `optional/step6-zone-firewall-nat.txt`) |
| `step6b-segmentation-acls.txt` | Per-VLAN ACLs |
| `step7-hardening.txt`, `step7b-finish.txt`, `step7c-switch-gateway.txt` | SSH, passwords, ports, NTP, saving, default routes on the switches |

Values in `<ANGLE BRACKETS>` (enable secret, admin password, IPsec pre-shared keys) are placeholders: replace them before pushing.
A section of a step file is the device name between two `====` rules, followed by the commands from `configure terminal` to `write memory`.
