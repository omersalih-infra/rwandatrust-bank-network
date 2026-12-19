# RwandaTrust Bank: enterprise network lab (GNS3)

A complete enterprise network for a fictional regional bank, designed, built, secured and tested from scratch in GNS3:
a headquarters, two branches and a disaster-recovery (DR) site, connected over encrypted tunnels through a dual-ISP edge,
with a DMZ, segmented VLANs, hardened management and a small Python tool that configured and backed up all devices.

![Topology](docs/images/topology.png)

## What is in the network

| Area | What was built |
|---|---|
| Switching | VLANs per site, 802.1Q trunks (native VLAN 999, pruned allowed lists), L3 core switch at HQ, router-on-a-stick at the branches and DR |
| Routing | OSPF: area 0 at HQ and on every tunnel, areas 1, 2 and 3 at Huye, Rubavu and DR; HQ-EDGE originates the default route |
| Internet edge | Dual-homed eBGP (AS 65100) to ISP-A (primary, local-preference 200) and ISP-B (backup, AS-path prepend x3); public block 192.0.2.0/24; a simulated Internet of three provider routers |
| WAN | GRE over IPsec (IKE pre-shared key, AES-128, SHA, DH group 2): three tunnels to HQ plus two backup tunnels to DR; HQ tunnels use a loopback source, so they survive the loss of either ISP link |
| NAT and DMZ | PAT to 192.0.2.2, static NAT for web (192.0.2.10) and mail (192.0.2.11), one Ubuntu VM serving both from the DMZ |
| Security | Perimeter ACLs with reflexive ACLs, segmentation ACLs per VLAN, SSH-only management, port security, unused ports shut, NTP |
| Automation | `push_configs.py`: sends the step files to the running GNS3 nodes over their consoles and backs up every running config |

Devices: 15 routers and switches (1 x c7200, 4 x c3725, 2 x c2691, 8 x IOU switches), 11 VPCS hosts and one DMZ virtual machine.
Addressing and port details are in [docs/ip-plan.md](docs/ip-plan.md).

## Results (tested, not just configured)

| Test | Result | Evidence |
|---|---|---|
| ISP-A link cut | BGP best path moves from ISP-A (`LocPrf 200`) to ISP-B; the three IPsec tunnels stay up | [before and after](docs/images/isp-failover-before-after.png), [30b](screenshots/30b-isp-failover-bgp-via-isp-b.png), [30c](screenshots/30c-isp-failover-ipsec-still-up.png) |
| Branch tunnel down | Huye still reaches HQ servers through the DR backup tunnel | [31b](screenshots/31b-tunnel-failure-traceroute-via-dr.png), [normal path 31d](screenshots/31d-traceroute-normal-path.png) |
| HQ isolated | Huye ATM still reaches the DR core banking server (`ttl=62`, direct backup tunnel); HQ is unreachable | [32b](screenshots/32b-hq-isolated-dr-still-reachable.png) |
| Perimeter | The Internet reaches only the web server (80) and the mail listener (25); SSH and ping to the DMZ are blocked; the DMZ cannot start connections to the inside | [16](screenshots/16-transit-to-dmz-web-and-mail.png), [18](screenshots/18-transit-blocked-ssh-and-ping-to-dmz.png), [19](screenshots/19-dmz-vm-blocked-to-inside.png), [counters 23a](screenshots/23a-hq-edge-acl-out-in-counters.png) |
| Segmentation | Guests reach the Internet only; ATMs reach only the core banking servers; tellers are blocked from the ATM and back-office networks | [20](screenshots/20-guest-internet-only.png), [21](screenshots/21-atm-core-bank-server-only.png), [22a](screenshots/22a-teller-blocked-to-atm-network.png), [22b](screenshots/22b-teller-blocked-to-backoffice.png), [24a](screenshots/24a-hq-core-acl-guest-counters.png) |
| Hardening | SSH version 2 with a login banner, Telnet refused, sticky port security, NTP synchronized, spare ports shut | [25](screenshots/25-ssh-login-banner.png), [26](screenshots/26-telnet-refused.png), [27b](screenshots/27b-hq-acc1-port-security.png), [28](screenshots/28-ntp-synchronized.png), [29](screenshots/29-hq-core-unused-ports-shutdown.png) |

The full test list is in [docs/security-and-verification.md](docs/security-and-verification.md). All screenshots are in [screenshots/](screenshots/).

![IPsec tunnels](docs/images/ipsec-tunnels.png)

## Repository layout

```
docs/                 addressing plan, security policy and test results, images
screenshots/          numbered evidence from the running lab
configs/devices/      final running-config of every router and switch (secrets redacted)
configs/all-running-configs.txt   the same configs in one labeled file
configs/dmz-vm/       files that configure the DMZ virtual machine
automation/           push_configs.py and the step files (placeholders instead of secrets)
```

## How the lab was built

The step files in [automation/steps](automation/steps) were pushed in order with the tool (see [automation/README.md](automation/README.md)):
VLANs and trunks, then routing and DHCP, ISPs and BGP, IPsec tunnels, perimeter ACLs, segmentation ACLs and finally hardening.
To reproduce it you need GNS3 with its GNS3 VM, Cisco c7200, c3725 and c2691 images and IOU L2/L3 images (not included),
VPCS, and an Ubuntu VM attached through a GNS3 Cloud node on a host-only network. Replace the `<PLACEHOLDER>` values in the step files with your own secrets.

## Limitations and what I would do next

- **No stateful firewall feature on the router image.** The c7200 image used (C7200-ADVIPSERVICESK9 15.2(4)S5) rejected both the zone-based and the classic firewall commands, so the perimeter uses reflexive ACLs. The zone-based version is kept in [automation/steps/optional](automation/steps/optional) for an image that supports it.
- **Single points of failure inside HQ** (one core switch, one edge router). The failover tested here is at the ISP and WAN level. A second core with HSRP is the obvious next step.
- **Not implemented:** AAA with RADIUS, a central syslog server, OSPF and BGP authentication, DHCP snooping and dynamic ARP inspection. The console is left open because this is a lab.
- **Emulation quirks worth knowing:** the EtherSwitch module on the ISP routers has switch ports that cannot hold IP addresses (the links use `Vlan1`), and the IOU switches have IP routing enabled, so `ip default-gateway` is ignored and a static default route is needed.

## Credentials

Every password and pre-shared key in this repository is a placeholder or redacted. The lab used throwaway values that exist only inside the emulator.

Author: Omer
