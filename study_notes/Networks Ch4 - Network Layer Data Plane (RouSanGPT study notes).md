# Networks Chapter 4: The Network Layer, Data Plane (study notes)

RouSanGPT's own study notes for Chapter 4 of the Computer Networks course (top-down
approach, Kurose & Ross). Written in our own words; follow the lecture slides for the
professor's exact notation.

## Network-layer services and protocols

- Transport segments from the sending to the receiving host: the **sender** encapsulates
  segments into **datagrams** and passes them to the link layer; the **receiver**
  delivers segments to the transport-layer protocol.
- Network-layer protocols run in **every Internet device: hosts and routers**.
- **Routers** examine the header fields in all IP datagrams passing through them, and
  move datagrams from input ports to output ports to transfer datagrams along the
  end-end path.

## Two key network-layer functions

- **Forwarding:** move packets from a router's input link to the appropriate router
  output link. Analogy: taking a trip, forwarding is the process of getting through a
  single interchange.
- **Routing:** determine the route taken by packets from source to destination
  (**routing algorithms**). Analogy: routing is the process of planning the trip from
  source to destination.

## Data plane and control plane

- **Data plane:** **local**, per-router function; determines how a datagram arriving on
  a router input port is forwarded to a router output port (in nanoseconds, in
  hardware).
- **Control plane:** **network-wide** logic; determines how a datagram is routed among
  routers along the end-end path from the source host to the destination host. Two
  approaches:
  - **traditional routing algorithms:** implemented in routers (per-router control
    plane: individual routing algorithm components in each and every router interact
    in the control plane).
  - **software-defined networking (SDN):** implemented in (remote) servers: a remote
    controller computes and installs forwarding tables in routers.

## Network service model

- What service model for the "channel" transporting datagrams from sender to receiver?
- Example services for **individual datagrams:** guaranteed delivery; guaranteed
  delivery with less than 40 ms delay.
- Example services for a **flow of datagrams:** in-order datagram delivery; guaranteed
  minimum bandwidth to the flow; restrictions on changes in inter-packet spacing.

| Network architecture | Service model | Bandwidth | Loss | Order | Timing |
|---|---|---|---|---|---|
| Internet | best effort | none | no | no | no |
| ATM | Constant Bit Rate | constant rate | yes | yes | yes |
| ATM | Available Bit Rate | guaranteed min | no | yes | no |
| Internet | Intserv Guaranteed (RFC 1633) | yes | yes | yes | yes |
| Internet | Diffserv (RFC 2475) | possible | possibly | possibly | no |

- **Internet "best effort" service model:** no guarantees on successful datagram
  delivery to the destination, on timing or order of delivery, or on bandwidth available
  to the end-end flow.
- **Reflections on best-effort service:** the simplicity of the mechanism has allowed the
  Internet to be widely deployed and adopted; sufficient provisioning of bandwidth
  allows real-time applications (interactive voice, video) to perform "good enough" for
  "most of the time"; replicated, application-layer distributed services (data centers,
  CDNs) connecting close to clients' networks allow services to be provided from
  multiple locations; congestion control of "elastic" services helps. It's hard to argue
  with the success of the best-effort service model.

## Router architecture overview

- High-level view of a generic router architecture:
  - **Routing processor** (control plane, software, operating in the millisecond time
    frame): routing, management.
  - **High-speed switching fabric** (forwarding data plane, hardware, operating in the
    nanosecond time frame).
  - **Router input ports** and **router output ports**.
- A router is a specialized computer: CPU, RAM, flash/NVRAM, ROM, an operating system
  (for Cisco routers, IOS), and interfaces; it is configured through a command-line
  interface (CLI) with commands for basic router and switch configuration.

## Input port functions

- **Line termination:** physical layer, bit-level reception.
- **Link-layer protocol (receive):** for example Ethernet.
- **Lookup, forwarding, queueing (decentralized switching):** using header field values,
  look up the output port using the forwarding table in the input port memory ("match
  plus action"). Goal: complete input port processing at "line speed". **Input port
  queueing:** if datagrams arrive faster than the forwarding rate into the switch fabric.
  - **destination-based forwarding:** forward based only on the destination IP address
    (traditional).
  - **generalized forwarding:** forward based on any set of header field values.

## Destination-based forwarding and longest prefix matching

- A forwarding table maps **destination address ranges** to link interfaces:

| Destination address range | Link interface |
|---|---|
| 11001000 00010111 00010000 00000000 through 11001000 00010111 00010111 11111111 | 0 |
| 11001000 00010111 00011000 00000000 through 11001000 00010111 00011000 11111111 | 1 |
| 11001000 00010111 00011001 00000000 through 11001000 00010111 00011111 11111111 | 2 |
| otherwise | 3 |

- The same table written with prefixes (`*` = don't care):

| Destination address prefix | Link interface |
|---|---|
| 11001000 00010111 00010*** ******** | 0 |
| 11001000 00010111 00011000 ******** | 1 |
| 11001000 00010111 00011*** ******** | 2 |
| otherwise | 3 |

- **Longest prefix match:** when looking for the forwarding table entry for a given
  destination address, use the **longest** address prefix that matches the destination
  address.
- Examples: 11001000 00010111 00010110 10100001 → matches only the first prefix →
  **link 0**. 11001000 00010111 00011000 10101010 → matches both the second (24-bit) and
  the third (21-bit) prefix → the longest wins → **link 1**.
- Longest prefix matching is often performed using **ternary content addressable
  memories (TCAMs)**: content addressable (present an address to the TCAM, retrieve the
  address in one clock cycle, regardless of table size). Cisco Catalyst: about 1 million
  routing table entries in TCAM.

## Switching fabrics

- Transfer a packet from the input link to the appropriate output link.
- **Switching rate:** the rate at which packets can be transferred from inputs to
  outputs; often measured as a multiple of the input/output line rate; with N inputs, a
  switching rate of N times the line rate is desirable.
- Three major types:
  - **Switching via memory:** first-generation routers: traditional computers with
    switching under direct control of the CPU; the packet is copied to the system's
    memory; speed is limited by memory bandwidth (**2 bus crossings per datagram**).
  - **Switching via a bus:** a datagram goes from the input port memory to the output
    port memory via a shared bus; **bus contention:** the switching speed is limited by
    the bus bandwidth (32 Gbps bus, Cisco 5600: sufficient speed for access routers).
  - **Switching via an interconnection network:** Crossbar, Clos networks and other
    interconnection nets, initially developed to connect processors in multiprocessors.
    **Multistage switch:** an n×n switch built from multiple stages of smaller switches.
    **Exploiting parallelism:** fragment the datagram into fixed-length cells on entry,
    switch the cells through the fabric, reassemble the datagram at the exit. Scaling,
    using multiple switching "planes" in parallel: speedup and scaleup via parallelism
    (Cisco CRS router: basic unit of 8 switching planes, each plane a 3-stage
    interconnection network; up to 100s of Tbps switching capacity).

## Input port queueing

- If the switch fabric is slower than the input ports combined, queueing may occur at
  the input queues: queueing delay and loss due to input buffer overflow.
- **Head-of-the-Line (HOL) blocking:** a queued datagram at the front of the queue
  prevents others in the queue from moving forward. Example: two packets at the front of
  different input queues want the same output port: only one can be transferred, and
  the packet behind the blocked one (destined to a free output) must wait too.

## Output port queueing and buffering

- **Buffering** is required when datagrams arrive from the fabric faster than the link
  transmission rate. **Drop policy:** which datagrams to drop if there are no free
  buffers? Datagrams can be lost due to congestion and lack of buffers.
- **Scheduling discipline:** chooses among queued datagrams for transmission. Priority
  scheduling: who gets the best performance; **network neutrality**.
- Buffering when the arrival rate via the switch exceeds the output line speed:
  queueing (delay) and loss due to output port buffer overflow.

## How much buffering?

- **RFC 3439 rule of thumb:** average buffering equal to a "typical" RTT (say 250 ms)
  times the link capacity C: for example C = 10 Gbps link: 2.5 Gbit buffer.
- More recent recommendation: with **N flows**, buffering equal to **RTT · C / √N**.
- But **too much buffering can increase delays** (particularly in home routers): long
  RTTs give poor performance for real-time apps and sluggish TCP response. Recall
  delay-based congestion control: "keep the bottleneck link just full enough (busy) but
  no fuller" (**bufferbloat** is the problem of excessive buffering).

## Buffer management and packet scheduling

- **Buffer management:**
  - **drop:** which packet to add or drop when the buffers are full. **Tail drop:** drop
    the arriving packet. **Priority:** drop/remove on a priority basis.
  - **marking:** which packets to mark to signal congestion (ECN, RED).
- **Packet scheduling:** deciding which packet to send next on the link:
  - **FCFS (first come, first served), also FIFO:** packets transmitted in order of
    arrival to the output port. Also known as First-In-First-Out (real-world examples:
    queues at a counter).
  - **Priority:** arriving traffic is classified and queued by class (any header fields
    can be used for classification). Send a packet from the **highest-priority queue**
    that has buffered packets; FCFS within a priority class.
  - **Round Robin (RR):** arriving traffic is classified and queued by class; the server
    cyclically, repeatedly scans the class queues, sending one complete packet from each
    class (if available) in turn.
  - **Weighted Fair Queuing (WFQ):** a generalized Round Robin; each class i has weight
    w_i and gets a weighted amount of service in each cycle: **w_i / Σ_j w_j**. Gives a
    minimum bandwidth guarantee (per traffic class).

## Network neutrality

- **Technical:** how an ISP should share/allocate its resources (packet scheduling and
  buffer management are the mechanisms).
- **Social, economic principles:** protecting free speech; encouraging innovation and
  competition.
- **Enforced legal rules and policies.** Different countries have different "takes" on
  network neutrality. 2015 US FCC Order on Protecting and Promoting an Open Internet:
  three "clear, bright line" rules: **no blocking** (shall not block lawful content,
  applications, services or non-harmful devices), **no throttling** (shall not impair or
  degrade lawful Internet traffic on the basis of content, applications, services or
  non-harmful devices), **no paid prioritization** (shall not engage in paid
  prioritization).

## The Internet network layer

- Host and router network-layer functions include:
  - **IP protocol:** datagram format, addressing, packet handling conventions.
  - **Routing protocols:** path selection (OSPF, BGP) producing the forwarding table.
  - **ICMP protocol:** error reporting, router "signaling".
- Above: the transport layer (TCP, UDP); below: the link layer and physical layer.

## IP datagram format (IPv4)

- 32 bits wide; fields:
  - **ver:** IP protocol version number (4)
  - **head. len:** header length (in 32-bit words; 5 without options = 20 bytes)
  - **type of service:** diffserv (0:5) and ECN (6:7)
  - **length:** total datagram length in bytes (header + data), up to 65535 bytes
    (typically 1500 bytes or less)
  - **16-bit identifier**, **flags**, **fragment offset**: for fragmentation/reassembly
  - **TTL (time to live):** remaining maximum hops (decremented at each router)
  - **upper layer:** the upper-layer protocol to deliver the payload to (for example 6 =
    TCP, 17 = UDP)
  - **header checksum** (of the header only, recomputed at each router since TTL
    changes)
  - **source IP address** (32 bits), **destination IP address** (32 bits)
  - **options** (if any): for example timestamp, record route taken
  - **payload data** (variable length, typically a TCP or UDP segment)
- **Overhead:** 20 bytes of TCP header + 20 bytes of IP header = 40 bytes + app-layer
  overhead for TCP+IP.

## IP fragmentation and reassembly

- Network links have an **MTU** (maximum transfer size): the largest possible link-level
  frame. Different link types have different MTUs (for example Ethernet MTU = 1500 bytes;
  Wi-Fi 2304 bytes).
- A large IP datagram is divided ("fragmented") within the net: one datagram becomes
  several datagrams, "reassembled" **only at the destination**. IP header bits identify
  and order the related fragments.
- **Fragment offset** is counted in units of **8 bytes**; the **flag** (more fragments,
  MF) is 1 on every fragment except the last.
- **Worked example:** a **4000-byte datagram** (20-byte header + **3980 bytes of data**),
  ID = x, sent over a link with **MTU = 1500 bytes**: each fragment can carry at most
  1500 − 20 = 1480 data bytes (1480 is a multiple of 8, as required).

| Fragment | Total length | Data bytes | ID | Fragflag (MF) | Offset |
|---|---|---|---|---|---|
| 1 | 1500 | 1480 | x | 1 | 0 |
| 2 | 1500 | 1480 | x | 1 | 185 (= 1480/8) |
| 3 | 1040 | 1020 | x | 0 | 370 (= 2960/8) |

- Check: 1480 + 1480 + 1020 = 3980 data bytes.

## IP addressing: introduction

- **IP address:** a 32-bit identifier associated with each host or router **interface**.
- **Interface:** the connection between a host/router and a physical link. Routers
  typically have multiple interfaces; a host typically has one or two interfaces (for
  example wired Ethernet and wireless 802.11).
- **Dotted-decimal notation:** 223.1.1.1 = 11011111 00000001 00000001 00000001
  (each of the four bytes written in decimal).
- How are interfaces actually connected? Wired Ethernet interfaces are connected by
  Ethernet switches; wireless WiFi interfaces are connected by a WiFi base station.

## Subnets

- **What's a subnet?** Device interfaces that can physically reach each other **without
  passing through an intervening router**.
- IP addresses have structure: the **subnet part** (the high-order bits: devices in the
  same subnet have common high-order bits) and the **host part** (the remaining
  low-order bits).
- **Recipe for defining subnets:** detach each interface from its host or router,
  creating "islands" of isolated networks; each isolated network is called a subnet.
- Example: **subnet 223.1.1.0/24**: the **/24 subnet mask** means the high-order 24
  bits are the subnet part of the IP address. Three routers interconnected in a
  triangle create 6 subnets: the three host LANs and the three point-to-point links
  between the routers (for example 223.1.9.0/24, 223.1.8.0/24, 223.1.7.0/24).

## CIDR: Classless InterDomain Routing

- **CIDR** (pronounced "cider"): the subnet portion of the address can be of **arbitrary
  length**. Address format: **a.b.c.d/x**, where x is the number of bits in the subnet
  portion of the address.
- Example: **200.23.16.0/23** = 11001000 00010111 0001000**0** 00000000: the first 23
  bits are the subnet part, the last 9 bits are the host part.
- **Subnet mask:** /23 written in dotted decimal is 255.255.254.0.
- Before CIDR: **classful addressing** (class A /8, class B /16, class C /24), which
  wasted addresses (an organization needing 2000 addresses had to take a class B with
  65,534).

## Subnetting calculations (worked examples)

- **Host counts for a /n network:** total addresses = 2^(32−n); usable host addresses =
  2^(32−n) − 2 (the all-0s host part is the **network address**, the all-1s host part is
  the **broadcast address**).
- **192.168.1.0/26:** mask 255.255.255.192; 2^6 = 64 addresses; network address
  192.168.1.0; broadcast 192.168.1.63; usable hosts 192.168.1.1 to 192.168.1.62 =
  **62 hosts**.
- **Splitting 192.168.1.0/24 into 4 equal subnets:** borrow 2 bits → /26 subnets:
  192.168.1.0/26, 192.168.1.64/26, 192.168.1.128/26, 192.168.1.192/26 (62 usable hosts
  each).
- **Which subnet is 200.23.21.130/22 in?** /22 → mask 255.255.252.0; the third byte
  21 = 000101|01; keep the top 6 bits → 000101|00 = 20: the network is
  **200.23.20.0/22**; broadcast 200.23.23.255; 1022 usable hosts.

## How does a host get an IP address: DHCP

- Hard-coded by the system administrator in a config file (UNIX: /etc/rc.config), or
  **DHCP: Dynamic Host Configuration Protocol:** dynamically get an address from a
  server ("plug-and-play").
- **Goal:** a host dynamically obtains an IP address from a network server when it
  "joins" the network: it can renew its lease on the address in use; allows reuse of
  addresses (holding an address only while connected/on); supports mobile users who join
  and leave the network.
- **DHCP overview (4 messages):**
  1. host broadcasts a **DHCP discover** message (optional)
  2. DHCP server responds with a **DHCP offer** message (optional)
  3. host requests an IP address: **DHCP request** message
  4. DHCP server sends the address: **DHCP ack** message
- The DHCP server is typically co-located in the router, serving all subnets to which
  the router is attached. Messages: client src 0.0.0.0, port 68 → broadcast
  255.255.255.255, port 67 (DHCP runs over **UDP**). Each message carries a transaction
  ID so the client can match replies.
- **More than the IP address:** DHCP can also return the address of the **first-hop
  router** for the client, the name and IP address of the **DNS server**, and the
  **network mask** (indicating the network versus host portion of the address).
- **DHCP example:** a connecting laptop uses DHCP to get its IP address, the address of
  the first-hop router and the address of the DNS server. The DHCP REQUEST message is
  encapsulated in UDP, encapsulated in IP, encapsulated in Ethernet; the Ethernet frame
  is broadcast (dest: FFFFFFFFFFFF) on the LAN, received at the router running the DHCP
  server; demuxed up to DHCP. The DHCP server formulates a DHCP ACK containing the
  client's IP address, the IP address of the first-hop router for the client, and the
  name and IP address of the DNS server; it is encapsulated and forwarded to the client,
  demuxing up to DHCP at the client. The client now knows its IP address, the name and
  IP address of its DNS server, and the IP address of its first-hop router.

## How does a network get the subnet part of its address: hierarchical addressing

- It gets an allocated portion of its provider ISP's address space. Example: the ISP's
  block 200.23.16.0/**20** can be divided into **8 blocks of /23**:
  Organization 0: 200.23.16.0/23; Organization 1: 200.23.18.0/23; Organization 2:
  200.23.20.0/23; ...; Organization 7: 200.23.30.0/23.
- **Hierarchical addressing allows efficient advertisement of routing information
  (route aggregation):** "Fly-By-Night-ISP" advertises "send me anything with addresses
  beginning 200.23.16.0/20" instead of the 8 organizations' prefixes.
- **More specific routes:** if Organization 1 moves to ISPs-R-Us, ISPs-R-Us advertises
  the more specific route "send me anything with addresses beginning 200.23.18.0/23"
  together with its own block; by longest prefix matching, traffic for Organization 1
  goes to ISPs-R-Us.
- **How does an ISP get a block of addresses?** From **ICANN** (Internet Corporation for
  Assigned Names and Numbers): allocates IP addresses through 5 regional registries
  (RRs), which may then allocate to local registries; manages the DNS root zone,
  including delegation of individual TLD (.com, .edu, ...) management.
- **Are there enough 32-bit IP addresses?** ICANN allocated the last chunk of IPv4
  addresses to RRs in 2011. NAT (next) helps IPv4 address space exhaustion; IPv6 has a
  128-bit address space.

## NAT: network address translation

- All devices in the local network share just **one IPv4 address** as far as the outside
  world is concerned. All datagrams leaving the local network have the same source NAT
  IP address (for example 138.76.29.7) but different source port numbers. Datagrams with
  a source or destination in this network have a 10.0.0/24 address for source or
  destination (as usual).
- **Advantages:** just one IP address needed from the provider ISP for all devices; can
  change the addresses of hosts in the local network without notifying the outside
  world; can change the ISP without changing the addresses of devices in the local
  network; security: devices inside the local net are not directly addressable or
  visible to the outside world.
- **Implementation:** the NAT router must (transparently):
  - **outgoing datagrams:** replace (source IP address, port #) of every outgoing
    datagram with (NAT IP address, new port #); remote clients/servers respond using
    (NAT IP address, new port #) as the destination address.
  - **remember (in the NAT translation table)** every (source IP address, port #) to
    (NAT IP address, new port #) translation pair.
  - **incoming datagrams:** replace (NAT IP address, new port #) in the destination
    fields of every incoming datagram with the corresponding (source IP address, port #)
    stored in the NAT table.
- **Example:** host 10.0.0.1 sends a datagram to 128.119.40.186, 80 from source
  10.0.0.1, 3345; the NAT router changes the source address to 138.76.29.7, 5001 and
  updates the table (WAN side 138.76.29.7, 5001 ↔ LAN side 10.0.0.1, 3345); the reply
  arrives with destination 138.76.29.7, 5001; the NAT router changes the destination to
  10.0.0.1, 3345.
- **Private address ranges** (usable only inside local networks): 10/8, 172.16/12,
  192.168/16.
- **NAT has been controversial:** routers "should" only process up to layer 3; the
  address "shortage" should be solved by IPv6; it violates the end-to-end argument (the
  port # is manipulated by a network-layer device); **NAT traversal:** what if a client
  wants to connect to a server behind NAT? But NAT is here to stay: extensively used in
  home and institutional nets, and in 4G/5G cellular nets.

## IPv6

- **Initial motivation:** the 32-bit IPv4 address space would be completely allocated.
- **Additional motivation:** speed processing/forwarding: a **40-byte fixed-length
  header**; enable different network-layer treatment of "flows".
- **IPv6 datagram format:**
  - **priority (traffic class):** identifies the priority among datagrams in a flow
  - **flow label:** identifies datagrams in the same "flow" (the concept of "flow" is not
    well defined)
  - **payload length**, **next header** (the upper-layer protocol for data), **hop limit**
  - **128-bit source and destination IPv6 addresses**
  - payload (data)
- **What's missing (compared with IPv4):** no checksum (to speed processing at routers);
  **no fragmentation/reassembly** (a router that gets a datagram too large for the link
  drops it and sends an ICMPv6 "Packet Too Big" message back to the source); no options
  (available as an upper-layer, next-header protocol at the router).
- **Transition from IPv4 to IPv6:** not all routers can be upgraded simultaneously; no
  "flag days". How will the network operate with mixed IPv4 and IPv6 routers?
  **Tunneling:** an IPv6 datagram is carried as the **payload in an IPv4 datagram** among
  IPv4 routers ("packet within a packet"; tunneling is used extensively in other
  contexts too: 4G/5G).
- Logical view: IPv6 routers A and B connected by an IPv6 tunnel; physical view: the
  tunnel is a path of IPv4 routers C, D in the middle. The flow: A → B carries an IPv6
  datagram (src A, dest F); at B, it is wrapped in an IPv4 datagram (src B, dest E); the
  IPv4 routers forward it; at E it is unwrapped and forwarded as IPv6 to F.
- **IPv6 adoption:** Google: about 30%-40% of clients access services via IPv6; NIST:
  1/3 of all US government domains are IPv6 capable. It has taken a long time (25 years
  and counting) to deploy and use: think of application-level changes in the last 25
  years: the WWW, social media, streaming media, gaming, telepresence...

## Generalized forwarding and SDN (match plus action)

- **Review:** each router contains a **forwarding table** (also called a **flow table**).
  "Match plus action" abstraction: match bits in the arriving packet, take action.
  - **destination-based forwarding:** forward based on the destination IP address.
  - **generalized forwarding:** many header fields can determine the action; many
    actions are possible: **drop/copy/modify/log** the packet.
- **Flow table abstraction:** a flow is defined by header field values (in link-, network-
  and transport-layer fields). Generalized forwarding: simple packet-handling rules:
  **match:** pattern values in packet header fields; **actions:** for a matched packet,
  drop, forward, modify the matched packet, or send the matched packet to the controller;
  **priority:** disambiguate overlapping patterns; **counters:** number of bytes and
  number of packets.
- **OpenFlow flow table entries:** match on switch port, MAC src, MAC dst, Eth type,
  VLAN ID, VLAN priority, IP src, IP dst, IP protocol, IP ToS, TCP/UDP src port,
  TCP/UDP dst port. Actions: forward the packet to port(s), drop the packet, modify
  fields in the header(s), encapsulate and forward to the controller. Stats: packet and
  byte counters.
- Examples: destination-based forwarding: IP datagrams destined to IP address 51.6.0.8
  should be forwarded to router output port 6. **Firewall:** block (do not forward) all
  datagrams destined to TCP port 22 (ssh port #); block (do not forward) all datagrams
  sent by host 128.119.1.1. **Layer-2 forwarding:** layer-2 frames with destination MAC
  address 22:A7:23:11:E1:02 should be forwarded to output port 3.
- **The OpenFlow abstraction unifies:** **router** (match: longest destination IP prefix;
  action: forward out a link), **switch** (match: destination MAC address; action:
  forward or flood), **firewall** (match: IP addresses and TCP/UDP port numbers; action:
  permit or deny), **NAT** (match: IP address and port; action: rewrite address and port).

## Middleboxes

- **Middlebox (RFC 3234):** "any intermediary box performing functions apart from normal,
  standard functions of an IP router on the data path between a source host and
  destination host".
- Examples: **NAT** (home, cellular, institutional), **application-specific** (service
  providers, institutional, CDN), **firewalls, IDS** (corporate, institutional, service
  providers, ISPs), **load balancers** (corporate, service provider, data center, mobile
  nets), **caches** (service provider, mobile, CDNs).
- Initially proprietary (closed) hardware solutions; a move toward "whitebox" hardware
  implementing open APIs; **NFV (network functions virtualization):** programmable
  services over whitebox networking, compute and storage.
- **The IP hourglass:** the Internet's "thin waist": **one** network-layer protocol: IP;
  must be implemented by every (billions) of Internet-connected devices; many protocols
  in the physical, link, transport and application layers. The middle-age hourglass has
  middleboxes operating inside the network ("love handles": NAT, caching, NFV, firewalls).
- **Architectural principles of the Internet (RFC 1958):** "the goal is connectivity,
  the tool is the Internet Protocol, and the intelligence is end to end rather than
  hidden in the network". Three cornerstone beliefs: simple connectivity, the IP
  protocol (that narrow waist), intelligence and complexity at the network edge.
- **The end-end argument:** some network functionality (for example reliable data
  transfer, congestion) can be implemented in the network or at the network edge. "The
  function in question can completely and correctly be implemented only with the
  knowledge and help of the application standing at the end points of the communication
  system. Therefore, providing that questioned function as a feature of the
  communication system itself is not possible."

## Key facts of Chapter 4 (summary)

| Item | Value |
|---|---|
| IPv4 header (no options) | 20 bytes |
| IPv6 header | 40 bytes, fixed |
| Usable hosts in a /n | 2^(32−n) − 2 |
| Fragment offset unit | 8 bytes |
| Fragment data size for MTU M | largest multiple of 8 ≤ M − 20 |
| WFQ share of class i | w_i / Σ w_j |
| Buffer rule of thumb | RTT · C (or RTT · C / √N with N flows) |
| DHCP ports | client 68, server 67 (UDP) |
| Private IPv4 ranges | 10/8, 172.16/12, 192.168/16 |
