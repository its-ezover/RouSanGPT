# Networks Chapter 6: The Link Layer and LANs (study notes)

RouSanGPT's own study notes for Chapter 6 of the Computer Networks course (top-down
approach, Kurose & Ross). Written in our own words; follow the lecture slides for the
professor's exact notation.

## Link layer: introduction and terminology

- **Nodes:** hosts and routers. **Links:** communication channels that connect adjacent
  nodes along the communication path: wired links, wireless links, LANs.
- **Frame:** the layer-2 packet; encapsulates a datagram.
- The link layer has the responsibility of transferring a datagram from one node to a
  **physically adjacent** node over a link.
- A datagram is transferred by different link protocols over different links: for example
  WiFi on the first link, Ethernet on the next link. Each link protocol provides
  different services: for example it may or may not provide reliable data transfer over
  the link.
- **Transportation analogy:** a trip from Princeton to Lausanne: limo from Princeton to
  JFK, plane from JFK to Geneva, train from Geneva to Lausanne. Tourist = datagram;
  transport segment = communication link; transportation mode = link-layer protocol;
  travel agent = routing algorithm.

## Link-layer services

- **Framing, link access:** encapsulate the datagram into a frame, adding a header and
  trailer; channel access if the medium is shared; **"MAC" addresses** in frame headers
  identify source and destination (different from IP addresses!).
- **Reliable delivery between adjacent nodes:** we already know how to do this; seldom
  used on low bit-error links; wireless links have high error rates. (Q: why both
  link-level and end-end reliability?)
- **Flow control:** pacing between adjacent sending and receiving nodes.
- **Error detection:** errors caused by signal attenuation and noise; the receiver
  detects errors and signals retransmission, or drops the frame.
- **Error correction:** the receiver identifies **and corrects** bit error(s) without
  retransmission.
- **Half-duplex and full-duplex:** with half duplex, nodes at both ends of the link can
  transmit, but not at the same time.

## Where is the link layer implemented?

- In each and every host. The link layer is implemented on-chip or in a **network
  interface card (NIC)**: it implements the link and physical layers; it attaches into
  the host's system buses; a combination of hardware, software and firmware.
- **Interfaces communicating:** the sending side encapsulates the datagram in a frame and
  adds error-checking bits, reliable data transfer, flow control, etc. The receiving side
  looks for errors, reliable data transfer, flow control, etc.; extracts the datagram and
  passes it to the upper layer at the receiving side.

## Error detection: EDC bits

- **EDC:** error detection and correction bits (for example redundancy). **D:** data
  protected by error checking, may include header fields.
- **Error detection is not 100% reliable!** The protocol may miss some errors, but
  rarely; a larger EDC field yields better detection and correction.

## Parity checking

- **Single-bit parity:** detects single-bit errors. Even parity: set the parity bit so
  there is an even number of 1s. Example: data 0111000110101011 has nine 1s, so the
  even-parity bit is **1**.
- **Two-dimensional bit parity:** detect **and correct** single-bit errors. Arrange the
  data bits in i rows and j columns; compute a parity bit for each row and each column
  (plus a corner bit). A single flipped bit causes a parity error in exactly one row and
  one column: their intersection locates the bit, which can be flipped back (corrected).
  Two-dimensional parity can also detect (but not correct) any combination of two errors.

## Internet checksum (review)

- **Goal:** detect errors (flipped bits) in a transmitted segment.
- **Sender:** treats the contents of the UDP segment (including UDP header fields and IP
  addresses) as a sequence of 16-bit integers; checksum = the 1s complement sum of the
  segment content; the checksum value goes into the UDP checksum field.
- **Receiver:** computes the checksum of the received segment; checks whether it equals
  the checksum field value: not equal, error detected; equal, no error detected (but
  maybe errors nonetheless).
- The checksum is used at the transport layer (software, simple); CRC is used at the link
  layer (hardware, stronger).

## Cyclic redundancy check (CRC)

- A more powerful error-detection coding.
- **D:** the data bits (given, think of them as a binary number).
- **G:** a bit pattern (the **generator**) of **r + 1 bits** (given, agreed by sender and
  receiver; its leftmost bit is 1).
- **Goal:** choose r CRC bits **R** such that **<D, R>** (D followed by R) is **exactly
  divisible by G** (mod 2): the receiver knows G, divides <D, R> by G; a non-zero
  remainder means an error is detected. CRC can detect all **burst errors of fewer than
  r + 1 bits**. Widely used in practice (Ethernet, 802.11 WiFi).
- All arithmetic is **modulo 2 without carries**: addition and subtraction are both XOR.
- **We want:** D · 2^r XOR R = n·G. Equivalently: if we divide D · 2^r by G, we want the
  remainder R:  **R = remainder[ D · 2^r / G ]**.
- **Worked example:** D = **101110**, G = **1001** (so r = 3).
  - Append r = 3 zeros: D · 2^3 = 101110**000**.
  - Long division mod 2 (XOR) by 1001:
    - 1011 XOR 1001 = 0010 → bring down bits: 0101 (leading bit 0: quotient bit 0) →
      1010 XOR 1001 = 0011 → 0110 (leading 0) → 1100 XOR 1001 = 0101 → 1010 XOR 1001 =
      0011.
  - The remainder is **R = 011**; the transmitted bits are **101110 011**.
  - Check at the receiver: 101110011 divided by 1001 leaves remainder 000: no error
    detected.
- Another check value: D = 1101011111 with G = 10011 (r = 4) gives R = 0010.

## Multiple access links and protocols

- Two types of "links":
  - **point-to-point:** point-to-point link between an Ethernet switch and a host; PPP for
    dial-up access.
  - **broadcast (shared wire or medium):** old-fashioned Ethernet, upstream HFC in
    cable-based access networks, 802.11 wireless LAN, 4G/5G, satellite.
- **Multiple access protocols:** a single shared broadcast channel; two or more
  simultaneous transmissions by nodes cause interference: a **collision** if a node
  receives two or more signals at the same time.
- A multiple access protocol is a distributed algorithm that determines how nodes share
  the channel, i.e. determines when a node can transmit; communication about channel
  sharing must use the channel itself: no out-of-band channel for coordination.

## An ideal multiple access protocol

- Given: a multiple access channel (MAC) of rate R bps. Desiderata:
  1. when one node wants to transmit, it can send at rate R.
  2. when M nodes want to transmit, each can send at an average rate R/M.
  3. fully decentralized: no special node to coordinate transmissions; no
     synchronization of clocks, slots.
  4. simple.

## MAC protocols: a taxonomy

- Three broad classes:
  - **channel partitioning:** divide the channel into smaller "pieces" (time slots,
    frequency, code); allocate a piece to a node for exclusive use.
  - **random access:** the channel is not divided, collisions are allowed; "recover"
    from collisions.
  - **"taking turns":** nodes take turns, but nodes with more to send can take longer
    turns.

## Channel partitioning: TDMA and FDMA

- **TDMA: time division multiple access:** access to the channel in "rounds"; each
  station gets a fixed-length slot (length = packet transmission time) in each round;
  unused slots go idle. Example: a 6-station LAN, 1, 3, 4 have packets to send, slots
  2, 5, 6 idle.
- **FDMA: frequency division multiple access:** the channel spectrum is divided into
  frequency bands; each station is assigned a fixed frequency band; unused transmission
  time in frequency bands goes idle. Example: a 6-station LAN, 1, 3, 4 have packets to
  send, frequency bands 2, 5, 6 idle.

## Random access protocols

- When a node has a packet to send: transmit at the full channel data rate R; no a priori
  coordination among nodes.
- Two or more transmitting nodes: "collision".
- A **random access MAC protocol** specifies how to detect collisions and how to recover
  from collisions (for example via delayed retransmissions).
- Examples: ALOHA, slotted ALOHA, CSMA, CSMA/CD, CSMA/CA.

## Slotted ALOHA

- **Assumptions:** all frames are the same size; time is divided into equal-size slots
  (the time to transmit 1 frame); nodes start to transmit only at the beginning of a
  slot; nodes are synchronized; if 2 or more nodes transmit in a slot, all nodes detect
  the collision.
- **Operation:** when a node obtains a fresh frame, it transmits in the next slot. If no
  collision: the node can send a new frame in the next slot. If collision: the node
  retransmits the frame in each subsequent slot **with probability p** until success
  (randomization: why?).
- **Pros:** a single active node can continuously transmit at the full rate of the
  channel; highly decentralized: only the slots in nodes need to be in sync; simple.
- **Cons:** collisions, wasting slots; idle slots; nodes may be able to detect a collision
  in less than the time to transmit a packet; clock synchronization.
- **Efficiency:** the long-run fraction of successful slots (many nodes, all with many
  frames to send).
  - Suppose N nodes with many frames to send, each transmits in a slot with probability
    p. The probability that a given node has success in a slot = p(1 − p)^(N−1). The
    probability that **any** node has a success = **N·p(1 − p)^(N−1)**.
  - Max efficiency: find p* that maximizes N·p(1 − p)^(N−1); for many nodes, take the
    limit of N·p*(1 − p*)^(N−1) as N goes to infinity: **max efficiency = 1/e ≈ 0.37**.
  - **At best:** the channel is used for useful transmissions 37% of the time!

## Pure ALOHA

- **Unslotted ALOHA:** simpler, no synchronization. When a frame first arrives, transmit
  immediately.
- **Collision probability increases with no synchronization:** a frame sent at t0
  collides with other frames sent in [t0 − 1, t0 + 1] (the vulnerable period is two frame
  times).
- **Efficiency** = P(success by a given node) = p·(1 − p)^(N−1)·(1 − p)^(N−1); choosing the
  optimum p and letting N → ∞: **1/(2e) ≈ 0.18**. Even worse than slotted ALOHA!

## CSMA (carrier sense multiple access)

- **Simple CSMA:** listen before transmitting: if the channel is sensed idle, transmit
  the entire frame; if the channel is sensed busy, defer transmission. Human analogy:
  don't interrupt others!
- **CSMA collisions:** collisions can **still occur** with carrier sensing, because of
  propagation delay: two nodes may not hear each other's just-started transmission.
  **Collision:** the entire packet transmission time is wasted. The distance and the
  propagation delay play a role in determining the collision probability.

## CSMA/CD (collision detection)

- **CSMA/CD:** CSMA with collision detection: collisions are detected within a short
  time; colliding transmissions are aborted, reducing channel wastage.
- **Collision detection** is easy in wired networks (measure signal strengths, compare
  transmitted and received signals); difficult in wireless networks.
- Human analogy: the polite conversationalist.
- **Ethernet CSMA/CD algorithm:**
  1. The NIC receives a datagram from the network layer and creates a frame.
  2. If the NIC senses the channel: **if idle:** start frame transmission. **If busy:**
     wait until the channel is idle, then transmit.
  3. If the NIC transmits the entire frame without collision, the NIC is done with the
     frame!
  4. If the NIC detects another transmission while sending: abort, send a **jam signal**.
  5. After aborting, the NIC enters **binary (exponential) backoff:** after the m-th
     collision, the NIC chooses K at random from **{0, 1, 2, ..., 2^m − 1}**. The NIC waits
     **K · 512 bit times**, returns to step 2. More collisions: a longer backoff interval.
- Example: after the 1st collision, K is chosen from {0, 1}; after the 2nd from
  {0, 1, 2, 3}; after the 3rd from {0, ..., 7}. (Classic Ethernet caps m at 10 and gives
  up after 16 attempts.)
- **CSMA/CD efficiency:** T_prop = the max propagation delay between 2 nodes in the LAN;
  t_trans = the time to transmit a max-size frame.
  **efficiency = 1 / (1 + 5 · t_prop / t_trans)**. Efficiency goes to 1 as t_prop goes to
  0, or as t_trans goes to infinity. Better performance than ALOHA: and simple, cheap,
  decentralized!

## "Taking turns" MAC protocols

- **Channel partitioning MAC protocols:** share the channel efficiently and fairly at
  high load; inefficient at low load: delay in channel access, 1/N bandwidth allocated
  even if only 1 active node!
- **Random access MAC protocols:** efficient at low load: a single node can fully utilize
  the channel; high load: collision overhead.
- **"Taking turns" protocols:** look for the best of both worlds!
- **Polling:** a centralized controller "invites" other nodes to transmit in turn;
  typically used with "dumb" devices. Concerns: polling overhead, latency, single point of
  failure (the master). Bluetooth uses polling.
- **Token passing:** a control **token** message is explicitly passed from one node to the
  next, sequentially; transmit while holding the token. Concerns: token overhead,
  latency, single point of failure (the token).

## Cable access network: FDM, TDM and random access

- Multiple downstream (broadcast) FDM channels: up to 1.6 Gbps/channel; a single CMTS
  transmits into the channels. Multiple upstream channels (up to 1 Gbps/channel):
  **multiple access:** all users contend (random access) for certain upstream channel
  time slots; others are assigned TDM.
- **DOCSIS:** data over cable service interface specification: FDM over upstream and
  downstream frequency channels; TDM upstream: some slots assigned, some have contention.
  A downstream MAP frame assigns upstream slots; requests for upstream slots (and data)
  are transmitted with random access (binary backoff) in selected slots.

## LANs: MAC addresses

- **32-bit IP address:** a network-layer address for an interface; used for layer-3
  (network layer) forwarding; for example 128.119.13.76.
- **MAC (or LAN, or physical, or Ethernet) address:** function: used "locally" to get a
  frame from one interface to another physically connected interface (same subnet, in the
  IP-addressing sense). A **48-bit MAC address** (for most LANs) is burned into the NIC
  ROM, also sometimes software settable. For example **1A-2F-BB-76-09-AD** (hexadecimal
  (base 16) notation; each "numeral" represents 4 bits).
- Each interface on a LAN has a unique 48-bit MAC address and a locally unique 32-bit IP
  address. The broadcast MAC address is **FF-FF-FF-FF-FF-FF**.
- **MAC address allocation** is administered by the IEEE: the manufacturer buys a portion
  of the MAC address space (to assure uniqueness).
- **Analogy:** MAC address: like a Social Security number; IP address: like a postal
  address. **MAC flat address: portability:** a NIC can be moved from one LAN to another.
  **IP hierarchical address: NOT portable:** the address depends on the IP subnet to which
  the node is attached.

## ARP: address resolution protocol

- **Question:** how to determine an interface's MAC address, knowing its IP address?
- **ARP table:** each IP node (host, router) on the LAN has a table: IP/MAC address
  mappings for some LAN nodes: **< IP address; MAC address; TTL >**. **TTL (Time To
  Live):** the time after which the address mapping will be forgotten (typically
  **20 min**).
- **ARP protocol in action:** example: A wants to send a datagram to B, and B's MAC
  address is not in A's ARP table, so A uses ARP to find B's MAC address:
  1. A **broadcasts** an ARP query containing B's IP address: destination MAC address =
     FF-FF-FF-FF-FF-FF; all nodes on the LAN receive the ARP query.
  2. B replies to A with an ARP response, giving its MAC address (sent unicast to A).
  3. A receives B's reply and adds a B entry into its local ARP table.
- ARP is "plug-and-play": nodes create their ARP tables without intervention.

## Addressing: routing to another subnet

- **Walkthrough:** sending a datagram from A to B via router R. Focus on addressing at
  the IP (datagram) and MAC layer (frame) levels; assume that A knows B's IP address,
  A knows the IP address of the first-hop router R (how? DHCP), and A knows R's MAC
  address (how? ARP).
  1. A creates an IP datagram with IP source A, destination B. A creates a link-layer
     frame containing the A-to-B IP datagram: **the R's MAC address is the frame's
     destination**.
  2. The frame is sent from A to R; the frame is received at R, the datagram is removed,
     passed up to IP.
  3. R determines the outgoing interface, passes the datagram with IP source A,
     destination B to the link layer.
  4. R creates a link-layer frame containing the A-to-B IP datagram. **The frame
     destination address is B's MAC address**; the source is R's outgoing interface MAC.
  5. The frame is transmitted from R to B; B receives the frame and extracts the IP
     datagram with destination B; B passes the datagram up the protocol stack to IP.
- Key point: the **IP addresses stay the same** end to end (A → B); the **MAC addresses
  change at every hop**.

## Ethernet

- The "dominant" wired LAN technology: the first widely used LAN technology; simple,
  cheap; kept up with the speed race: 10 Mbps to 400 Gbps; a single chip, multiple speeds.
  ("Metcalfe's Ethernet sketch".)
- **Physical topology:** **bus:** popular through the mid 90s: all nodes in the same
  collision domain (can collide with each other). **Switched:** prevails today: an active
  link-layer 2 **switch** in the center; each "spoke" runs a (separate) Ethernet protocol
  (nodes do not collide with each other).
- **Ethernet frame structure:** the sending interface encapsulates an IP datagram (or
  other network-layer protocol packet) in an Ethernet frame:
  - **preamble (8 bytes):** used to synchronize receiver and sender clock rates: 7 bytes
    of 10101010 followed by one byte of 10101011 (the start frame delimiter).
  - **addresses:** 6-byte source and destination MAC addresses. If the adapter receives a
    frame with a matching destination address, or with the broadcast address (for example
    an ARP packet), it passes the data in the frame to the network-layer protocol;
    otherwise, the adapter discards the frame.
  - **type (2 bytes):** indicates the higher-layer protocol: mostly IP (0x0800), but
    others are possible (Novell IPX, AppleTalk, ARP 0x0806); used to demultiplex up at
    the receiver.
  - **data (payload): 46 to 1500 bytes.**
  - **CRC (4 bytes):** cyclic redundancy check at the receiver: an error detected means
    the frame is dropped.
- **Ethernet: unreliable, connectionless:** **connectionless:** no handshaking between
  sending and receiving NICs. **Unreliable:** the receiving NIC doesn't send ACKs or NAKs
  to the sending NIC: data in dropped frames is recovered only if the initial sender uses
  a higher-layer rdt (for example TCP), otherwise the dropped data is lost. Ethernet's
  MAC protocol: **unslotted CSMA/CD with binary backoff**.
- **802.3 Ethernet standards: link and physical layers:** many different Ethernet
  standards: a common MAC protocol and frame format; different speeds: 2 Mbps,
  10 Mbps, 100 Mbps, 1 Gbps, 10 Gbps, 40 Gbps, 80 Gbps; different physical layer media:
  fiber, cable (for example 100BASE-TX, 100BASE-T2, 100BASE-FX, 100BASE-T4, 100BASE-SX,
  100BASE-BX).

## Ethernet switches

- A switch is a **link-layer device: it takes an active role:** it stores and forwards
  Ethernet (or other type of) frames; examines an incoming frame's MAC address,
  **selectively** forwards the frame to one or more outgoing links when the frame is to be
  forwarded on a segment; uses CSMA/CD to access the segment.
- **Transparent:** hosts are unaware of the presence of switches.
- **Plug-and-play, self-learning:** switches do not need to be configured.
- **Multiple simultaneous transmissions:** hosts have a dedicated, direct connection to
  the switch; switches buffer packets; the Ethernet protocol is used on each incoming
  link, so: no collisions; full duplex; each link is its own collision domain.
  **Switching:** A-to-A' and B-to-B' can transmit simultaneously, without collisions (but
  A-to-A' and C-to-A' can not happen simultaneously).
- **Switch forwarding table:** Q: how does the switch know A' is reachable via
  interface 4, B' via interface 5? A: each switch has a **switch table**, each entry:
  **(MAC address of host, interface to reach host, time stamp)**: looks like a routing
  table! Q: how are entries created and maintained in the switch table? Something like a
  routing protocol? No: **self-learning**.
- **Self-learning:** the switch learns which hosts can be reached through which
  interfaces: when a frame is received, the switch "learns" the location of the sender:
  the incoming LAN segment; it records the sender/location pair in the switch table.
- **Frame filtering/forwarding:** when a frame is received at the switch:
  1. record the incoming link and the MAC address of the sending host
  2. index the switch table using the MAC destination address
  3. if an entry is found for the destination: if the destination is on the segment from
     which the frame arrived, **drop** the frame (filter); else **forward** the frame on
     the interface indicated by the entry. Else (no entry): **flood** (forward on all
     interfaces except the arriving interface).
- **Self-learning, forwarding example:** the frame destination A' has an unknown
  location: **flood**. Destination A's location is known: **selectively send** on just one
  link.
- **Interconnecting switches:** self-learning switches can be connected together. Q:
  sending from A to G: how does S1 know to forward a frame destined to G via S4 and S3?
  A: self-learning! (Works exactly the same as in the single-switch case.)
- **Switches versus routers:** both are store-and-forward: **routers:** network-layer
  devices (examine network-layer headers); **switches:** link-layer devices (examine
  link-layer headers). Both have forwarding tables: **routers:** compute tables using
  routing algorithms, IP addresses; **switches:** learn the forwarding table using
  flooding, learning, MAC addresses.

## Small institutional network and VLANs

- **Virtual LANs (VLANs), motivation:** Q: what happens as the LAN sizes scale, and users
  change their point of attachment? **Single broadcast domain:** scaling: all layer-2
  broadcast traffic (ARP, DHCP, unknown MAC) must cross the entire LAN; efficiency,
  security, privacy issues. **Administrative issues:** a CS user moves their office to
  EE (physically attached to the EE switch) but wants to remain logically attached to the
  CS switch.
- **Port-based VLANs:** switch(es) supporting VLAN capabilities can be configured to
  define multiple **virtual** LANs over a single physical LAN infrastructure. Switch
  ports are grouped (by the switch management software) so that a single physical switch
  operates as multiple virtual switches (for example ports 1-8 for Electrical
  Engineering (VLAN ports 1-8), ports 9-16 for Computer Science).
  - **Traffic isolation:** frames to/from ports 1-8 can only reach ports 1-8 (VLANs can
    also be defined based on the MAC addresses of endpoints, rather than the switch port).
  - **Dynamic membership:** ports can be dynamically assigned among VLANs.
  - **Forwarding between VLANs:** done via routing (just as with separate switches); in
    practice vendors sell combined switches plus routers.
- **VLANs spanning multiple switches: trunk port:** carries frames between VLANs
  defined over multiple physical switches; frames forwarded within a VLAN between
  switches can't be vanilla 802.1 frames (they must carry VLAN ID info); the **802.1Q**
  protocol adds/removes additional header fields for frames forwarded between trunk ports.
- **802.1Q VLAN frame format:** a **4-byte tag** is inserted after the source address:
  2-byte Tag Protocol Identifier (value 81-00) plus Tag Control Information (a 12-bit
  **VLAN ID** field, a 3-bit priority field like IP TOS); the CRC is recomputed.

## Data center networking

- 10s to 100s of thousands of hosts, often closely coupled, in close proximity:
  e-business (for example Amazon), content servers (for example YouTube, Akamai, Apple,
  Microsoft), search engines, data mining (for example Google).
- **Challenges:** multiple applications, each serving massive numbers of clients;
  reliability; managing/balancing load, avoiding processing, networking, data
  bottlenecks.
- **Data center network elements:** **border routers** (connections outside the data
  center); **tier-1 switches** (connecting to ~16 T-2s below); **tier-2 switches**
  (connecting to ~16 TORs below); **top of rack (TOR) switch** (one per rack: 100G-400G
  Ethernet to blades); **server racks** (20-40 server blades: hosts).
- **Multipath:** rich interconnection among switches and racks: increased throughput
  between racks (multiple routing paths possible); increased reliability via redundancy.
- **Application-layer routing: load balancer:** receives external client requests;
  directs workload within the data center; returns results to the external client
  (hiding the data center internals from the client).
- **Protocol innovations:** **link layer:** RoCE: remote DMA (RDMA) over Converged
  Ethernet. **Transport layer:** ECN (explicit congestion notification) used in
  transport-layer congestion control (DCTCP, DCQCN); experimentation with hop-by-hop
  (backpressure) congestion control. **Routing, management:** SDN widely used within and
  among organizations' data centers; place related services and data as close as possible
  (for example in the same rack or nearby rack) to minimize tier-2 and tier-1
  communication.

## Synthesis: a day in the life of a web request

- Journey down the protocol stack complete! Application, transport, network, link.
  Putting it all together: synthesis! Goal: identify, review, understand the protocols
  (at all layers) involved in a seemingly simple scenario: requesting a www page.
  Scenario: a student attaches a laptop to the campus network, requests/receives
  www.google.com.
- **Connecting to the Internet (DHCP):** the connecting laptop needs to get its own IP
  address, the address of the first-hop router, and the address of the DNS server: use
  **DHCP**. The DHCP request is encapsulated in **UDP**, encapsulated in **IP**,
  encapsulated in **802.3 Ethernet**; the Ethernet frame is **broadcast** (dest:
  FFFFFFFFFFFF) on the LAN, received at the router running the DHCP server; Ethernet is
  demuxed to IP, demuxed to UDP, demuxed to DHCP. The DHCP server formulates a **DHCP
  ACK** containing the client's IP address, the IP address of the first-hop router for the
  client, and the name and IP address of the DNS server. Encapsulation at the DHCP
  server, the frame is forwarded (**switch learning**) through the LAN, demultiplexed at
  the client; the DHCP client receives the DHCP ACK reply.
- **ARP (before DNS, before HTTP):** before sending an HTTP request, the laptop needs the
  IP address of www.google.com: **DNS**. The DNS query is created, encapsulated in UDP,
  encapsulated in IP, encapsulated in Ethernet. To send the frame to the router, the
  laptop needs the MAC address of the router interface: **ARP**. An ARP query is
  broadcast, received by the router, which replies with an ARP reply giving the MAC
  address of the router interface. The client now knows the MAC address of the first-hop
  router, so it can now send the frame containing the DNS query.
- **Using DNS:** the IP datagram containing the DNS query is forwarded via the LAN switch
  from the client to the first-hop router. The IP datagram is forwarded from the campus
  network into the Comcast network, routed (tables created by the **RIP, OSPF, IS-IS**
  and/or **BGP** routing protocols) to the DNS server; demuxed to the DNS server; the DNS
  server replies to the client with the IP address of www.google.com.
- **TCP connection carrying HTTP:** to send an HTTP request, the client first opens a
  **TCP socket** to the web server: a TCP **SYN segment** (step 1 in the TCP 3-way
  handshake) is inter-domain routed to the web server; the web server responds with a
  **TCP SYNACK** (step 2 in the TCP 3-way handshake); the TCP connection is established!
- **HTTP request/reply:** the HTTP request is sent into the TCP socket; the IP datagram
  containing the HTTP request is routed to www.google.com; the web server responds with
  an HTTP reply (containing the web page); the IP datagram containing the HTTP reply is
  routed back to the client. The web page is finally (!!!) displayed.

## Key facts of Chapter 6 (summary)

| Item | Value |
|---|---|
| CRC remainder | R = remainder[ D · 2^r / G ] (mod-2 division) |
| CRC detects | all burst errors of fewer than r + 1 bits |
| Slotted ALOHA max efficiency | 1/e ≈ 0.37 |
| Pure ALOHA max efficiency | 1/(2e) ≈ 0.18 |
| CSMA/CD efficiency | 1 / (1 + 5 · t_prop / t_trans) |
| Binary backoff after m-th collision | K from {0, ..., 2^m − 1}, wait K · 512 bit times |
| MAC address | 48 bits, hex, broadcast FF-FF-FF-FF-FF-FF |
| ARP table entry | < IP; MAC; TTL >, TTL typically 20 min |
| Ethernet frame | preamble 8 B, dest 6 B, src 6 B, type 2 B, data 46-1500 B, CRC 4 B |
| 802.1Q tag | 4 bytes (TPID 0x8100 + 12-bit VLAN ID + 3-bit priority) |
