# Security policy and verification

## Segmentation policy (ACLs applied inbound on each LAN gateway)

| Segment | Allowed | Blocked |
|---|---|---|
| Guest (HQ VLAN 60) | Internet only | every internal network |
| ATM (HQ, Huye, Rubavu) | the core banking servers 10.10.30.10 and 10.40.30.10 | everything else, including the Internet |
| Teller, DR ops, back-office | servers, DMZ, other staff networks, Internet | ATM networks, all management networks, tunnel and loopback range; tellers and ops also cannot reach HQ back-office |
| Servers (HQ and DR) | replies to clients, replication between 10.10.30.0/24 and 10.40.30.0/24 | Internet, starting connections to users |
| Management (VLAN 99) | no ACL, administrators reach everything | nothing |

## Perimeter (HQ-EDGE, both ISP ports)

Inbound: spoofed private sources dropped; IKE, ESP and GRE to 192.0.2.1 only; BGP with the two ISPs; web (80, 443) to 192.0.2.10 and mail (25) to 192.0.2.11;
ping to 192.0.2.1; ICMP replies; return traffic of connections started inside (reflexive ACL); everything else denied.
The DMZ interface only accepts replies (established TCP, ping replies), so the DMZ cannot start connections.

## Hardening

SSH version 2 only, from the HQ management VLAN, with a local user and idle timeout; Telnet refused; encrypted passwords and a login banner; HTTP server off;
NTP (HQ-CORE is the source, the DMZ switch is deliberately isolated); unused switch ports shut and parked in VLAN 999;
port security on access ports (one sticky MAC, BPDU guard; ATM ports shut down on violation and recover after 5 minutes); CDP disabled toward the ISPs.

## Test results

| # | Test | Expected | Result | Evidence |
|---|---|---|---|---|
| 1 | VLANs and trunks on HQ-CORE | trunks `on`, 802.1q, native 999 | pass | [02a](../screenshots/02a-hq-core-vlans.png), [02b](../screenshots/02b-hq-core-trunks.png) |
| 2 | DHCP leases | one lease per user PC | pass | [03](../screenshots/03-hq-core-dhcp-bindings.png) |
| 3 | OSPF neighbors on HQ-EDGE | HQ-CORE and three tunnels FULL | pass | [05](../screenshots/05-hq-edge-ospf-neighbors.png) |
| 4 | BGP sessions and paths | both ISPs up, ISP-A best | pass | [07](../screenshots/07-hq-edge-bgp-summary.png), [08](../screenshots/08-hq-edge-bgp-table-primary-isp-a.png), [09](../screenshots/09-transit-bgp-bank-prefix.png) |
| 5 | IPsec | three peers `QM_IDLE`, counters rising | pass | [10a](../screenshots/10a-hq-edge-isakmp-sa.png), [10b](../screenshots/10b-hq-edge-tunnels-up.png), [11a](../screenshots/11a-hq-edge-ipsec-counters-1.png), [11b](../screenshots/11b-hq-edge-ipsec-counters-2.png) |
| 6 | Site to site reachability | PCs reach servers and each other through the tunnels | pass | [12a](../screenshots/12a-teller-pc2-ping-core-bank-server.png), [13](../screenshots/13-dr-ops-pc-ping-core-bank-server.png), [14a](../screenshots/14a-teller-pc2-ping-huye-teller.png), [14b](../screenshots/14b-teller-pc2-ping-rubavu-teller.png), [14c](../screenshots/14c-teller-pc2-ping-dr-ops.png) |
| 7 | Internet access with PAT | users reach 198.18.0.1 as 192.0.2.2 | pass | [12b](../screenshots/12b-teller-pc2-ping-internet.png), [15](../screenshots/15-hq-edge-nat-translations.png) |
| 8 | Published DMZ services | web and mail reachable from the Internet | pass | [16](../screenshots/16-transit-to-dmz-web-and-mail.png), [17](../screenshots/17-dmz-vm-services.png) |
| 9 | DMZ protection | other ports and ping blocked; DMZ cannot reach inside | pass | [18](../screenshots/18-transit-blocked-ssh-and-ping-to-dmz.png), [19](../screenshots/19-dmz-vm-blocked-to-inside.png), [23a](../screenshots/23a-hq-edge-acl-out-in-counters.png) |
| 10 | Guest and ATM segmentation | guest Internet only, ATM server only | pass | [20](../screenshots/20-guest-internet-only.png), [21](../screenshots/21-atm-core-bank-server-only.png), [24a](../screenshots/24a-hq-core-acl-guest-counters.png) |
| 11 | Teller restrictions | ATM and back-office networks blocked | pass | [22a](../screenshots/22a-teller-blocked-to-atm-network.png), [22b](../screenshots/22b-teller-blocked-to-backoffice.png) |
| 12 | Management hardening | SSH only, Telnet refused | pass | [25](../screenshots/25-ssh-login-banner.png), [26](../screenshots/26-telnet-refused.png), [27a](../screenshots/27a-hq-acc1-ssh-enabled.png) |
| 13 | Port security, NTP, spare ports | sticky MACs, synchronized clock, ports down | pass | [27b](../screenshots/27b-hq-acc1-port-security.png), [28](../screenshots/28-ntp-synchronized.png), [29](../screenshots/29-hq-core-unused-ports-shutdown.png) |
| 14 | ISP failover | BGP moves to ISP-B, tunnels stay up | pass | [30a](../screenshots/30a-isp-failover-link-down.png), [30b](../screenshots/30b-isp-failover-bgp-via-isp-b.png), [30c](../screenshots/30c-isp-failover-ipsec-still-up.png), [30d](../screenshots/30d-isp-failover-restore.png) |
| 15 | Tunnel failure | traffic reroutes through DR | pass | [31a](../screenshots/31a-tunnel-failure-tunnel1-down.png), [31b](../screenshots/31b-tunnel-failure-traceroute-via-dr.png), [31c](../screenshots/31c-tunnel-failure-restore.png), [31d](../screenshots/31d-traceroute-normal-path.png) |
| 16 | HQ isolated | DR server reachable, HQ not | pass | [32a](../screenshots/32a-hq-isolated-tunnels-down.png), [32b](../screenshots/32b-hq-isolated-dr-still-reachable.png) |

Host addressing screenshots: [TELLER-PC2](../screenshots/04-pc-teller-pc2-show-ip.png), [GUEST-PC](../screenshots/04-pc-guest-pc-show-ip.png), [ATM-HQ](../screenshots/04-pc-atm-hq-show-ip.png), [TELLER-PC](../screenshots/04-pc-teller-pc-show-ip.png), [TELLER-PC1](../screenshots/04-pc-teller-pc1-show-ip.png), [DR-OPS-PC](../screenshots/04-pc-dr-ops-pc-show-ip.png).
