# Computer Networks, chapter 6: Link Layer and LANs

## Link layer services  (link_layer_services, section 6.1)

**1. Link layer terminology** _(course_slide Chapter_6_V7 #5)_  
Bullets: Nodes: hosts and routers · Links: wired, wireless, LANs · Frame encapsulates a datagram

In the link layer, hosts and routers are called nodes, and the communication channels that connect adjacent nodes along a communication path are called links: wired links, wireless links, and LANs. The layer-2 packet is a frame, which encapsulates a datagram. The data-link layer has the responsibility of transferring a datagram from one node to a physically adjacent node over a link.

**2. Different links, different protocols** _(course_slide Chapter_6_V7 #6)_  
Bullets: Ethernet, frame relay, 802.11 · Different services per link

A datagram is transferred by different link protocols over different links: for example Ethernet on the first link, frame relay on intermediate links, and 802.11 on the last link. Each link protocol provides different services; for example, it may or may not provide reliable data transfer over the link.

**3. Link layer services** _(course_slide Chapter_6_V7 #7)_  
Bullets: Framing: header and trailer · MAC addresses, not IP · Reliable delivery on error-prone links

The link layer offers several services. Framing and link access: it encapsulates the datagram into a frame, adding a header and a trailer, and gets channel access if the medium is shared. MAC addresses are used in frame headers to identify the source and destination, and they are different from IP addresses. Reliable delivery between adjacent nodes works as we learned in chapter 3, with protocols like Go-Back-N. It is seldom used on low bit-error links, such as fiber and some twisted pair, but used on wireless links, which have high error rates.

**4. More link layer services** _(course_slide Chapter_6_V7 #8)_  
Bullets: Flow control · Error detection: drop or retransmit · Error correction · Half- and full-duplex

Flow control paces adjacent sending and receiving nodes, using a window size. Error detection finds errors caused by signal attenuation and noise: the receiver detects the presence of errors, then signals the sender for retransmission or drops the frame. Error correction lets the receiver identify and correct bit errors without resorting to retransmission. And with half-duplex, nodes at both ends of a link can transmit, but not at the same time; with full-duplex they can.

**5. Where the link layer lives** _(course_slide Chapter_6_V7 #9)_  
Bullets: In the NIC or a chip · Link + physical layer · Hardware, software, firmware

The link layer is implemented in each and every host, in an adaptor, a network interface card, NIC, or on a chip, such as an Ethernet card, an 802.11 card or an Ethernet chipset. The adaptor implements the link layer and the physical layer, and it attaches into the host's system buses. It is a combination of hardware, software and firmware.

**6. Adaptors communicating** _(course_slide Chapter_6_V7 #10)_  
Bullets: Send: encapsulate, add error checking · Receive: check errors, extract · Pass up the datagram

Two adaptors do the work at the two ends of a link. On the sending side, the controller encapsulates the datagram in a frame and adds error checking bits, reliable data transfer and flow control, as the link needs. On the receiving side, the controller looks for errors, runs reliable data transfer and flow control, then extracts the datagram and passes it to the upper layer.

**7. Summary: link layer services** _(none)_  
Bullets: 

The link layer moves a datagram one hop, inside a frame, between adjacent nodes. Depending on the link, it offers framing, channel access with MAC addresses, reliable delivery, flow control, error detection and correction. It lives in each node's network interface card.

_Predict (before scene 3):_ Is link-layer reliable delivery worth using on a fiber link with very few bit errors? → Seldom: it is used mostly on error-prone wireless links.  
_Pause and think:_ Where is the link layer implemented in a host? → In the adaptor, the network interface card (NIC), or on a chip.

## Error detection: parity, checksums and CRC  (error_detection, section 6.2)

**1. Error detection** _(none)_  
Bullets: Data D plus EDC bits · Not 100% reliable · Parity, checksum, CRC

Error detection protects the data D with extra error detection and correction bits, EDC. The receiver gets D prime and EDC prime, which may differ from what was sent, and checks whether they still agree. Error detection is not 100 percent reliable: the protocol may miss some errors, but rarely, and larger EDC fields catch more of them. The textbook shows three techniques: parity checks, checksums and cyclic redundancy checks.

**2. Parity checks** _(none)_  
Bullets: Single bit: odd count = error · Two errors missed · 2D parity: find and correct one bit

With a single parity bit, the sender adds one bit so that the total number of 1s is even, for even parity. The receiver counts the 1s: an odd number means an error. But two flipped bits go unnoticed. Two-dimensional parity arranges the bits in rows and columns, with a parity bit for every row and every column. A single flipped bit then shows up in one row and one column, so the receiver can find it and correct it. This is forward error correction.

**3. CRC: cyclic redundancy check** _(none)_  
Bullets: Generator G: r + 1 bits · D followed by R divisible by G · Modulo 2: XOR, no carries

CRCs are the most powerful of the three. The sender and receiver agree on a generator G of r plus 1 bits. The sender picks r CRC bits, R, so that the data D followed by R is exactly divisible by G, in modulo-2 arithmetic, where addition and subtraction are both XOR, with no carries. The receiver divides what it receives by G: a non-zero remainder means an error. To find R, the sender divides D followed by r zeros by G, and R is the remainder. CRCs detect all burst errors of fewer than r plus 1 bits.

**4. Worked example: D = 101110, G = 1001** _(anim_explainer:crc ['101110', '1001'])_  
Bullets: Append 3 zeros: 101110000 · R = 011 · Send 101110011

With D = 101110 and G = 1001, r is 3, so the sender appends 3 zeros: 101110000. Then it divides with XOR. Wherever the leftmost remaining bit is 1, it writes G under it and XORs, and it moves on. The remainder after the last step is R = 011. The sender transmits D followed by R: 101110011. The receiver divides 101110011 by 1001 and gets a remainder of 0, so it finds no error.

**5. Summary: error detection** _(none)_  
Bullets: 

Error detection adds redundant bits to each frame. A parity bit catches an odd number of flipped bits, two-dimensional parity also corrects a single one, and a CRC, the remainder of an XOR division by the generator, catches burst errors and is used in Ethernet and WiFi.

_Predict (before scene 4):_ With CRC data D = 101110 and generator G = 1001, how many zeros does the sender append before dividing? → 3: one less than the length of G.  
_Pause and think:_ What does the CRC receiver do with the frame it receives? → It divides it by G; a non-zero remainder means an error.

## Multiple access: channel partitioning  (channel_partitioning, section 6.3)

**1. Two types of links** _(course_slide Chapter_6_V7 #12)_  
Bullets: Point-to-point: PPP, switch to host · Broadcast: shared medium · A cocktail party

There are two types of links. A point-to-point link joins two nodes, such as PPP for dial-up access, or the link between an Ethernet switch and a host. A broadcast link is a shared wire or medium: old-fashioned Ethernet, upstream HFC, 802.11 wireless LANs, and satellite. The slide's human analogy is a cocktail party: shared air, acoustical.

**2. Multiple access protocols** _(course_slide Chapter_6_V7 #14)_  
Bullets: Collision: two signals at once · Distributed algorithm · No out-of-band channel

On a single shared broadcast channel, two or more simultaneous transmissions by nodes interfere: a collision happens if a node receives two or more signals at the same time. A multiple access protocol is a distributed algorithm that determines how nodes share the channel, which means when each node can transmit. Communication about channel sharing must use the channel itself: there is no out-of-band channel for coordination.

**3. The ideal multiple access protocol** _(course_slide Chapter_6_V7 #15)_  
Bullets: One node: rate R · M nodes: R/M each · Decentralized · Simple

Given a broadcast channel of rate R bits per second, an ideal protocol would meet four specifications. When one node wants to transmit, it can send at rate R. When M nodes want to transmit, each can send at an average rate of R over M. It is fully decentralized: no special node coordinates transmissions, and there is no synchronization of clocks or slots. And it is simple.

**4. MAC protocols: taxonomy** _(course_slide Chapter_6_V7 #16)_  
Bullets: Channel partitioning · Random access · Taking turns

There are three broad classes of MAC protocols. Channel partitioning divides the channel into smaller pieces, time slots, frequency or code, and allocates a piece to a node for exclusive use. Random access does not divide the channel: it allows collisions and recovers from them. And in taking turns protocols, nodes take turns, but nodes with more to send can take longer turns.

**5. TDMA** _(course_slide Chapter_6_V7 #17)_  
Bullets: Rounds of fixed slots · Slot = one packet time · Unused slots idle

TDMA, time division multiple access, gives access to the channel in rounds: each station gets a fixed length slot, as long as a packet transmission time, in each round, and unused slots go idle. In the example, a 6-station LAN where stations 1, 3 and 4 have packets to send, slots 2, 5 and 6 are idle in every 6-slot frame.

**6. FDMA** _(course_slide Chapter_6_V7 #18)_  
Bullets: Fixed frequency bands · One band per station · Unused bands idle

FDMA, frequency division multiple access, divides the channel spectrum into frequency bands, and each station is assigned a fixed band; the unused transmission time in frequency bands 2, 5 and 6 goes idle.

**7. Summary: channel partitioning** _(none)_  
Bullets: 

On a shared broadcast channel, a multiple access protocol decides who transmits, using the channel itself. Channel partitioning gives each node a fixed piece: a TDMA time slot or an FDMA frequency band. That is fair and collision-free, but pieces sit idle when their owners have nothing to send.

_Predict (before scene 5):_ With TDMA channel partitioning on a 6-station LAN, only stations 1, 3 and 4 have packets. What happens to slots 2, 5 and 6? → They go idle.  
_Pause and think:_ What are the three broad classes of MAC protocols? → Channel partitioning, random access, and taking turns.

## Random access: slotted and pure ALOHA  (aloha, section 6.3)

**1. Random access protocols** _(course_slide Chapter_6_V7 #19)_  
Bullets: Full rate R, no coordination · Detect and recover from collisions · ALOHA, CSMA

In a random access protocol, when a node has a packet to send, it transmits at the full channel data rate R, with no a priori coordination among nodes. Two or more transmitting nodes cause a collision. So a random access MAC protocol specifies how to detect collisions, and how to recover from them, for example with delayed retransmissions. Examples are slotted ALOHA, ALOHA, CSMA, CSMA/CD and CSMA/CA.

**2. Slotted ALOHA** _(course_slide Chapter_6_V7 #20)_  
Bullets: Equal slots, synchronized nodes · Fresh frame: next slot · Collision: retry with probability p

Slotted ALOHA assumes that all frames are the same size, that time is divided into equal size slots, each the time to transmit one frame, that nodes start to transmit only at a slot beginning, and that nodes are synchronized. If 2 or more nodes transmit in a slot, all nodes detect the collision. Operation: when a node obtains a fresh frame, it transmits in the next slot. If there is no collision, it can send a new frame in the next slot. If there is a collision, the node retransmits the frame in each later slot with probability p, until it succeeds.

**3. Pros and cons** _(course_slide Chapter_6_V7 #21)_  
Bullets: Pro: full rate for one node · Pro: decentralized, simple · Con: collisions, idle slots, sync

Slotted ALOHA's pros: a single active node can continuously transmit at the full rate of the channel; it is highly decentralized, since only the slots in the nodes need to be in sync; and it is simple. Its cons: collisions, wasting slots; idle slots; nodes may be able to detect a collision in less than the time to transmit a packet; and clock synchronization.

**4. Slotted ALOHA efficiency** _(course_slide Chapter_6_V7 #22)_  
Bullets: Slotted: Np(1-p)^(N-1) · Best: 1/e = 0.37

Efficiency is the long-run fraction of successful slots, when there are many nodes, all with many frames to send. With N nodes that each transmit in a slot with probability p, the probability that a given node succeeds is p times 1 minus p to the N minus 1, so some node succeeds with probability N p, 1 minus p to the N minus 1. Finding the p that maximizes it, and letting N go to infinity, gives a maximum efficiency of 1 over e, which is 0.37.

**5. Problem 8: deriving 1/e** _(course_slide Chapter_6_V7 #23)_  
Bullets: E(p) = Np(1 - p)^(N-1) · E'(p) = 0: p* = 1/N · lim (1 - 1/N)^N = 1/e · lim E(p*) = 1/e

Problem 8 derives that number. Part a: E of p is N p, times 1 minus p to the N minus 1. Its derivative is N times 1 minus p to the N minus 2, times 1 minus p minus p times N minus 1. Setting it to 0 gives p star = 1 over N. Part b: put p star back in, and E of p star is 1 minus 1 over N to the N, divided by 1 minus 1 over N. As N grows, 1 minus 1 over N goes to 1, and 1 minus 1 over N to the N goes to 1 over e. So the limit of E of p star is 1 over e.

**6. The two curves** _(course_slide Chapter_6_V7 #24)_  
Bullets: G = offered load = Np · Slotted: 37% · Pure: 18%

The graph plots efficiency against G, the offered load, which is N times p. Slotted ALOHA peaks at 37 percent, 0.37, and pure ALOHA peaks at only 18 percent, 0.18, at half the load. Past its peak, each curve falls, because more load means more collisions.

**7. Throughput against offered load** _(course_slide Chapter_6_V7 #25)_  
Bullets: Throughput s vs load G · Slotted above unslotted · Unslotted tops out at 0.5

The second graph shows the same comparison as throughput, s, against the offered load, G. The slotted curve stays above the unslotted one everywhere, and the unslotted curve reaches its top much earlier, at a load of 0.5.

**8. Pure ALOHA** _(course_slide Chapter_6_V7 #26)_  
Bullets: Transmit at once, no slots · Vulnerable from t0 - 1 to t0 + 1 · Overlap at the start or the end

Pure, unslotted ALOHA is simpler, with no synchronization: when a frame first arrives, the node transmits it immediately. But the collision probability increases: a frame sent at t0 collides with other frames sent in t0 minus 1 to t0 plus 1. A frame that started just before will overlap with the start of node i's frame, and one that starts just after will overlap with its end.

**9. Pure ALOHA efficiency** _(course_slide Chapter_6_V7 #27)_  
Bullets: Window twice as long · Best: 1/(2e) = 0.18

Choosing the optimum p and letting N go to infinity gives 1 over 2e, which is 0.18: even worse than slotted ALOHA.

**10. Efficiency with 10 nodes** _(explainer:aloha ['10'])_  
Bullets: Slotted best: 0.387 · Pure best: 0.199

The figure draws both efficiencies against p for 10 nodes. Slotted ALOHA's curve, N p times 1 minus p to the N minus 1, is highest at p = 1 over N, 0.1, where it reaches 0.387; as N grows it tends to 1 over e, 0.37. Pure ALOHA's curve is lower, because a frame can collide with frames that start in a window twice as long; its best is 0.199, tending to 0.18.

**11. Summary: ALOHA** _(none)_  
Bullets: 

In ALOHA, nodes send at the full rate and retry after collisions with probability p. Slotted ALOHA's efficiency peaks at 1 over e, 0.37, and pure ALOHA's at 1 over 2e, 0.18, because unslotted frames are exposed to collisions for twice as long.

_Predict (before scene 4):_ Which do you expect to be more efficient, slotted or pure ALOHA, and by how much? → Slotted: 0.37 against 0.18, about twice as efficient.  
_Pause and think:_ What is the maximum efficiency of slotted ALOHA as the number of nodes grows? → 1/e, about 0.37.

## CSMA and CSMA/CD  (csma_cd, section 6.3)

**1. CSMA: listen before transmit** _(course_slide Chapter_6_V7 #28)_  
Bullets: Sense idle: transmit · Sense busy: defer

CSMA, carrier sense multiple access, listens before transmitting. If the channel is sensed idle, the node transmits the entire frame. If the channel is sensed busy, it defers, which means it delays its transmission. The slide's human analogy: don't interrupt others!

**2. CSMA collisions** _(course_slide Chapter_6_V7 #29)_  
Bullets: Propagation delay: not heard yet · Whole frame time wasted

Collisions can still occur. Because of the propagation delay, two nodes may not hear each other's transmission: each senses the channel idle and starts. When they collide, the entire packet transmission time is wasted. The distance and the propagation delay play a role in determining the collision probability.

**3. CSMA/CD: collision detection** _(course_slide Chapter_6_V7 #30)_  
Bullets: Detect collisions quickly · Abort: less waste · Easy wired, hard wireless

CSMA/CD adds collision detection: carrier sensing and deferral work as in CSMA, but collisions are detected within a short time, and the colliding transmissions are aborted, reducing channel wastage. Collision detection is easy in wired LANs: measure the signal strengths, and compare the transmitted and received signals. It is difficult in wireless LANs, because the received signal strength is overwhelmed by the local transmission strength.

**4. A collision, detected** _(course_slide Chapter_6_V7 #31)_  
Bullets: Start at t0 and t1 · Signals meet: collision · Detect and abort: little waste

The space-time drawing shows it. One node starts at t0, and another, which has not heard it yet, starts at t1. Their signals spread along the cable and meet: a collision. With CSMA/CD, each node notices the collision as soon as the other signal reaches it and aborts, so only the short collision detect and abort time is wasted, not the whole frames.

**5. The Ethernet CSMA/CD algorithm** _(course_slide Chapter_6_V7 #32)_  
Bullets: Sense, transmit · Collision: abort, jam · Binary exponential backoff: K x 512 bit times

Ethernet's algorithm has five steps. One: the NIC receives a datagram from the network layer and creates a frame. Two: if the NIC senses the channel idle, it starts the frame transmission; if busy, it waits until the channel is idle, then transmits. Three: if it transmits the entire frame without detecting another transmission, it is done with the frame. Four: if it detects another transmission while transmitting, it aborts and sends a jam signal. Five: after aborting, the NIC enters binary exponential backoff: after the m-th collision, it chooses K at random from 0 to 2 to the m minus 1, waits K times 512 bit times, and returns to step 2. More collisions mean a longer backoff interval.

**6. CSMA/CD efficiency** _(course_slide Chapter_6_V7 #33)_  
Bullets: 1 / (1 + 5 tprop/ttrans) · To 1 as tprop -> 0 · Better than ALOHA

Let t prop be the maximum propagation delay between 2 nodes in the LAN, and t trans the time to transmit a maximum-size frame. The efficiency of CSMA/CD is 1 divided by 1 plus 5 times t prop over t trans. It goes to 1 as t prop goes to 0, and as t trans goes to infinity. So it performs better than ALOHA, and it is simple, cheap and decentralized!

**7. Summary: CSMA/CD** _(none)_  
Bullets: 

CSMA listens before it talks, but propagation delay still allows collisions. CSMA/CD detects them, aborts, sends a jam signal and backs off for a random number of 512 bit times, doubling the range after each collision. Its efficiency approaches 1 when the propagation delay is small.

_Predict (before scene 5):_ After the second collision, from which range does an Ethernet NIC using CSMA/CD choose K? → From 0 to 3: 0 to 2^2 - 1.  
_Pause and think:_ Why can CSMA nodes still collide even though they listen before transmitting? → Propagation delay: a node may not hear another's transmission yet.

## Taking-turns protocols and DOCSIS  (taking_turns, section 6.3)

**1. A shared cable network** _(course_slide Chapter_6_V7 #13)_  
Bullets: Headend, fiber backbone, coax · Amplifiers to the customers · Shared upstream channel

The cable network is a real shared channel. In hybrid fiber-coaxial, HFC, the headend sends TV and data down a fiber optic backbone to hubs, and from there over coaxial cable, through trunk, bridger and line extender amplifiers, to the customers. Upstream, many homes share the same coax back to the headend, so their transmissions must be coordinated, and the noise they all funnel upward adds up; the product on the slide blocks that ingress noise.

**2. Why taking turns** _(course_slide Chapter_6_V7 #34)_  
Bullets: Partitioning: bad at low load · Random access: bad at high load · Taking turns: best of both

Channel partitioning MAC protocols share the channel efficiently and fairly at high load, but they are inefficient at low load: there is delay in channel access, and 1 over N of the bandwidth is allocated even if only 1 node is active. Random access MAC protocols are efficient at low load, since a single node can fully use the channel, but at high load they suffer collision overhead. Taking turns protocols look for the best of both worlds.

**3. Polling** _(course_slide Chapter_6_V7 #35)_  
Bullets: Master invites slaves · Overhead, latency · Master: single point of failure

In polling, a master node invites the slave nodes to transmit in turn. It is typically used with dumb slave devices. Its concerns are the polling overhead, latency, and a single point of failure: the master.

**4. Token passing** _(course_slide Chapter_6_V7 #36)_  
Bullets: Token passed in order · Holder sends · Token: single point of failure

In token passing, a control token is passed from one node to the next, sequentially, and only the node holding the token may send data. Passing it around costs time even when nobody has data, and if the token is lost, no node can send.

**5. The token ring frame** _(course_slide Chapter_6_V7 #37)_  
Bullets: Token: SD, AC, ED · Frame: FC, DA, SA, data, FCS, FS · AC: priority, token, monitor, reservation bits

In token ring, the token itself is a tiny frame of three bytes: a starting delimiter, access control, and an ending delimiter, each 1 byte. A data frame adds frame control, the destination and source addresses, the data, a frame check sequence and a frame status. In the access control byte, three priority bits run from 000, lowest, to 111, highest; the token bit is 0 for a token frame and 1 for a nontoken frame; the monitor bit marks an orphaned frame; and three reservation bits reserve a token at a prescribed priority level. A node with nothing to send just passes the token on.

**6. Summary of MAC protocols** _(course_slide Chapter_6_V7 #38)_  
Bullets: Partitioning: TDMA, FDMA · Random: ALOHA, CSMA/CD (Ethernet), CSMA/CA (WiFi) · Turns: polling, token passing

To sum up the MAC protocols: channel partitioning works by time, frequency or code, as in time division and frequency division. Random access is dynamic: ALOHA, S-ALOHA, CSMA and CSMA/CD. Carrier sensing is easy in some technologies, such as wires, and hard in others, such as wireless. CSMA/CD is used in Ethernet, and CSMA/CA in 802.11. Taking turns uses polling from a central site, or token passing, as in Bluetooth, FDDI and token ring.

**7. Summary: taking turns protocols** _(none)_  
Bullets: 

Taking turns protocols aim for efficiency at both low and high load. Polling has a master invite each node, and token passing hands a token around; both add overhead and latency, and both have a single point of failure.

_Predict (before scene 3):_ With taking turns by polling, what happens if the master node fails? → No one can transmit: the master is a single point of failure.  
_Pause and think:_ Which taking turns protocol passes a control token from node to node? → Token passing.

## MAC addresses and ARP  (mac_and_arp, section 6.4)

**1. MAC addresses** _(course_slide Chapter_6_V7 #41)_  
Bullets: IP: 32 bits, layer 3 · MAC: 48 bits, local · e.g. 1A-2F-BB-76-09-AD

A 32-bit IP address is a network-layer address for an interface, used for layer 3 forwarding. A MAC address, also called a LAN, physical or Ethernet address, is used locally to get a frame from one interface to another physically-connected interface, in the same network in the IP addressing sense. For most LANs it is 48 bits long, burned in the NIC's ROM, and sometimes also software settable. For example, 1A-2F-BB-76-09-AD, written in hexadecimal, where each numeral is 4 bits.

**2. Finding your own MAC address** _(course_slide Chapter_6_V7 #42)_  
Bullets: Physical address 24-BE-05-08-32-0F · IPv4 10.242.231.131 · Gateway, DHCP and DNS servers

On Windows, ipconfig /all shows both addresses of an adapter. On the slide, the Intel 82579LM Gigabit network connection has the physical address, its MAC address, 24-BE-05-08-32-0F, and the IPv4 address 10.242.231.131 with subnet mask 255.255.255.224. DHCP is enabled: the lease came from the DHCP server 10.243.232.6, with default gateway 10.242.231.129 and DNS servers 10.242.18.12 and 10.242.18.11.

**3. Every adapter has its own** _(course_slide Chapter_6_V7 #43)_  
Bullets: One address per adapter · Wired or wireless · No two the same

On a LAN, wired or wireless, each adapter has its own LAN address. The slide's four adapters are 1A-2F-BB-76-09-AD, 71-65-F7-2B-08-53, 58-23-D7-FA-20-B0 and 0C-C4-11-6F-E3-98, and no two adapters anywhere share one.

**4. Unique, flat and portable** _(course_slide Chapter_6_V7 #44)_  
Bullets: IEEE allocates · MAC: like a national ID · IP: like a postal address

Each adapter on a LAN has a unique LAN address. MAC address allocation is administered by IEEE: a manufacturer buys a portion of the MAC address space, to assure uniqueness. The slide compares a MAC address to a national ID number, and an IP address to a postal address. The MAC address is flat, so it is portable: you can move a LAN card from one LAN to another. The IP address is hierarchical, so it is not portable: it depends on the IP subnet to which the node is attached.

**5. From IP address to MAC address** _(course_slide Chapter_6_V7 #45)_  
Bullets: IP address to MAC address · ARP table in each node · TTL: typically 20 min

How does a node determine an interface's MAC address, knowing its IP address? With ARP, the address resolution protocol. Each IP node, host or router, on a LAN has an ARP table: IP to MAC address mappings for some LAN nodes, each with a TTL, the time to live after which the mapping will be forgotten, typically 20 minutes.

**6. A real IP-to-MAC table** _(course_slide Chapter_6_V7 #46)_  
Bullets: Dynamic: 192.168.1.1, 192.168.1.33 · Static: broadcast, multicast · arp -d needs elevation

arp -a prints the table. On the instructor's PC, on interface 192.168.1.27, the router 192.168.1.1 maps to 2c-79-d7-ba-7c-a0 and another host, 192.168.1.33, to ac-81-12-26-5f-17; both are dynamic, learned by ARP, and expire after about 20 minutes. The broadcast addresses 192.168.1.255 and 255.255.255.255 map to ff-ff-ff-ff-ff-ff, and multicast groups such as 224.0.0.22 map to 01-00-5e addresses; those entries are static. Deleting entries with arp -d needs administrator rights.

**7. ARP on the same LAN** _(anim_message_exchange:arp)_  
Bullets: Query: broadcast · Reply: unicast

The animation shows the two messages of ARP: a query that everyone on the LAN hears, and a reply that goes back to one host.

**8. The steps, numbered** _(course_slide Chapter_6_V7 #47)_  
Bullets: 1-2: broadcast query to FF-FF-FF-FF-FF-FF · 3: unicast reply · 4: cache; soft state · 5: plug-and-play

The slide numbers the steps. One: A wants to send a datagram to B, 137.196.7.14, but B's MAC address is not in A's ARP table. Two: A broadcasts an ARP query packet containing B's IP address, with destination MAC address FF-FF-FF-FF-FF-FF, and all nodes on the LAN receive it. Three: B receives the ARP packet and replies to A with its MAC address, 58-23-D7-FA-20-B0, in a frame sent to A's MAC address, unicast. Four: A caches the IP to MAC address pair in its ARP table until the information becomes old and times out. This is soft state: information that times out unless it is refreshed. ARP is plug-and-play: nodes create their ARP tables without intervention from a network administrator.

**9. Summary: MAC addresses and address translation** _(none)_  
Bullets: 

IP addresses are hierarchical, 32-bit network-layer addresses; MAC addresses are flat, 48-bit link-layer addresses burned into each adapter. ARP translates one into the other on a LAN: a broadcast query, a unicast reply, and a cached entry that times out.

_Predict (before scene 6):_ Which destination MAC address does an ARP query use? → The broadcast address FF-FF-FF-FF-FF-FF.  
_Pause and think:_ Is a MAC address flat or hierarchical, and is it portable? → Flat, so it is portable from one LAN to another.

## Sending a datagram to another subnet  (routing_to_another_subnet, section 6.4)

**1. The walkthrough** _(course_slide Chapter_6_V7 #48)_  
Bullets: A to B through R · IP level and MAC level · A knows R's MAC address

The walkthrough sends a datagram from A to B via the router R, focusing on addressing, at the IP level for the datagram and the MAC level for the frame. Assume that A knows B's IP address, that A knows the IP address of its first hop router, R, and that A knows R's MAC address. A is 111.111.111.111 with MAC 74-29-9C-E8-FF-55, and B is 222.222.222.222 with MAC 49-BD-D2-C7-56-2A.

**2. A sends to R** _(course_slide Chapter_6_V7 #49)_  
Bullets: IP: A to B · MAC: A to R · MAC dest E6-E9-00-17-BB-4B

A creates an IP datagram with IP source A and destination B. Then A creates a link-layer frame with R's MAC address as the destination address, and the frame contains the A to B IP datagram. So the frame has MAC source 74-29-9C-E8-FF-55, A's, and MAC destination E6-E9-00-17-BB-4B, R's interface; the datagram inside has IP source 111.111.111.111 and IP destination 222.222.222.222.

**3. R receives the frame** _(course_slide Chapter_6_V7 #50)_  
Bullets: Frame received at R · R extracts the datagram · Forward toward B

The frame is sent from A to R. At R, the frame is received, the datagram is removed from the frame, and it is passed up to IP. R looks up the destination, 222.222.222.222, in its forwarding table, and finds the interface on B's subnet.

**4. R sends to B** _(course_slide Chapter_6_V7 #51)_  
Bullets: IP unchanged: A to B · New frame: R to B · MAC dest 49-BD-D2-C7-56-2A

R forwards the datagram, still with IP source A and destination B. R creates a new link-layer frame with B's MAC address as the destination address. The frame has MAC source 1A-23-F9-CD-06-9B, R's interface on B's subnet, and MAC destination 49-BD-D2-C7-56-2A, B's; the datagram inside is unchanged.

**5. Summary: routing to another subnet** _(none)_  
Bullets: 

Across the two subnets, the IP datagram keeps the same source A and destination B the whole way. The frames change at every hop: A to R's MAC address on the first link, R to B's MAC address on the second, with R learning the next MAC address from its own ARP table.

_Predict (before scene 2):_ When A sends a datagram to B on another subnet through router R, which destination MAC address does A put in the frame? → R's MAC address, E6-E9-00-17-BB-4B; the IP destination stays B.  
_Pause and think:_ Which addresses change at each hop when routing to another subnet: the IP addresses or the MAC addresses? → The MAC addresses; the IP addresses stay A to B.

## Ethernet  (ethernet, section 6.4)

**1. Ethernet** _(course_slide Chapter_6_V7 #55)_  
Bullets: Dominant wired LAN · Simple, cheap · 10 Mbps to 10 Gbps

Ethernet is the dominant wired LAN technology. It is the first widely used LAN technology, it is simpler and cheaper, and it has kept up with the speed race, from 10 Mbps to 10 Gbps. A single chip, such as the Broadcom BCM5761, supports multiple speeds. The slide shows Metcalfe's original Ethernet sketch.

**2. Physical topology: bus and star** _(course_slide Chapter_6_V7 #56)_  
Bullets: Bus: one collision domain · Star: switch in the center · No collisions

With a bus topology, popular through the mid 90s, all nodes are in the same collision domain, so they can collide with each other; the bus was a coaxial cable. The star topology prevails today: an active switch sits in the center, each spoke runs a separate Ethernet protocol, and the nodes do not collide with each other.

**3. Bus Ethernet: 10Base5 and 10Base2** _(course_slide Chapter_6_V7 #57)_  
Bullets: 10Base5: thick coax, 500 m · Vampire tap, transceiver, AUI · 10Base2: thin coax

The old bus Ethernets used coax. In 10Base5, thick coax of maximum length 500 m ran past the machines; each one clamped on with a vampire tap and a transceiver, and a transceiver cable with an AUI connector went to the PC's NIC card. The name says it all: 10 Mbps, baseband, 500 m. 10Base2 used thinner coax, daisy-chained from machine to machine. A cable end terminated each end of the bus.

**4. Star Ethernet** _(course_slide Chapter_6_V7 #58)_  
Bullets: 10BaseT, 100BaseFX · One cable per host to the switch · 1000 Mb/s, PoE

Today's Ethernet is a star. 10BaseT, 100BaseFX and their successors run a separate cable from each host to a switch, such as the slide's 10-port Gigabit PoE managed switch, whose ports run at 1000 Mb/s and can also power the devices plugged into them.

**5. The Ethernet frame** _(course_slide Chapter_6_V7 #59)_  
Bullets: Preamble, dest, source, type, data, CRC · Preamble: 7 x 10101010 + 10101011 · Synchronizes clocks

The sending adapter encapsulates the IP datagram in an Ethernet frame with the fields preamble, destination address, source address, type, data, the payload, and CRC. The preamble is 7 bytes with the pattern 10101010, followed by one byte with the pattern 10101011, 8 bytes in total. It is used to synchronize the receiver's and sender's clock rates.

**6. Addresses, type and CRC** _(course_slide Chapter_6_V7 #60)_  
Bullets: 6-byte MAC addresses · Match or broadcast: pass up · Type: higher protocol · CRC: drop on error

The addresses are the 6-byte source and destination MAC addresses. If the adapter receives a frame with a matching destination address, or with the broadcast address, as an ARP packet has, it passes the data in the frame to the network layer protocol; otherwise it discards the frame. The type field indicates the higher layer protocol, mostly IP, but others are possible, such as Novell IPX and AppleTalk. The CRC, a cyclic redundancy check at the receiver, detects errors: if one is found, the frame is dropped.

**7. Unreliable and connectionless** _(course_slide Chapter_6_V7 #61)_  
Bullets: No handshaking · No ACKs or NAKs · Unslotted CSMA/CD, binary backoff

Ethernet is connectionless: there is no handshaking between the sending and receiving NICs. It is unreliable: the receiving NIC doesn't send ACKs or NAKs to the sending NIC. Data in dropped frames is recovered only if the initial sender uses a higher layer reliable data transfer, such as TCP; otherwise the dropped data is lost. Ethernet's MAC protocol is unslotted CSMA/CD with binary backoff.

**8. 802.3 Ethernet standards** _(course_slide Chapter_6_V7 #62)_  
Bullets: Common MAC protocol and frame · 2 Mbps to 40 Gbps · Fiber or copper

There are many different Ethernet standards, with a common MAC protocol and frame format. They differ in speed, from 2 Mbps, 10 Mbps and 100 Mbps to 1 Gbps, 10 Gbps and 40 Gbps, and in the physical layer media: fiber or copper cable, as in 100BASE-TX, 100BASE-T4 and 100BASE-FX.

**9. Summary: Ethernet** _(none)_  
Bullets: 

Ethernet is the dominant wired LAN: today a star around a switch. Its frame carries a preamble, 6-byte MAC addresses, a type field and a CRC. It is connectionless and unreliable, leaving recovery to TCP, and it shares a medium with unslotted CSMA/CD and binary backoff.

_Predict (before scene 4):_ An Ethernet adapter receives a frame whose destination is another adapter's MAC address, not broadcast. What does it do? → It discards the frame.  
_Pause and think:_ What is the Ethernet preamble used for? → To synchronize the receiver's and the sender's clock rates.

## Ethernet switches and self-learning  (switches, section 6.4)

**1. The Ethernet switch** _(course_slide Chapter_6_V7 #64)_  
Bullets: Store and forward frames · Forward selectively by MAC · Transparent · Self-learning

An Ethernet switch is a link-layer device that takes an active role. It stores and forwards Ethernet frames. It examines an incoming frame's MAC address and selectively forwards the frame to one or more outgoing links; when a frame is forwarded on a segment, it uses CSMA/CD to access the segment. It is transparent: hosts are unaware of the presence of switches. And it is plug-and-play and self-learning: switches do not need to be configured.

**2. Real switches** _(course_slide Chapter_6_V7 #65)_  
Bullets: Cisco Catalyst 2960-X · Catalyst 1000 Series · A row of Ethernet ports

The slide shows real Ethernet switches: Cisco Catalyst 2960-X units, stacked, and a Catalyst 1000 Series switch. Each front panel is a row of Ethernet ports, one for each host or for another switch, plus uplink ports.

**3. Multiple simultaneous transmissions** _(course_slide Chapter_6_V7 #66)_  
Bullets: Dedicated link per host · Each link its own collision domain · A-A' and B-B' at once

Hosts have a dedicated, direct connection to the switch, and switches buffer packets. The Ethernet protocol is used on each incoming link, but there are no collisions: links are full duplex, and each link is its own collision domain. So on the slide's switch with six interfaces, A to A prime and B to B prime can transmit simultaneously, without collisions.

**4. The switch table** _(course_slide Chapter_6_V7 #67)_  
Bullets: Entry: MAC, interface, time stamp · Built by self-learning

How does the switch know that A prime is reachable via interface 4, and B prime via interface 5? Each switch has a switch table, and each entry has the MAC address of a host, the interface to reach that host, and a time stamp. It looks like a routing table! Entries are created and maintained by self-learning, not by a routing protocol.

**5. A real switch table** _(course_slide Chapter_6_V7 #68)_  
Bullets: Starts empty · Learned: DYNAMIC entries · Aging time 300 s

On a Cisco switch, show mac-address-table prints the switch table, which Cisco calls the CAM table. When the switch starts, the CAM table is empty. As soon as devices transfer frames, the switch uses those frames to build the CAM table dynamically: in the Packet Tracer example, 0001.6462.12ce is learned on port Fa0/3 and 00e0.8fad.629a on Fa0/1, all DYNAMIC, while three addresses sit behind Gig0/1, the link to the other switch. The aging time, 300 seconds for each VLAN, is the TTL of an entry.

**6. Self-learning** _(course_slide Chapter_6_V7 #69)_  
Bullets: Learn the sender's segment · Record the pair · Entry: A, 1, TTL 60

The switch learns which hosts can be reached through which interfaces. When a frame is received, the switch learns the location of the sender: the incoming LAN segment. It records the sender and location pair in the switch table. A frame with source A and destination A prime arrives on interface 1, so the initially empty switch table gets the entry A, interface 1, TTL 60.

**7. Self-learning and forwarding** _(course_slide Chapter_6_V7 #70)_  
Bullets: 1. Learn the sender's interface · 2. Look up the destination · 3. Filter, forward, or flood

When a frame is received at the switch: first, record the incoming link and the MAC address of the sending host. Second, index the switch table using the MAC destination address. Third, if an entry is found for the destination, then, if the destination is on the segment from which the frame arrived, drop the frame; else forward the frame on the interface indicated by the entry. With no entry for the destination, the switch sends the frame out of every interface except the one it came in on.

**8. Flood, then forward** _(course_slide Chapter_6_V7 #71)_  
Bullets: Unknown: flood · Known: one link only · A' learned on 4

Back to the frame from A. Its destination, A prime, has an unknown location, so the switch floods it. When A prime replies, the switch records A prime on interface 4, and the destination A has a known location, so the switch selectively sends the reply on just one link.

**9. Self-learning, frame by frame** _(anim_explainer:switch_learning)_  
Bullets: A to A': learn A, flood · A' to A: learn A', forward on 1 · C to A': forward on 4

The animation sends three frames. Frame A to A prime: the switch learns that A is on interface 1, and A prime is not in the table, so it floods the frame on every other interface. Frame A prime to A: the switch learns that A prime is on interface 4, and A is in the table, so it forwards on interface 1 only. Frame C to A prime: it learns that C is on interface 3, and forwards on interface 4 only.

**10. Interconnecting switches** _(course_slide Chapter_6_V7 #72)_  
Bullets: S4 joins S1, S2, S3 · A to G: via S4 and S3 · Same self-learning

Self-learning switches can be connected together. S1, S2 and S3 each serve a few hosts, and S4 joins them. Sending from A to G, how does S1 know to forward a frame destined to G via S4 and S3? By self-learning: it works exactly the same as in the single-switch case.

**11. A multi-switch exercise** _(course_slide Chapter_6_V7 #73)_  
Bullets: C to I: flooded everywhere · I to C: one path back · S2 learns only C

Suppose C sends a frame to I, and I responds to C. S1 learns that C is on its port to C; no switch knows I yet, so S1 floods the frame, and S4 learns that C is reached through S1, and floods it to S2 and S3, which learn the same and flood it to their hosts; I gets it. Then I replies. S3 learns I's port and already knows C is toward S4, so it sends the reply on that one link; S4 learns I is through S3 and forwards toward S1, and S1 delivers it to C. Afterwards S1, S3 and S4 know both C and I, while S2 knows only C.

**12. An institutional network** _(course_slide Chapter_6_V7 #74)_  
Bullets: Switches inside one IP subnet · Mail and web servers · Router to the outside

An institutional network puts it together: one IP subnet, built from several interconnected switches with the hosts, a mail server and a web server, and a router that connects the subnet to the external network.

**13. Switches versus routers** _(course_slide Chapter_6_V7 #75)_  
Bullets: Both store-and-forward · Router: layer 3, routing algorithms · Switch: layer 2, learning

Like a router, a switch stores and forwards, and keeps a forwarding table. A router examines network-layer headers, and computes its table with routing algorithms and IP addresses. A switch examines only link-layer headers, and fills its table by flooding and learning from MAC addresses.

**14. Summary: Ethernet switches** _(none)_  
Bullets: 

A switch forwards frames by MAC address, transparently to the hosts. It learns where each host is from the source addresses of arriving frames, floods frames to unknown destinations, and filters frames that need not cross. Each link is its own collision domain, so many hosts can send at once.

_Predict (before scene 7):_ A frame from A to A' arrives at a self-learning switch with an empty switch table. What does the switch do with it? → It records that A is on interface 1 and floods the frame on every other interface.  
_Pause and think:_ How does a switch build its switch table, compared with how a router builds its forwarding table? → An Ethernet switch fills its switch table by flooding and learning source MAC addresses; a router runs routing algorithms.

## VLANs  (vlans, section 6.4)

**1. VLANs: motivation** _(course_slide Chapter_6_V7 #77)_  
Bullets: A user moves between departments · One broadcast domain: ARP, DHCP everywhere · Security, privacy, efficiency

Consider a CS user who moves office to EE, but wants to stay connected to the CS switch. And consider a single broadcast domain: all layer-2 broadcast traffic, such as ARP and DHCP, must cross the entire LAN, which raises security, privacy and efficiency issues. Virtual LANs answer both problems.

**2. Port-based VLANs** _(course_slide Chapter_6_V7 #78)_  
Bullets: Many virtual LANs, one physical LAN · Ports grouped by software · EE: 1-8, CS: 9-15

Switches supporting VLAN capabilities can be configured to define multiple virtual LANs over a single physical LAN infrastructure. In a port-based VLAN, switch ports are grouped, by switch management software, so that a single physical switch operates as multiple virtual switches. On the slide, Electrical Engineering uses VLAN ports 1 to 8, and Computer Science uses VLAN ports 9 to 15.

**3. Isolation and forwarding between VLANs** _(course_slide Chapter_6_V7 #79)_  
Bullets: Ports 1-8 reach only 1-8 · Dynamic membership · Between VLANs: a router

Traffic isolation: frames to and from ports 1 to 8 can only reach ports 1 to 8. A VLAN can also be defined by the MAC addresses of the endpoints, rather than by switch port. Membership is dynamic: ports can be dynamically assigned among VLANs. Forwarding between VLANs is done by routing, just as with separate switches.

**4. VLANs spanning multiple switches** _(course_slide Chapter_6_V7 #80)_  
Bullets: Trunk port between switches · EE: 2, 3, 5; CS: 4, 6, 7, 8 · 802.1q adds the VLAN ID

When VLANs span multiple switches, a trunk port carries frames between VLANs defined over multiple physical switches. On the slide, ports 2, 3 and 5 belong to the EE VLAN, and ports 4, 6, 7 and 8 to the CS VLAN. Frames forwarded within a VLAN between switches can't be vanilla 802.1 frames: they must carry VLAN ID information. The 802.1q protocol adds and removes the additional header fields for frames forwarded between trunk ports.

**5. The 802.1Q frame** _(course_slide Chapter_6_V7 #81)_  
Bullets: Tag Protocol Identifier: 0x8100 · 12-bit VLAN ID, 3-bit priority · CRC recomputed

The 802.1Q VLAN frame is an Ethernet frame with a tag added after the source address: a 2-byte Tag Protocol Identifier, with the value 81-00, and Tag Control Information, which holds a 12-bit VLAN ID field and a 3-bit priority field, like the IP type of service. The value 0x8100 indicates an IEEE 802.1Q frame. Because the frame changed, the CRC is recomputed.

**6. A VLAN configuration example** _(course_slide Chapter_6_V7 #83)_  
Bullets: Access ports: one VLAN each · Trunk port: allowed vlan 2-4 · Save: copy running-config

A Cisco Packet Tracer example builds two VLANs on two switches. PC 1 and PC 2, 192.168.1.2 and 192.168.1.3, and PC 6 are in VLAN 2; PC 3, PC 4 and PC 5 are in VLAN 3. On Switch 1, interface fastEthernet 0/2 gets switchport mode access and switchport access vlan 2, and 0/4 gets vlan 3. Interface fastEthernet 0/1, the link to Switch 2, gets switchport mode trunk, with trunk allowed vlan 2-4, so tagged frames of both VLANs cross it. Finally, copy running-config startup-config saves the configuration.

**7. Summary: VLANs** _(none)_  
Bullets: 

VLANs split one physical LAN into several virtual ones, by port or by MAC address, isolating their broadcast traffic. Forwarding between VLANs takes a router, and VLANs that span switches use trunk ports with 802.1Q tags carrying a 12-bit VLAN ID.

_Predict (before scene 3):_ In a port-based VLAN, can a frame from port 2, in the EE VLAN, reach port 10, in the CS VLAN, directly? → No: traffic is isolated; it must go through a router.  
_Pause and think:_ Which field does 802.1Q add to frames sent over a VLAN trunk port? → A tag with a 12-bit VLAN ID (and 0x8100 as its identifier).

## MPLS  (mpls, section 6.5)

**1. MPLS between layers 2 and 3** _(course_slide Chapter_6_V7 #85)_  
Bullets: Layer 2.5 · Over ATM, Frame Relay, SONET, Ethernet

Multiprotocol label switching, MPLS, operates between layer 2, the data link layer, and layer 3, the network layer: a layer 2.5 protocol. It supports layer 2 technologies such as Asynchronous Transfer Mode, Frame Relay, SONET or Ethernet, and it eliminates the need for multiple layer-2 networks to satisfy different types of traffic. MPLS is a packet-switched network.

**2. The MPLS header** _(course_slide Chapter_6_V7 #86)_  
Bullets: Fixed-length label, fast lookup · Between link and IP headers · 20-bit label, Exp, S, TTL

The initial goal of MPLS was high-speed IP forwarding using a fixed length label instead of the IP address: a fast lookup with a fixed length identifier, rather than longest prefix matching. It borrows ideas from the virtual circuit approach, but the IP datagram still keeps its IP address. The MPLS header sits between the link-layer header, PPP or Ethernet, and the IP header. It has a 20-bit label, the Exp bits, reserved for experimental use, an S bit, and a TTL.

**3. MPLS operation** _(course_slide Chapter_6_V7 #88)_  
Bullets: 1a. OSPF, IS-IS: reachability · 1b. LDP: label mappings · 2. Ingress labels · 3. Core swaps · 4. Egress removes

MPLS works in four steps. 1a: existing routing protocols, such as OSPF and IS-IS, establish reachability to the destination networks. 1b: the Label Distribution Protocol, LDP, establishes label to destination network mappings. 2: the ingress edge LSR, a label switch router, receives a packet, performs layer 3 value-added services, and labels the packet. 3: the LSRs in the core switch packets using label swapping. 4: the edge LSR at the egress removes the label and delivers the packet.

**4. Encapsulations, and a captured packet** _(course_slide Chapter_6_V7 #89)_  
Bullets: PPP, MAC or ATM header, then label · Type 0x8847 · Label 19, S = 1, TTL 254

One or more labels are appended to the packet. Over SONET or SDH, the label goes between the PPP header and the layer 3 packet; on a LAN, between the MAC header and the packet; and in ATM, the label is carried in the cell header itself. The Wireshark capture shows a ping from 192.168.1.1 to 192.168.4.1. Frame 46's Ethernet type is 0x8847, an MPLS label switched packet, and its MPLS header has label 19, experimental bits 0, the bottom of label stack bit S = 1, and a TTL of 254; the IP header follows.

**5. Label-switched routers** _(course_slide Chapter_6_V7 #90)_  
Bullets: Forward by label only · Separate MPLS table · Traffic engineering, fast reroute

MPLS capable routers are known as label-switched routers. They forward packets to the outgoing interface based only on the label value, without inspecting the IP address. The MPLS forwarding table is distinct from the IP forwarding table. This gives flexibility: MPLS forwarding decisions can differ from those of IP. They can use the destination and source addresses to route flows to the same destination differently, which is traffic engineering, and they can re-route flows quickly if a link fails, with pre-computed backup paths.

**6. IP paths** _(course_slide Chapter_6_V7 #91)_  
Bullets: Destination address alone · R5 and R6 traffic merge at R4 · Both then share one route

With IP routing, the path to a destination is determined by the destination address alone. Traffic to A from R5 and traffic to A from R6 meet at R4, and from there they must follow the same route, through R2, because the IP routers look only at A's address.

**7. MPLS versus IP paths** _(course_slide Chapter_6_V7 #92)_  
Bullets: IP: destination only · MPLS: source and destination · Fast reroute

With MPLS routing, the path to a destination can be based on the source and destination addresses: the entry router, R4, can use different MPLS routes to A, for example based on the source address. Fast reroute precomputes backup routes in case of a link failure.

**8. MPLS signaling and forwarding tables** _(course_slide Chapter_6_V7 #93)_  
Bullets: Modified OSPF, IS-IS · RSVP-TE sets up forwarding · In label to out label

MPLS signaling modifies the link-state flooding protocols OSPF and IS-IS to carry information used by MPLS routing, such as the link bandwidth and the amount of reserved link bandwidth. The entry MPLS router uses the RSVP-TE signaling protocol to set up MPLS forwarding at the downstream routers. Each router's MPLS forwarding table maps an in label to an out label and an out interface, so the label changes at every hop.

**9. MPLS forwarding tables** _(course_slide Chapter_6_V7 #94)_  
Bullets: To A: label 10 via R3, or 8 via R2 · R1: in 6, label removed · To D: 12, then 9

Follow the tables to A. R4 has two paths: it can send a packet for A with out label 10 on interface 0, or with out label 8 on interface 1. On the first path, R3 takes in label 10 and sends it out with label 6 on interface 1; on the second, R2 takes in label 8 and sends out label 6 on interface 0. Either way R1 receives in label 6, removes the label, shown by a dash, and delivers to A on interface 0. For D, R4 uses label 12, and R3 swaps 12 for 9 and sends it out of interface 0 toward D.

**10. A label swap on a real router** _(course_slide Chapter_6_V7 #95)_  
Bullets: In tag 18, out tag 16 · Prefix 10.0.0.102/32 via Fa0/1 · Pop tag: remove the label

Continuing from the previous example, the packet with label 18 from PE1 arrives on P1, an LSR. P1 examines the label, incoming tag 18, and swaps it with its own label, outgoing tag 16, as its forwarding table shows: local tag 18, outgoing tag 16, for prefix 10.0.0.102/32, out of interface Fa0/1 to the next hop 10.1.1.6. Entries marked Pop tag remove the label instead.

**11. Another forwarding table** _(course_slide Chapter_6_V7 #96)_  
Bullets: Tag 18 out as 21 · Tag 22 out as 16 · One hop away: Pop tag

In a six-router network, Pomerol's table works the same way. A packet arriving with local tag 18 leaves with tag 21 for 10.10.10.4/32 on Se3/0, and local tag 22 leaves with tag 16 for 10.10.10.5/32. For routers that are one hop away, such as 10.10.10.1/32 under local tag 17, the outgoing tag is Pop tag: Pomerol removes the label, because the next router is the destination itself.

**12. Example 1: forwarding with LDP** _(course_slide Chapter_6_V7 #97)_  
Bullets: Push 20 at the ingress · Swap 20 for 30 · Pop at the egress

Step 3 of Example 1 forwards traffic hop by hop using labels. The ingress PE node adds a label to the packet, a push: for 128.89.25.4, out label 20 on interface 1, from its MPLS forwarding table. The downstream node uses the label for its forwarding decision: in label 20 is swapped to out label 30, on interface 0. The egress PE has in label 30 with no out label, so it removes the label, a pop, and forwards the original packet. Traffic for 171.69 is pushed with label 21, then swapped to 36.

**13. Example 2** _(course_slide Chapter_6_V7 #98)_  
Bullets: Ingress: FEC to label · Core: swap · Egress: remove

Example 2, to read, draws the same idea as a figure. The ingress edge node maps each destination to an out label and interface, the core MPLS node swaps the in label for an out label, and the egress edge node removes it before delivering 128.89.25.4's packet. Packets for 171.69 split off at the core node, on their own label.

**14. Example 3: routing information** _(course_slide Chapter_6_V7 #99)_  
Bullets: Routing updates: OSPF, EIGRP · "You can reach 128.89 through me" · No labels yet

Example 3 builds MPLS in three steps. First, ordinary routing updates, with OSPF or EIGRP, spread reachability: the router next to 128.89 says you can reach 128.89 through me, the middle router says you can reach 128.89 and 171.69 through me, and so on. The tables now hold address prefixes and out interfaces, but no labels yet.

**15. Example 3: assigning labels** _(course_slide Chapter_6_V7 #100)_  
Bullets: LDP, downstream allocation · Middle: 4 to 9, 5 to 7 · Ingress: 4 or 5

Second, the Label Distribution Protocol, LDP, assigns labels with downstream allocation: each router tells its upstream neighbor which label to use. The egress router says use label 9 for 128.89; the middle router says use label 4 for 128.89 and use label 5 for 171.69; and the router toward 171.69 says use label 7. So the middle router's table maps in label 4 to out label 9, and in label 5 to out label 7.

**16. Example 3: forwarding packets** _(course_slide Chapter_6_V7 #101)_  
Bullets: Ingress: push 4 · Core: swap 4 for 9 · Egress: pop

Third, the packets. A packet for 128.89.25.4 arrives at the ingress as plain IP and leaves with label 4. The label switch forwards based on the label alone, swapping 4 for 9. The egress router, with in label 9 and no out label, removes it and delivers the plain IP packet.

**17. How MPLS works, in ten steps** _(course_slide Chapter_6_V7 #102)_  
Bullets: IP routing to the ingress · Ingress LER: push 24 · LSR: swap to 15 · Egress LER: pop, IP routing out

The last picture tells the whole story in ten steps. The payload is IP routed to the ingress LER, the label edge router, which pushes label 24. The LSR receives label 24 and swaps it for label 15. The egress LER removes label 15, and the payload continues by ordinary IP routing.

**18. Summary: MPLS** _(none)_  
Bullets: 

MPLS adds a short fixed-length label between the link and IP headers. Label-switched routers forward by label alone, along paths set up with RSVP-TE, which allows traffic engineering on source and destination, and fast reroute around failures.

_Predict (before scene 5):_ An MPLS label-switched router receives a packet. Does it look at the IP address to forward it? → No: it forwards on the label value only.  
_Pause and think:_ Where does the MPLS header sit in a frame? → Between the link-layer header and the IP header.

## Data center networks  (data_center_networks, section 6.6)

**1. Data center networks** _(course_slide Chapter_6_V7 #105)_  
Bullets: 10s to 100s of thousands of hosts · e-business, content, search · Load and bottlenecks

Data centers hold 10s to 100s of thousands of hosts, often closely coupled, in close proximity. They serve e-business, such as Amazon; content servers, such as YouTube, Akamai, Apple and Microsoft; and search engines and data mining, such as Google. The challenges: multiple applications, each serving massive numbers of clients, and managing and balancing load while avoiding processing, networking and data bottlenecks.

**2. Load balancers and the switch hierarchy** _(course_slide Chapter_6_V7 #106)_  
Bullets: Load balancer: application-layer routing · Border and access routers · Tier-1, tier-2, TOR switches

A load balancer does application-layer routing: it receives external client requests, directs the workload within the data center, and returns results to the external client, hiding the data center's internals from the client. Inside, a border router and access routers connect to tier-1 switches, then tier-2 switches, then top of rack switches, TOR switches, above the server racks.

**3. Rich interconnection** _(course_slide Chapter_6_V7 #107)_  
Bullets: Many paths between racks · Higher throughput · Redundancy

The switches and racks have a rich interconnection. This increases the throughput between racks, because multiple routing paths are possible, and it increases the reliability through redundancy.

**4. Summary: data center networks** _(none)_  
Bullets: 

A data center network connects tens of thousands of servers through top of rack, tier-2 and tier-1 switches, with load balancers spreading client requests. Rich interconnection gives many paths between racks, for throughput and reliability.

_Predict (before scene 2):_ In a data center network, what hides the data center's internals from the external clients? → The load balancer.  
_Pause and think:_ Why do data center networks interconnect switches and racks richly? → More throughput between racks (multiple paths) and reliability through redundancy.

## A day in the life of a web request  (day_in_the_life, section 6.7)

**1. Synthesis** _(course_slide Chapter_6_V7 #109)_  
Bullets: All four layers · Goal: every protocol involved · Scenario: one web page

The journey down the protocol stack is complete: application, transport, network, link. Now, putting it all together. The goal: identify, review and understand the protocols, at all layers, involved in a seemingly simple scenario, requesting a web page. The scenario: a student attaches a laptop to a campus network, and requests and receives www.google.com.

**2. A day in the life of a web request** _(course_slide Chapter_6_V7 #110)_  
Bullets: Laptop on the campus network · Request www.google.com · Every layer involved

The scenario's laptop joins the school network 68.80.2.0/24, inside the Comcast network 68.80.0.0/13, and requests www.google.com, which is in Google's network 64.233.160.0/19, at 64.233.169.105.

**3. Connecting: DHCP** _(course_slide Chapter_6_V7 #111)_  
Bullets: DHCP in UDP in IP in Ethernet · Broadcast · Received at the router

The connecting laptop needs its own IP address, the address of its first-hop router, and the address of its DNS server, so it uses DHCP. The DHCP request is encapsulated in UDP, encapsulated in IP, encapsulated in 802.3 Ethernet. The Ethernet frame is broadcast, to destination FFFFFFFFFFFF, on the LAN, and received at the router running DHCP, where it is demultiplexed up to DHCP.

**4. The DHCP ACK** _(course_slide Chapter_6_V7 #112)_  
Bullets: ACK: IP, router, DNS server · Switch learning on the way · Client configured

The router's DHCP server answers with a DHCP ACK containing the client's IP address, the first-hop router's IP address, and the name and IP address of the DNS server. The frame is forwarded through the LAN by switch learning, and demultiplexed up to DHCP at the client. The client now has an IP address, and knows the name and address of the DNS server and the IP address of its first-hop router.

**5. The router's MAC address** _(course_slide Chapter_6_V7 #113)_  
Bullets: DNS query ready · ARP for the router's MAC · ARP reply

Before sending the HTTP request, the laptop needs the IP address of www.google.com, so it prepares a query for DNS. To send that frame to the router, it needs the MAC address of the router's interface: ARP. The ARP query is broadcast, the router replies with an ARP reply giving its MAC address, and the client can now send the frame with the DNS query.

**6. DNS** _(course_slide Chapter_6_V7 #114)_  
Bullets: DNS query in UDP · Routed through Comcast · Reply: Google's IP address

The DNS query goes out. The IP datagram is forwarded from the campus network into the Comcast network, routed by tables created by RIP, OSPF, IS-IS and BGP, to the DNS server, which replies to the client with the IP address of www.google.com.

**7. TCP** _(course_slide Chapter_6_V7 #115)_  
Bullets: SYN: step 1 · SYNACK: step 2 · Connection established

To send the HTTP request, the client first opens a TCP socket to the web server. The TCP SYN segment, step 1 of the 3-way handshake, is inter-domain routed to the web server. The web server responds with a TCP SYNACK, step 2, and the TCP connection is established.

**8. HTTP** _(course_slide Chapter_6_V7 #116)_  
Bullets: HTTP request in the socket · Routed to Google · Reply: the page

Then the HTTP request is sent into the TCP socket, and the IP datagram containing it is routed to www.google.com. The web server responds with an HTTP reply containing the web page, the datagram is routed back to the client, and the web page is finally displayed.

**9. Summary: a day in the life** _(none)_  
Bullets: 

One click on a web link uses the whole stack: DHCP to get an address, ARP to find the router's MAC address, DNS over UDP to find the server's IP address, routing by OSPF and BGP across ISPs, a TCP handshake, and finally the HTTP request and reply.

_Predict (before scene 5):_ Before sending its first DNS query, which protocol does the laptop need to reach its first-hop router? → ARP, to learn the router's MAC address.  
_Pause and think:_ In a day in the life of a web request, in which order are DHCP, ARP, DNS, TCP and HTTP used? → DHCP, ARP, DNS, TCP, HTTP.
