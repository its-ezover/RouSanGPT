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
Bullets: In the NIC or a chip · Link + physical layer · Send: frame; receive: check, extract

The link layer is implemented in each and every host, in an adaptor, a network interface card, NIC, or on a chip, such as an Ethernet card, an 802.11 card or an Ethernet chipset. The adaptor implements the link layer and the physical layer, and it attaches into the host's system buses. It is a combination of hardware, software and firmware. On the sending side, the adaptor encapsulates the datagram in a frame and adds error checking bits; on the receiving side, it looks for errors and extracts the datagram, passing it to the upper layer.

**6. Summary: link layer services** _(none)_  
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

**5. TDMA and FDMA** _(course_slide Chapter_6_V7 #18)_  
Bullets: TDMA: fixed time slots · FDMA: fixed frequency bands · Unused: idle

TDMA, time division multiple access, gives access to the channel in rounds: each station gets a fixed length slot, as long as a packet transmission time, in each round, and unused slots go idle. In the example, a 6-station LAN where stations 1, 3 and 4 have packets to send, slots 2, 5 and 6 are idle. FDMA, frequency division multiple access, divides the channel spectrum into frequency bands, and each station is assigned a fixed band; the unused transmission time in frequency bands 2, 5 and 6 goes idle.

**6. Summary: channel partitioning** _(none)_  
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

**5. Pure ALOHA** _(course_slide Chapter_6_V7 #27)_  
Bullets: Transmit at once, no slots · Vulnerable from t0 - 1 to t0 + 1 · Best: 1/(2e) = 0.18

Pure, unslotted ALOHA is simpler, with no synchronization: when a frame first arrives, the node transmits it immediately. But the collision probability increases: a frame sent at t0 collides with other frames sent in t0 minus 1 to t0 plus 1. Choosing the optimum p and letting N go to infinity gives 1 over 2e, which is 0.18: even worse than slotted ALOHA.

**6. Efficiency with 10 nodes** _(explainer:aloha ['10'])_  
Bullets: Slotted best: 0.387 · Pure best: 0.199

The figure draws both efficiencies against p for 10 nodes. Slotted ALOHA's curve, N p times 1 minus p to the N minus 1, is highest at p = 1 over N, 0.1, where it reaches 0.387; as N grows it tends to 1 over e, 0.37. Pure ALOHA's curve is lower, because a frame can collide with frames that start in a window twice as long; its best is 0.199, tending to 0.18.

**7. Summary: ALOHA** _(none)_  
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

**4. The Ethernet CSMA/CD algorithm** _(course_slide Chapter_6_V7 #32)_  
Bullets: Sense, transmit · Collision: abort, jam · Binary exponential backoff: K x 512 bit times

Ethernet's algorithm has five steps. One: the NIC receives a datagram from the network layer and creates a frame. Two: if the NIC senses the channel idle, it starts the frame transmission; if busy, it waits until the channel is idle, then transmits. Three: if it transmits the entire frame without detecting another transmission, it is done with the frame. Four: if it detects another transmission while transmitting, it aborts and sends a jam signal. Five: after aborting, the NIC enters binary exponential backoff: after the m-th collision, it chooses K at random from 0 to 2 to the m minus 1, waits K times 512 bit times, and returns to step 2. More collisions mean a longer backoff interval.

**5. CSMA/CD efficiency** _(course_slide Chapter_6_V7 #33)_  
Bullets: 1 / (1 + 5 tprop/ttrans) · To 1 as tprop -> 0 · Better than ALOHA

Let t prop be the maximum propagation delay between 2 nodes in the LAN, and t trans the time to transmit a maximum-size frame. The efficiency of CSMA/CD is 1 divided by 1 plus 5 times t prop over t trans. It goes to 1 as t prop goes to 0, and as t trans goes to infinity. So it performs better than ALOHA, and it is simple, cheap and decentralized!

**6. Summary: CSMA/CD** _(none)_  
Bullets: 

CSMA listens before it talks, but propagation delay still allows collisions. CSMA/CD detects them, aborts, sends a jam signal and backs off for a random number of 512 bit times, doubling the range after each collision. Its efficiency approaches 1 when the propagation delay is small.

_Predict (before scene 4):_ After the second collision, from which range does an Ethernet NIC using CSMA/CD choose K? → From 0 to 3: 0 to 2^2 - 1.  
_Pause and think:_ Why can CSMA nodes still collide even though they listen before transmitting? → Propagation delay: a node may not hear another's transmission yet.

## Taking-turns protocols and DOCSIS  (taking_turns, section 6.3)

**1. Why taking turns** _(course_slide Chapter_6_V7 #34)_  
Bullets: Partitioning: bad at low load · Random access: bad at high load · Taking turns: best of both

Channel partitioning MAC protocols share the channel efficiently and fairly at high load, but they are inefficient at low load: there is delay in channel access, and 1 over N of the bandwidth is allocated even if only 1 node is active. Random access MAC protocols are efficient at low load, since a single node can fully use the channel, but at high load they suffer collision overhead. Taking turns protocols look for the best of both worlds.

**2. Polling** _(course_slide Chapter_6_V7 #35)_  
Bullets: Master invites slaves · Overhead, latency · Master: single point of failure

In polling, a master node invites the slave nodes to transmit in turn. It is typically used with dumb slave devices. Its concerns are the polling overhead, latency, and a single point of failure: the master.

**3. Token passing** _(course_slide Chapter_6_V7 #36)_  
Bullets: Token passed in order · Holder sends · Token: single point of failure

In token passing, a control token is passed from one node to the next, sequentially, and only the node holding the token may send data. Its concerns are the token overhead, latency, and a single point of failure: the token.

**4. Summary of MAC protocols** _(course_slide Chapter_6_V7 #38)_  
Bullets: Partitioning: TDMA, FDMA · Random: ALOHA, CSMA/CD (Ethernet), CSMA/CA (WiFi) · Turns: polling, token passing

To sum up the MAC protocols: channel partitioning works by time, frequency or code, as in time division and frequency division. Random access is dynamic: ALOHA, S-ALOHA, CSMA and CSMA/CD. Carrier sensing is easy in some technologies, such as wires, and hard in others, such as wireless. CSMA/CD is used in Ethernet, and CSMA/CA in 802.11. Taking turns uses polling from a central site, or token passing, as in Bluetooth, FDDI and token ring.

**5. Summary: taking turns protocols** _(none)_  
Bullets: 

Taking turns protocols aim for efficiency at both low and high load. Polling has a master invite each node, and token passing hands a token around; both add overhead and latency, and both have a single point of failure.

_Predict (before scene 2):_ With taking turns by polling, what happens if the master node fails? → No one can transmit: the master is a single point of failure.  
_Pause and think:_ Which taking turns protocol passes a control token from node to node? → Token passing.

## MAC addresses and ARP  (mac_and_arp, section 6.4)

**1. MAC addresses** _(course_slide Chapter_6_V7 #41)_  
Bullets: IP: 32 bits, layer 3 · MAC: 48 bits, local · e.g. 1A-2F-BB-76-09-AD

A 32-bit IP address is a network-layer address for an interface, used for layer 3 forwarding. A MAC address, also called a LAN, physical or Ethernet address, is used locally to get a frame from one interface to another physically-connected interface, in the same network in the IP addressing sense. For most LANs it is 48 bits long, burned in the NIC's ROM, and sometimes also software settable. For example, 1A-2F-BB-76-09-AD, written in hexadecimal, where each numeral is 4 bits.

**2. Unique, flat and portable** _(course_slide Chapter_6_V7 #44)_  
Bullets: IEEE allocates · MAC: like a national ID · IP: like a postal address

Each adapter on a LAN has a unique LAN address. MAC address allocation is administered by IEEE: a manufacturer buys a portion of the MAC address space, to assure uniqueness. The slide compares a MAC address to a national ID number, and an IP address to a postal address. The MAC address is flat, so it is portable: you can move a LAN card from one LAN to another. The IP address is hierarchical, so it is not portable: it depends on the IP subnet to which the node is attached.

**3. From IP address to MAC address** _(course_slide Chapter_6_V7 #45)_  
Bullets: IP address to MAC address · ARP table in each node · TTL: typically 20 min

How does a node determine an interface's MAC address, knowing its IP address? With ARP, the address resolution protocol. Each IP node, host or router, on a LAN has an ARP table: IP to MAC address mappings for some LAN nodes, each with a TTL, the time to live after which the mapping will be forgotten, typically 20 minutes.

**4. ARP on the same LAN** _(anim_message_exchange:arp)_  
Bullets: Broadcast query to FF-FF-FF-FF-FF-FF · Unicast reply · Soft state, plug-and-play

A wants to send a datagram to B, but B's MAC address is not in A's ARP table. So A broadcasts an ARP query containing B's IP address, to the destination MAC address FF-FF-FF-FF-FF-FF, and all nodes on the LAN receive it. B replies to A with its MAC address, in a frame sent to A's MAC address, unicast. A caches the IP to MAC address pair in its ARP table until the information becomes old and times out. This is soft state: information that times out unless it is refreshed. ARP is plug-and-play: nodes create their ARP tables without intervention from a network administrator.

**5. Summary: MAC addresses and address translation** _(none)_  
Bullets: 

IP addresses are hierarchical, 32-bit network-layer addresses; MAC addresses are flat, 48-bit link-layer addresses burned into each adapter. ARP translates one into the other on a LAN: a broadcast query, a unicast reply, and a cached entry that times out.

_Predict (before scene 4):_ Which destination MAC address does an ARP query use? → The broadcast address FF-FF-FF-FF-FF-FF.  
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

**3. The Ethernet frame** _(course_slide Chapter_6_V7 #59)_  
Bullets: Preamble, dest, source, type, data, CRC · Preamble: 7 x 10101010 + 10101011 · Synchronizes clocks

The sending adapter encapsulates the IP datagram in an Ethernet frame with the fields preamble, destination address, source address, type, data, the payload, and CRC. The preamble is 7 bytes with the pattern 10101010, followed by one byte with the pattern 10101011, 8 bytes in total. It is used to synchronize the receiver's and sender's clock rates.

**4. Addresses, type and CRC** _(course_slide Chapter_6_V7 #60)_  
Bullets: 6-byte MAC addresses · Match or broadcast: pass up · Type: higher protocol · CRC: drop on error

The addresses are the 6-byte source and destination MAC addresses. If the adapter receives a frame with a matching destination address, or with the broadcast address, as an ARP packet has, it passes the data in the frame to the network layer protocol; otherwise it discards the frame. The type field indicates the higher layer protocol, mostly IP, but others are possible, such as Novell IPX and AppleTalk. The CRC, a cyclic redundancy check at the receiver, detects errors: if one is found, the frame is dropped.

**5. Unreliable and connectionless** _(course_slide Chapter_6_V7 #61)_  
Bullets: No handshaking · No ACKs or NAKs · Unslotted CSMA/CD, binary backoff

Ethernet is connectionless: there is no handshaking between the sending and receiving NICs. It is unreliable: the receiving NIC doesn't send ACKs or NAKs to the sending NIC. Data in dropped frames is recovered only if the initial sender uses a higher layer reliable data transfer, such as TCP; otherwise the dropped data is lost. Ethernet's MAC protocol is unslotted CSMA/CD with binary backoff.

**6. 802.3 Ethernet standards** _(course_slide Chapter_6_V7 #62)_  
Bullets: Common MAC protocol and frame · 2 Mbps to 40 Gbps · Fiber or copper

There are many different Ethernet standards, with a common MAC protocol and frame format. They differ in speed, from 2 Mbps, 10 Mbps and 100 Mbps to 1 Gbps, 10 Gbps and 40 Gbps, and in the physical layer media: fiber or copper cable, as in 100BASE-TX, 100BASE-T4 and 100BASE-FX.

**7. Summary: Ethernet** _(none)_  
Bullets: 

Ethernet is the dominant wired LAN: today a star around a switch. Its frame carries a preamble, 6-byte MAC addresses, a type field and a CRC. It is connectionless and unreliable, leaving recovery to TCP, and it shares a medium with unslotted CSMA/CD and binary backoff.

_Predict (before scene 4):_ An Ethernet adapter receives a frame whose destination is another adapter's MAC address, not broadcast. What does it do? → It discards the frame.  
_Pause and think:_ What is the Ethernet preamble used for? → To synchronize the receiver's and the sender's clock rates.

## Ethernet switches and self-learning  (switches, section 6.4)

**1. The Ethernet switch** _(course_slide Chapter_6_V7 #64)_  
Bullets: Store and forward frames · Forward selectively by MAC · Transparent · Self-learning

An Ethernet switch is a link-layer device that takes an active role. It stores and forwards Ethernet frames. It examines an incoming frame's MAC address and selectively forwards the frame to one or more outgoing links; when a frame is forwarded on a segment, it uses CSMA/CD to access the segment. It is transparent: hosts are unaware of the presence of switches. And it is plug-and-play and self-learning: switches do not need to be configured.

**2. Multiple simultaneous transmissions** _(course_slide Chapter_6_V7 #66)_  
Bullets: Dedicated link per host · Each link its own collision domain · A-A' and B-B' at once

Hosts have a dedicated, direct connection to the switch, and switches buffer packets. The Ethernet protocol is used on each incoming link, but there are no collisions: links are full duplex, and each link is its own collision domain. So on the slide's switch with six interfaces, A to A prime and B to B prime can transmit simultaneously, without collisions.

**3. The switch table** _(course_slide Chapter_6_V7 #67)_  
Bullets: Entry: MAC, interface, time stamp · Built by self-learning

How does the switch know that A prime is reachable via interface 4, and B prime via interface 5? Each switch has a switch table, and each entry has the MAC address of a host, the interface to reach that host, and a time stamp. It looks like a routing table! Entries are created and maintained by self-learning, not by a routing protocol.

**4. Self-learning and forwarding** _(course_slide Chapter_6_V7 #70)_  
Bullets: 1. Learn the sender's interface · 2. Look up the destination · 3. Filter, forward, or flood

When a frame is received at the switch: first, record the incoming link and the MAC address of the sending host. Second, index the switch table using the MAC destination address. Third, if an entry is found for the destination, then, if the destination is on the segment from which the frame arrived, drop the frame; else forward the frame on the interface indicated by the entry. With no entry for the destination, the switch sends the frame out of every interface except the one it came in on.

**5. Self-learning, frame by frame** _(anim_explainer:switch_learning)_  
Bullets: A to A': learn A, flood · A' to A: learn A', forward on 1 · C to A': forward on 4

The animation sends three frames. Frame A to A prime: the switch learns that A is on interface 1, and A prime is not in the table, so it floods the frame on every other interface. Frame A prime to A: the switch learns that A prime is on interface 4, and A is in the table, so it forwards on interface 1 only. Frame C to A prime: it learns that C is on interface 3, and forwards on interface 4 only.

**6. Switches versus routers** _(course_slide Chapter_6_V7 #75)_  
Bullets: Both store-and-forward · Router: layer 3, routing algorithms · Switch: layer 2, learning

Like a router, a switch stores and forwards, and keeps a forwarding table. A router examines network-layer headers, and computes its table with routing algorithms and IP addresses. A switch examines only link-layer headers, and fills its table by flooding and learning from MAC addresses.

**7. Summary: Ethernet switches** _(none)_  
Bullets: 

A switch forwards frames by MAC address, transparently to the hosts. It learns where each host is from the source addresses of arriving frames, floods frames to unknown destinations, and filters frames that need not cross. Each link is its own collision domain, so many hosts can send at once.

_Predict (before scene 5):_ A frame from A to A' arrives at a self-learning switch with an empty switch table. What does the switch do with it? → It records that A is on interface 1 and floods the frame on every other interface.  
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

**6. Summary: VLANs** _(none)_  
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

**3. Label-switched routers** _(course_slide Chapter_6_V7 #90)_  
Bullets: Forward by label only · Separate MPLS table · Traffic engineering, fast reroute

MPLS capable routers are known as label-switched routers. They forward packets to the outgoing interface based only on the label value, without inspecting the IP address. The MPLS forwarding table is distinct from the IP forwarding table. This gives flexibility: MPLS forwarding decisions can differ from those of IP. They can use the destination and source addresses to route flows to the same destination differently, which is traffic engineering, and they can re-route flows quickly if a link fails, with pre-computed backup paths.

**4. MPLS versus IP paths** _(course_slide Chapter_6_V7 #92)_  
Bullets: IP: destination only · MPLS: source and destination · Fast reroute

With IP routing, the path to a destination is determined by the destination address alone. With MPLS routing, the path to a destination can be based on the source and destination addresses: the entry router, R4, can use different MPLS routes to A, for example based on the source address. Fast reroute precomputes backup routes in case of a link failure.

**5. MPLS signaling and forwarding tables** _(course_slide Chapter_6_V7 #93)_  
Bullets: Modified OSPF, IS-IS · RSVP-TE sets up forwarding · In label to out label

MPLS signaling modifies the link-state flooding protocols OSPF and IS-IS to carry information used by MPLS routing, such as the link bandwidth and the amount of reserved link bandwidth. The entry MPLS router uses the RSVP-TE signaling protocol to set up MPLS forwarding at the downstream routers. Each router's MPLS forwarding table maps an in label to an out label and an out interface, so the label changes at every hop.

**6. Summary: MPLS** _(none)_  
Bullets: 

MPLS adds a short fixed-length label between the link and IP headers. Label-switched routers forward by label alone, along paths set up with RSVP-TE, which allows traffic engineering on source and destination, and fast reroute around failures.

_Predict (before scene 3):_ An MPLS label-switched router receives a packet. Does it look at the IP address to forward it? → No: it forwards on the label value only.  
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

**1. A day in the life of a web request** _(course_slide Chapter_6_V7 #110)_  
Bullets: Laptop on the campus network · Request www.google.com · Every layer involved

The journey down the protocol stack is complete, so let's put it all together. The scenario: a student attaches a laptop to the campus network, the school network 68.80.2.0/24, inside the Comcast network 68.80.0.0/13, and requests www.google.com, which is in Google's network 64.233.160.0/19, at 64.233.169.105.

**2. Connecting: DHCP** _(course_slide Chapter_6_V7 #111)_  
Bullets: DHCP in UDP in IP in Ethernet · Broadcast · ACK: IP, router, DNS server

The connecting laptop needs its own IP address, the address of its first-hop router, and the address of its DNS server, so it uses DHCP. The DHCP request is encapsulated in UDP, encapsulated in IP, encapsulated in 802.3 Ethernet. The Ethernet frame is broadcast, to destination FFFFFFFFFFFF, on the LAN, and received at the router running DHCP. The router's DHCP server answers with a DHCP ACK containing the client's IP address, the first-hop router's IP address, and the name and IP address of the DNS server. The frame is forwarded through the LAN by switch learning, and demultiplexed up to DHCP at the client.

**3. The router's MAC address, then DNS** _(course_slide Chapter_6_V7 #114)_  
Bullets: ARP for the router's MAC · DNS query in UDP · Routed through Comcast

Before sending the HTTP request, the laptop needs the IP address of www.google.com: DNS. It creates a DNS query, encapsulated in UDP, encapsulated in IP, encapsulated in Ethernet. To send the frame to the router, it needs the MAC address of the router's interface: ARP. The ARP query is broadcast, the router replies with an ARP reply giving its MAC address, and the client can now send the frame with the DNS query. The IP datagram is forwarded from the campus network into the Comcast network, routed by tables created by RIP, OSPF, IS-IS and BGP, to the DNS server, which replies to the client with the IP address of www.google.com.

**4. TCP, then HTTP** _(course_slide Chapter_6_V7 #116)_  
Bullets: SYN, SYNACK: TCP connection · HTTP request · Reply: the page

To send the HTTP request, the client first opens a TCP socket to the web server. The TCP SYN segment, step 1 of the 3-way handshake, is inter-domain routed to the web server. The web server responds with a TCP SYNACK, step 2, and the TCP connection is established. Then the HTTP request is sent into the TCP socket, and the IP datagram containing it is routed to www.google.com. The web server responds with an HTTP reply containing the web page, the datagram is routed back to the client, and the web page is finally displayed.

**5. Summary: a day in the life** _(none)_  
Bullets: 

One click on a web link uses the whole stack: DHCP to get an address, ARP to find the router's MAC address, DNS over UDP to find the server's IP address, routing by OSPF and BGP across ISPs, a TCP handshake, and finally the HTTP request and reply.

_Predict (before scene 3):_ Before sending its first DNS query, which protocol does the laptop need to reach its first-hop router? → ARP, to learn the router's MAC address.  
_Pause and think:_ In a day in the life of a web request, in which order are DHCP, ARP, DNS, TCP and HTTP used? → DHCP, ARP, DNS, TCP, HTTP.
