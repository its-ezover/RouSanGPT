# Networks Chapter 1: Computer Networks and the Internet (study notes)

RouSanGPT's own study notes for Chapter 1 of the Computer Networks course (top-down
approach, Kurose & Ross). Written in our own words; follow the lecture slides for the
professor's exact notation.

## What is the Internet: the "nuts and bolts" view

- The Internet is a network of networks: billions of connected computing devices
  called **hosts** or **end systems** (laptops, phones, servers, sensors, cars) that run
  network applications at the "edge" of the network.
- **Communication links** connect them: fiber, copper, radio, satellite. A link's
  transmission rate is its **bandwidth**, measured in bits per second (bps).
- **Packet switches** forward packets (chunks of data): **routers** (network layer) and
  **link-layer switches**.
- **ISPs** (Internet Service Providers) connect end systems to the Internet and to each
  other; ISPs are themselves interconnected.
- **Protocols** control sending and receiving of messages everywhere: TCP, IP, HTTP,
  Ethernet, Wi-Fi, 4G/5G. Internet standards are written as **RFCs** (Request for
  Comments) by the **IETF** (Internet Engineering Task Force).

## What is the Internet: the "services" view

- The Internet is an **infrastructure that provides services to applications**: the
  Web, streaming video, email, games, e-commerce, social media, connected devices.
- It offers a **programming interface** (sockets) to distributed applications: hooks
  that let a sending program connect to the Internet and deliver data, much like the
  postal service offers a set of service options.

## What is a protocol

- A protocol defines **the format and the order of messages** sent and received among
  network entities, and **the actions taken** when a message is sent or received.
- Human analogy: "Hi" / "Hi" / "Got the time?" / "2:00". Each side knows what to say
  and what to expect next.
- Computer analogy: a TCP connection request, a TCP connection response, then "GET
  http://..." and the file comes back.

## The network edge and access networks

- **Hosts = clients and servers.** Servers often sit in **data centers**.
- **Access network:** the network that physically connects an end system to the first
  router on its path (the **edge router**). What matters: the transmission rate
  (bps), and whether the link is **shared or dedicated**.
- **DSL (Digital Subscriber Line):** uses the existing telephone line to the central
  office DSLAM. Data and voice use different frequency bands. Typical: under 10s of
  Mbps upstream, 10s-100 Mbps downstream. The line is dedicated (not shared) up to
  the central office.
- **Cable (HFC, hybrid fiber coax):** uses the cable-TV infrastructure; homes share
  the coaxial cable to the cable headend (CMTS). **Frequency division multiplexing
  (FDM):** different channels on different frequency bands. Asymmetric: tens to
  hundreds of Mbps (up to ~1 Gbps) downstream, less upstream. Shared access.
- **FTTH (fiber to the home):** optical fiber all the way, highest rates.
- **Home network:** modem (cable or DSL) + router/firewall/NAT + Wi-Fi access point
  + wired Ethernet, often in one box.
- **Enterprise networks (Ethernet):** typical rates 100 Mbps, 1 Gbps, 10 Gbps;
  end systems usually connect to an Ethernet switch.
- **Wireless access:** shared wireless access network connects end systems to a
  router through a base station ("access point").
  - **Wireless LANs (Wi-Fi, IEEE 802.11b/g/n/ac/ax):** within a building (~30 m),
    rates up to hundreds of Mbps.
  - **Wide-area cellular (4G LTE, 5G):** provided by the mobile operator over km,
    10s of Mbps and more.

## Hosts send packets: the transmission delay formula

- The host takes the application message, breaks it into smaller chunks called
  **packets** of length **L bits**, and transmits each packet into the access network
  at transmission rate **R** (the link's capacity, bandwidth).
- **Packet transmission delay** = time to push L bits onto a link of rate R:
  **d_trans = L / R** (seconds).
- Example: L = 1,000 bytes = 8,000 bits on a 2 Mbps link: d_trans = 8,000 / 2,000,000
  = 4 ms.

## Physical media

- **Bit:** propagates between transmitter/receiver pairs. **Physical link:** what lies
  between them. **Guided media:** signals propagate in a solid medium (copper, fiber,
  coax). **Unguided media:** signals propagate freely (radio).
- **Twisted pair (TP):** two insulated copper wires twisted together. Category 5:
  100 Mbps, 1 Gbps Ethernet; Category 6: 10 Gbps Ethernet.
- **Coaxial cable:** two concentric copper conductors, bidirectional, broadband
  (multiple frequency channels on one cable, hundreds of Mbps per channel).
- **Fiber optic cable:** glass fiber carrying light pulses, each pulse a bit. High
  speed (10s-100s Gbps), low error rate, repeaters far apart, immune to
  electromagnetic noise.
- **Wireless radio:** no physical "wire", broadcast, half-duplex (sender to
  receiver), affected by reflection, obstruction by objects, interference and noise.
  Types: Wi-Fi, wide-area cellular, Bluetooth (short distances, limited rates),
  terrestrial microwave (point to point, 45 Mbps channels), satellite (up to
  45 Mbps per channel; 270 ms end-to-end delay for geostationary orbit).

## The network core: packet switching

- The core is a **mesh of interconnected routers**.
- **Packet switching:** hosts break application-layer messages into packets; the
  network forwards packets from one router to the next, across links on a path from
  source to destination. Each packet is transmitted at the full link capacity.
- **Store-and-forward:** the entire packet must arrive at a router before it can be
  transmitted on the next link.
- **End-to-end delay with store-and-forward:** sending one packet of L bits over N
  links of rate R each (zero propagation delay, no queueing) takes **N · L/R**.
  Sending P packets back to back takes **(N + P − 1) · L/R**.
- Example (from the slides' style): L = 10 kbits, R = 100 Mbps: one-hop transmission
  delay = 10,000 / 100,000,000 = 0.1 ms. With L = 5,000 bits and R = 5 Mbps, each
  packet takes 1 ms per link.

## Queueing and loss

- If the arrival rate to a link (bps) exceeds the link's transmission rate for some
  time, packets **queue** in the router's buffer, waiting to be transmitted.
- Packets can be **dropped (lost)** if the memory (buffer) fills up.

## Two key network-core functions: forwarding and routing

- **Forwarding (switching):** a *local* action. Move arriving packets from a router's
  input link to the appropriate output link, using the **local forwarding table**
  (the header's destination address is looked up in it).
- **Routing:** a *global* action. Determine the source-destination paths taken by
  packets, using **routing algorithms** that fill in the forwarding tables.

## Alternative core: circuit switching

- End-to-end resources are allocated to, and **reserved** for, a "call" between
  source and destination (traditional telephone networks).
- Dedicated resources: no sharing, circuit-like (guaranteed) performance.
- A circuit segment sits **idle** if not used by its call (no sharing).
- **FDM (frequency division multiplexing):** optical or electromagnetic frequencies
  divided into narrow frequency bands; each call gets its own band and can use the
  band's maximum rate.
- **TDM (time division multiplexing):** time divided into slots; each call gets
  periodic slot(s) and can transmit at the maximum rate of the (wider) band, but only
  during its slots.
- Example: how long to send a 640,000-bit file from A to B over a circuit-switched
  network where all links are 1.536 Mbps, each link uses TDM with 24 slots/sec, and
  500 ms are needed to set up the circuit? Each circuit has 1.536 Mbps / 24 = 64 kbps,
  so transmission takes 640,000 / 64,000 = 10 s, plus 0.5 s setup = **10.5 s**.

## Packet switching versus circuit switching

- Example: a 1 Mbps link; each user needs 100 kbps when "active", and is active 10%
  of the time.
  - **Circuit switching:** at most 1 Mbps / 100 kbps = **10 users**.
  - **Packet switching:** with 35 users, the probability that more than 10 are active
    at the same time is about **0.0004** (binomial distribution). So packet switching
    supports more users with almost the same performance.
- How the probability is computed: P(more than 10 active) = 1 − Σ (k = 0..10)
  C(35, k) · 0.1^k · 0.9^(35−k) ≈ 0.0004.
- **Packet switching is great for bursty data:** resource sharing, simpler, no call
  setup. But **excessive congestion is possible:** packet delay and loss due to buffer
  overflow; protocols are needed for reliable data transfer and congestion control.
- Getting circuit-like behaviour with packet switching (bandwidth guarantees for
  audio/video) is still a complex problem.

## Internet structure: a network of networks

- Hosts connect to the Internet via **access ISPs** (residential, enterprise,
  university). Access ISPs must in turn be interconnected so that any two hosts can
  send packets to each other.
- Connecting every access ISP to every other one directly does not scale (O(N²)
  connections). Instead:
  - Access ISPs connect to a **global transit ISP**; customer and provider ISPs have
    an economic agreement.
  - There are several competing global ISPs, interconnected by **peering links** and
    at **IXPs (Internet Exchange Points)**.
  - **Regional networks** connect access nets to ISPs.
  - **Content provider networks** (Google, Microsoft, Akamai) run their own networks
    to bring services and content close to end users.
- At the center: a small number of well-connected large networks:
  - **"Tier-1" commercial ISPs** (for example Level 3, Sprint, AT&T, NTT): national
    and international coverage.
  - **Content provider networks:** private networks that connect their data centers to
    the Internet, often bypassing tier-1 and regional ISPs.

## How do loss and delay occur

- Packets queue in router buffers, waiting their turn for transmission. Queue length
  grows when the arrival rate to the link (temporarily) exceeds the output link
  capacity.
- **Packet loss** occurs when the memory to hold queued packets fills up.

## The four sources of packet delay

**d_nodal = d_proc + d_queue + d_trans + d_prop**

- **d_proc, nodal processing:** check bit errors, determine the output link; typically
  under a microsecond.
- **d_queue, queueing delay:** time waiting at the output link for transmission;
  depends on the congestion level of the router.
- **d_trans, transmission delay:** L / R, with L the packet length (bits) and R the link
  transmission rate (bps).
- **d_prop, propagation delay:** d / s, with d the length of the physical link and s
  the propagation speed (about 2 × 10^8 m/s in copper and fiber).
- **d_trans and d_prop are very different:** d_trans depends on the packet length and
  the link rate, not on distance; d_prop depends on distance, not on the packet or rate.

## The caravan analogy

- Cars "propagate" at 100 km/h; a toll booth takes 12 s to service a car (the
  "transmission" time); a caravan of 10 cars (the packet) drives 100 km between booths.
- Time to "push" the whole caravan through a toll booth onto the highway = 12 × 10 =
  120 s. Time for the last car to propagate from the first to the second booth:
  100 km / (100 km/h) = 1 h. So the caravan lines up at the second booth after
  62 minutes.
- If cars propagated at 1000 km/h and the booth took one minute per car, some cars
  would arrive at the second booth before all cars were serviced at the first one:
  the first bit of a packet can arrive at the next router before the last bit has
  left the first.

## Queueing delay and traffic intensity

- a = average packet arrival rate (packets/s), L = packet length (bits), R = link
  bandwidth (bps). **Traffic intensity = L·a / R** (arrival rate of bits ÷ service rate
  of bits).
  - La/R ≈ 0: the average queueing delay is small.
  - La/R → 1: the average queueing delay becomes large (grows sharply).
  - La/R > 1: more "work" arrives than can be serviced: the average delay is infinite
    (in theory); in practice the buffer fills and packets are lost.
- Design rule: never design a system with traffic intensity greater than 1.

## "Real" Internet delays and routes: traceroute

- **traceroute** gives delay measurements from the source to each router along the
  end-to-end path to a destination. For each router i: it sends three packets that
  will reach router i on the path; router i returns packets to the sender; the
  sender measures the time between transmission and reply.
- It works by setting the IP **TTL** field to 1, 2, 3...: the router where TTL reaches
  zero discards the packet and sends back an ICMP "TTL exceeded" message with its name
  and address.
- A large jump in delay often shows a long (for example transoceanic) link; "* * *"
  means no response (probe lost, or the router does not reply).

## Packet loss

- A queue (buffer) in front of a link has finite capacity. A packet arriving to a full
  queue is dropped (lost). A lost packet may be retransmitted by the previous node, by
  the source end system, or not at all.

## Throughput

- **Throughput:** the rate (bits/time unit) at which bits are transferred from sender
  to receiver. **Instantaneous:** the rate at a given point in time. **Average:** the
  rate over a longer period.
- With a server link of rate Rs and a client link of rate Rc in series, the end-to-end
  throughput is **min(Rs, Rc)**. The link that limits end-to-end throughput is the
  **bottleneck link**.
- Example: Rs = 2 Mbps, Rc = 1 Mbps: throughput 1 Mbps; a 32-million-bit file takes
  32 s.
- Internet scenario: with 10 connections sharing a backbone link of rate R fairly,
  per-connection end-to-end throughput = **min(Rc, Rs, R/10)**. In practice Rc or Rs is
  often the bottleneck.

## Protocol layers and the Internet protocol stack

- Networks are complex: many "pieces" (hosts, routers, links of various media,
  applications, protocols, hardware, software). **Layering** organizes them: each
  layer implements a service via its own internal actions, relying on services
  provided by the layer below.
- Why layering: explicit structure allows identifying and relating the pieces of a
  complex system (a reference model); **modularization** eases maintenance and
  updates (changing a layer's implementation is transparent to the rest of the system).
  Possible drawback: layering can duplicate functionality or need information from
  another layer.
- **The Internet protocol stack (5 layers):**
  1. **Application:** supports network applications: HTTP, SMTP, DNS, IMAP.
  2. **Transport:** process-to-process data transfer: TCP, UDP.
  3. **Network:** routing of datagrams from source to destination: IP, routing protocols.
  4. **Link:** data transfer between neighbouring network elements: Ethernet, 802.11
     (Wi-Fi), PPP.
  5. **Physical:** bits "on the wire".
- **The ISO/OSI reference model** has 7 layers: it adds **presentation** (lets
  applications interpret the meaning of data: encryption, compression,
  machine-specific conventions) and **session** (synchronization, checkpointing,
  recovery of data exchange). The Internet stack lacks these; if needed, they must be
  implemented in the application.

## Encapsulation

- Each layer takes the data from the layer above and adds its own header:
  - application **message** M
  - transport **segment** = Ht + M
  - network **datagram** = Hn + Ht + M
  - link-layer **frame** = Hl + Hn + Ht + M
- Switches (link layer) process up to layer 2; routers process up to layer 3; end hosts
  implement all five layers.

## Network security (overview)

- The Internet was not originally designed with (much) security in mind: the original
  vision was "a group of mutually trusting users attached to a transparent network".
- **Malware** can get into a host via a **virus** (self-replicating infection by
  receiving or executing an object, for example an email attachment) or a **worm**
  (self-replicating infection by passively receiving an object that executes itself).
  **Spyware** records keystrokes and web sites visited. An infected host can be
  enrolled in a **botnet**, used for spam or distributed denial-of-service attacks.
- **Denial of Service (DoS):** attackers make resources (server, bandwidth) unavailable
  to legitimate traffic by overwhelming them with bogus traffic. Steps: select a
  target, break into hosts around the network (botnet), send packets to the target
  from the compromised hosts.
- **Packet "sniffing":** a broadcast medium (shared Ethernet, wireless) lets a
  promiscuous network interface read all packets passing by, including passwords.
  Wireshark is a (free) packet sniffer.
- **IP spoofing:** injection of packets with a false source address.
- Lines of defence: **authentication** (proving you are who you say you are; cellular
  networks use the SIM card), **confidentiality** (encryption), **integrity checks**
  (digital signatures prevent and detect tampering), **access restrictions**
  (password-protected VPNs), **firewalls** (specialized middleboxes that filter
  traffic, for example to detect and react to DoS attacks).

## Short history of computer networking

- **1961-1972, early packet switching:** Kleinrock (queueing theory shows the
  effectiveness of packet switching, 1961); Baran (packet switching in military nets,
  1964); ARPAnet conceived (1967); first ARPAnet node operational (1969); public
  demo (1972), NCP (Network Control Protocol, first host-host protocol), first email
  program (1972); ARPAnet has 15 nodes.
- **1972-1980, internetworking and proprietary nets:** ALOHAnet satellite network in
  Hawaii (1970); Cerf and Kahn's architecture for interconnecting networks (1974);
  Ethernet (Metcalfe, 1976); late 70s: proprietary architectures (DECnet, SNA, XNA),
  ATM precursors. Cerf and Kahn's principles: minimalism and autonomy (no internal
  changes needed to interconnect networks), best-effort service model, stateless
  routing, decentralized control. These define today's Internet architecture.
- **1980-1990, new protocols, a proliferation of networks:** TCP/IP deployed (1983);
  SMTP email (1982); DNS for name-to-IP translation (1983); FTP (1985); TCP congestion
  control (1988); national networks (CSnet, BITnet, NSFnet, Minitel); 100,000 hosts
  connected.
- **1990s, commercialization, the Web:** ARPAnet decommissioned (1990); NSFnet
  commercial restrictions lifted (1991, decommissioned 1995); the Web: hypertext,
  HTML, HTTP (Berners-Lee), Mosaic, later Netscape; late 1990s commercialization.
  Late 1990s-2000s: more killer apps (instant messaging, P2P file sharing); network
  security to the forefront; about 50 million hosts, over 100 million users; backbone
  links at Gbps.
- **2005-present:** aggressive deployment of broadband home access (10-100s of Mbps);
  2008 software-defined networking (SDN); increasing ubiquity of high-speed wireless
  access (4G/5G, Wi-Fi); service providers (Google, Facebook, Microsoft) create their
  own networks; enterprises run services in the "cloud" (Amazon Web Services,
  Microsoft Azure); more mobile than fixed devices; billions of devices.

## Key formulas of Chapter 1 (summary)

| Quantity | Formula |
|---|---|
| Transmission delay | d_trans = L / R |
| Propagation delay | d_prop = d / s |
| Nodal delay | d_nodal = d_proc + d_queue + d_trans + d_prop |
| Store-and-forward, 1 packet, N links | N · L / R |
| Store-and-forward, P packets, N links | (N + P − 1) · L / R |
| Traffic intensity | L · a / R |
| End-to-end throughput | min(R1, R2, ..., Rn) |
| Circuit (TDM) rate per call | link rate / number of slots |
| Bandwidth-delay product | R · d_prop (bits "in flight" on the link) |

## Common mistakes in Chapter 1

- Mixing bytes and bits: 1 byte = 8 bits; link rates are in bits per second.
- Using 1 KB = 1024 bytes in delay problems where the textbook uses 1 kbit = 1000 bits:
  in networking, k = 10^3 and M = 10^6 for rates.
- Thinking propagation delay depends on packet size, or transmission delay depends on
  distance.
- Forgetting store-and-forward: each router must receive the whole packet before
  sending it on, so N links means N transmission delays.
