# Addressing plan and port map

## Devices

| Device | Platform | Role | Loopback / management |
|---|---|---|---|
| HQ-EDGE | Cisco c7200 (15.2(4)S5) | HQ Internet edge, BGP, NAT, tunnel hub | Lo0 10.255.255.1, Lo100 192.0.2.1 (tunnel source) |
| HQ-CORE | IOU L3 switch | HQ core, inter-VLAN routing, DHCP, NTP source | Lo0 10.255.255.2, Vlan99 10.10.99.1 |
| HQ-ACC1, HQ-ACC2, HQ-SRV-SW | IOU L2 | HQ access switches | Vlan99 10.10.99.11, .12, .13 |
| DMZ-SW | IOU L2 | DMZ switch | Vlan50 10.10.50.2 |
| RB-HUYE, RB-RUBAVU | Cisco c2691 (12.4(15)T14) | Branch routers | Lo0 10.255.255.3, 10.255.255.4 |
| RB-HUYE-SW, RB-RUBAVU-SW | IOU L2 | Branch switches | Vlan99 10.20.99.11, 10.30.99.11 |
| DR-MUSANZE | Cisco c3725 | DR site router | Lo0 10.255.255.5 |
| DR-SW | IOU L2 | DR switch | Vlan99 10.40.99.11 |
| ISP-A, ISP-B, TRANSIT | Cisco c3725 | Simulated Internet | Lo0 198.18.0.11, 198.18.0.12, 198.18.0.1 (test host) |

## VLANs and subnets

| Site | VLAN | Name | Subnet | Gateway |
|---|---|---|---|---|
| HQ | 10 | TELLER | 10.10.10.0/24 | 10.10.10.1 |
| HQ | 20 | BACKOFFICE | 10.10.20.0/24 | 10.10.20.1 |
| HQ | 30 | SERVERS | 10.10.30.0/24 | 10.10.30.1 |
| HQ | 40 | ATM-POS | 10.10.40.0/24 | 10.10.40.1 |
| HQ | 60 | GUEST | 10.10.60.0/24 | 10.10.60.1 |
| HQ | 99 | MGMT | 10.10.99.0/24 | 10.10.99.1 |
| HQ | (DMZ) | DMZ | 10.10.50.0/24 | 10.10.50.1 (HQ-EDGE Gi2/0) |
| Huye | 10 / 40 / 99 | TELLER / ATM-POS / MGMT | 10.20.10.0/24, 10.20.40.0/24, 10.20.99.0/24 | .1 on each |
| Rubavu | 10 / 40 / 99 | TELLER / ATM-POS / MGMT | 10.30.10.0/24, 10.30.40.0/24, 10.30.99.0/24 | .1 on each |
| DR | 10 / 30 / 99 | OPS / REPLICA-SERVERS / MGMT | 10.40.10.0/24, 10.40.30.0/24, 10.40.99.0/24 | .1 on each |

VLAN 999 is the unused native VLAN on every trunk and the parking VLAN for unused ports.
User PCs get addresses from DHCP (HQ-CORE serves VLANs 10, 20 and 60, each branch router serves its own staff VLAN; addresses .1 to .20 are excluded, leases start at .21).
ATMs (.10 in their VLAN 40), the core banking server 10.10.30.10 and the DR server 10.40.30.10 use static addresses.

## Links

| Link | Subnet | Addresses |
|---|---|---|
| HQ-EDGE Fa0/0 to HQ-CORE e0/0 (routed) | 10.10.0.0/30 | .2 HQ-EDGE, .1 HQ-CORE |
| HQ-EDGE Gi2/0 to DMZ-SW e0/0 | 10.10.50.0/24 | .1 HQ-EDGE, .2 DMZ-SW |
| HQ-EDGE Fa1/0 to ISP-A Fa0/0 | 198.51.100.0/30 | .2 HQ-EDGE, .1 ISP-A |
| HQ-EDGE Fa1/1 to ISP-B Fa0/0 | 198.51.100.4/30 | .6 HQ-EDGE, .5 ISP-B |
| ISP-A Fa0/1 to TRANSIT Fa0/0 | 198.51.100.8/30 | .9 ISP-A, .10 TRANSIT |
| ISP-B Fa0/1 to TRANSIT Fa0/1 | 198.51.100.12/30 | .13 ISP-B, .14 TRANSIT |
| ISP-A Fa1/0 (Vlan1) to RB-HUYE Fa0/1 | 203.0.113.0/30 | .1 ISP-A, .2 RB-HUYE |
| ISP-B Fa1/0 (Vlan1) to RB-RUBAVU Fa0/1 | 203.0.113.4/30 | .5 ISP-B, .6 RB-RUBAVU |
| TRANSIT Fa1/0 (Vlan1) to DR-MUSANZE Fa0/1 | 203.0.113.8/30 | .9 TRANSIT, .10 DR-MUSANZE |

HQ-CORE trunks: e0/1 to HQ-ACC1 (VLANs 10, 20, 60, 99), e0/2 to HQ-ACC2 (40, 99), e0/3 to HQ-SRV-SW (30, 99).
Branch and DR routers use `Fa0/0` subinterfaces toward their switch's `e0/0` trunk.

## Tunnels (GRE over IPsec, OSPF area 0)

| Tunnel | Subnet | Endpoints | OSPF cost |
|---|---|---|---|
| HQ-EDGE Tunnel1 to RB-HUYE Tunnel1 | 10.255.0.0/30 | .1 / .2 | 10 |
| HQ-EDGE Tunnel2 to RB-RUBAVU Tunnel1 | 10.255.0.4/30 | .5 / .6 | 10 |
| HQ-EDGE Tunnel3 to DR-MUSANZE Tunnel1 | 10.255.0.8/30 | .9 / .10 | 10 |
| RB-HUYE Tunnel2 to DR-MUSANZE Tunnel2 (backup) | 10.255.0.12/30 | .13 / .14 | 100 |
| RB-RUBAVU Tunnel2 to DR-MUSANZE Tunnel3 (backup) | 10.255.0.16/30 | .17 / .18 | 100 |

## BGP, NAT and public addresses

| Item | Value |
|---|---|
| AS numbers | bank 65100, ISP-A 65001, ISP-B 65002, TRANSIT 65003 |
| Bank public block | 192.0.2.0/24 (only prefix advertised to the ISPs) |
| Policy | ISP-A primary (local-preference 200); ISP-B backup (AS-path prepend x3 toward ISP-B) |
| PAT address | 192.0.2.2 |
| Static NAT | 192.0.2.10 to 10.10.50.10 (web), 192.0.2.11 to 10.10.50.11 (mail) |
| Simulated Internet host | 198.18.0.1 (TRANSIT loopback) |
