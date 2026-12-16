# Computer Networks, chapter 4: Network Layer: Data Plane

## Forwarding and routing: data plane and control plane  (network_layer_overview, section 4.1)

**1. What the network layer does** _(course_slide Chapter_4_V7 #4)_  
Bullets: Host to host · Segments into datagrams · IP in every host and router

The network layer transports segments from the sending host to the receiving host. On the sending side it encapsulates segments into datagrams, and on the receiving side it delivers the segments to the transport layer. Unlike the transport layer, network-layer protocols, IP, run in every host and in every router. A router examines the header fields of every IP datagram that passes through it.

**2. Forwarding and routing** _(course_slide Chapter_4_V7 #6)_  
Bullets: Forwarding: input to output · Routing: source to destination · A trip: interchange vs plan

The network layer has two key functions. Forwarding moves packets from a router's input to the appropriate router output. Routing determines the route taken by packets from the source to the destination, with routing algorithms. The slide's analogy is taking a trip: forwarding is the process of getting through a single interchange, and routing is the process of planning the trip from the source to the destination.

**3. Data plane and control plane** _(course_slide Chapter_4_V7 #7)_  
Bullets: Data plane: local, per router · Control plane: network-wide · Traditional vs SDN

The data plane is a local, per-router function: it decides how a datagram arriving on a router input port is forwarded to a router output port, using values in the arriving packet header. The control plane is network-wide logic: it decides how a datagram is routed among routers along the end-end path from the source host to the destination host. There are two control-plane approaches: traditional routing algorithms, implemented in the routers, and software-defined networking, SDN, implemented in remote servers.

**4. Per-router versus centralized control** _(course_slide Chapter_4_V7 #9)_  
Bullets: Traditional: routing in every router · SDN: remote controller, local agents

In the traditional approach, individual routing algorithm components in each and every router interact in the control plane; for example, RIP runs on each router and talks with RIP on the other routers. In the second approach, a logically centralized control plane, a distinct and typically remote controller interacts with local control agents, CAs, in the routers. This is SDN. Either way, the data plane in each router forwards using the values in the packet header.

**5. Summary: the network layer** _(none)_  
Bullets: 

The network layer moves datagrams from host to host, with IP running in every host and router. Forwarding is each router's local data plane job; routing is the network-wide control plane job, done by routing algorithms in every router or by a remote SDN controller.

_Predict (before scene 2):_ In the network layer's trip analogy, is getting through one interchange forwarding or routing? → Forwarding.  
_Pause and think:_ Is the network layer's data plane a local or a network-wide function? → Local: per router.

## Network service model  (network_service_model, section 4.1)

**1. Which service for the channel?** _(course_slide Chapter_4_V7 #10)_  
Bullets: Per datagram: guaranteed delivery, < 40 ms · Per flow: order, bandwidth, jitter

What service model should the channel that transports datagrams from the sender to the receiver offer? For individual datagrams, example services are guaranteed delivery, and guaranteed delivery with less than 40 milliseconds of delay. For a flow of datagrams, example services are in-order delivery, a guaranteed minimum bandwidth, and restrictions on changes in the inter-packet spacing, the jitter.

**2. Service models compared** _(course_slide Chapter_4_V7 #11)_  
Bullets: Internet: best effort, no guarantees · ATM CBR: constant rate · ABR: minimum + feedback

The table compares network architectures. The Internet offers best effort: no bandwidth guarantee, no loss guarantee, no order guarantee, no timing guarantee, and no congestion feedback; congestion is inferred via loss. ATM, Asynchronous Transfer Mode, offers more. ATM CBR gives a constant rate, with guarantees on loss, order and timing. ATM VBR gives a guaranteed rate. ATM ABR gives a guaranteed minimum, keeps order, and gives congestion feedback. ATM UBR gives no guarantees but keeps order.

**3. Why best effort is enough** _(none)_  
Bullets: Simple, widely deployed · Enough bandwidth provisioned · CDNs, congestion control

Why does the Internet succeed with best effort? Its simplicity made it widely deployed. Enough bandwidth is often provisioned, so real-time apps such as voice and video perform well enough most of the time. Replication of services, with content distribution networks close to the clients, helps further, and congestion control of elastic services keeps the network usable.

**4. Summary: network service models** _(none)_  
Bullets: 

A network layer could promise delivery, delay, order, bandwidth or jitter. The Internet promises none: it is best effort, and congestion is inferred from loss. ATM offered guaranteed classes, but the Internet's simple model, with enough bandwidth and CDNs, has been enough.

_Predict (before scene 2):_ Does the Internet network service model guarantee delivery, order or timing? → None of them: it is best effort.  
_Pause and think:_ Which ATM network service model class gives a constant rate? → ATM CBR, constant bit rate.

## Router architecture and input ports  (router_architecture, section 4.2)

**1. A router is a computer** _(course_slide Chapter_4_V7 #15)_  
Bullets: Interfaces: physical connectors · One network per interface · Ethernet, serial, DSL, fiber

A router is a computer specialized in forwarding. A router interface is a physical connector that enables a router to send or receive packets. Each interface connects to a separate network, and consists of a socket or jack found on the outside of the router. Types of router interfaces include Ethernet, FastEthernet, serial, DSL, ISDN and fiber.

**2. Router architecture overview** _(course_slide Chapter_4_V7 #17)_  
Bullets: Input ports, switching fabric, output ports · Data plane: hardware, nanoseconds · Routing processor: software, milliseconds

A generic router has input ports and output ports, both interfaces, joined by a high-speed switching fabric: this is the forwarding data plane, in hardware, operating in a nanosecond time frame. Above them, the routing processor runs routing and management: the control plane, in software, operating in a millisecond time frame, for example with RIP.

**3. One datagram through the router** _(anim_explainer:router_architecture ['3', '1', '3'])_  
Bullets: Lookup at the input port · Fabric: input 1 to output 3 · Output queue, then the link

The animation follows one datagram. The routing processor computes the forwarding table. A datagram arrives at input port 1, which looks up its destination in the forwarding table and finds output port 3. The switching fabric moves the datagram from input port 1 to output port 3. There it waits in the output queue, where a full queue drops packets, until it is sent onto the next link.

**4. Input port functions** _(course_slide Chapter_4_V7 #18)_  
Bullets: Line termination: bits · Link layer: frame · Lookup: match plus action · At line speed

An input port does three jobs. Line termination is the physical layer: bit-level reception. The link layer protocol, such as Ethernet, receives the frame. Then comes decentralized switching: using header field values, the port looks up the output port in the forwarding table kept in input port memory, which is match plus action. The goal is to complete input port processing at line speed. Queuing may occur if datagrams arrive faster than the forwarding rate into the switch fabric.

**5. Two ways to forward** _(course_slide Chapter_4_V7 #19)_  
Bullets: Destination-based: only the destination IP · Generalized: any header fields

Switching can be done in two ways. Destination-based forwarding, the traditional way, forwards based only on the destination IP address. Generalized forwarding forwards based on any set of header field values.

**6. Summary: router architecture** _(none)_  
Bullets: 

A router has input ports, a switching fabric and output ports in its hardware data plane, and a routing processor in its software control plane. Each input port terminates the line, runs the link layer, and looks up the output port at line speed, by destination or by any header fields.

_Predict (before scene 3):_ Inside the router, where is the datagram's output port looked up: at the input port or at the output port? → At the input port, in its copy of the forwarding table.  
_Pause and think:_ Which part of the router architecture runs in software, in milliseconds? → The routing processor: the control plane.

## Longest prefix matching  (longest_prefix_matching, section 4.2)

**1. Destination-based forwarding** _(course_slide Chapter_4_V7 #20)_  
Bullets: Address ranges to links · Otherwise: link 3

With destination-based forwarding, the router's forwarding table maps ranges of destination addresses to link interfaces. On the slide, addresses 200.23.16.0 through 200.23.23.255 go to link 0, 200.23.24.0 through 200.23.24.255 go to link 1, 200.23.25.0 through 200.23.31.255 go to link 2, and otherwise to link 3. But what happens if the ranges don't divide up so nicely?

**2. Longest prefix matching** _(course_slide Chapter_4_V7 #21)_  
Bullets: Use the longest matching prefix · Stars: bits that don't matter

The rule is longest prefix matching: when looking for the forwarding table entry for a given destination address, use the longest address prefix that matches the destination address. In the slide's table, the prefixes are written in binary, with stars for the bits that don't matter. Prefix 11001000 00010111 00010 goes to link 0, prefix 11001000 00010111 00011000 goes to link 1, and prefix 11001000 00010111 00011 goes to link 2.

**3. Longest prefix match: two lookups** _(anim_explainer:longest_prefix_match)_  
Bullets: 200.23.24.170: /24 and /21 match · Longest: /24, link 1 · 200.23.22.161: link 0

Take the slide's second example, 200.23.24.170. Its first 21 bits are different from the entry for link 0, so that entry does not match. Its first 24 bits are the same as the entry 200.23.24.0/24 for link 1, so that matches. Its first 21 bits are also the same as the entry for link 2, which matches too, as does the default. Three entries match, and the longest is the /24, so the datagram goes to link 1. The first example, 200.23.22.161, matches only the entry for link 0, besides the default, so it goes to link 0.

**4. TCAMs** _(course_slide Chapter_4_V7 #22)_  
Bullets: TCAM: one clock cycle · Any table size · ~1M entries

Longest prefix matching is often performed using ternary content addressable memories, TCAMs. Content addressable means: present an address to the TCAM, and it retrieves the address in one clock cycle, regardless of the table size. A Cisco Catalyst can hold up to about 1 million routing table entries in TCAM.

**5. Summary: longest prefix matching** _(none)_  
Bullets: 

A forwarding table lists prefixes, not single addresses. When several prefixes match a destination, the router uses the longest one, here the /24 for 200.23.24.170, and fast routers find it in one clock cycle with TCAMs.

_Predict (before scene 3):_ 200.23.24.170 matches both a /21 and a /24 entry of the forwarding table. Which link does longest prefix matching pick? → Link 1, the entry with the /24 prefix.  
_Pause and think:_ In longest prefix matching, which entry wins when several prefixes match the destination? → The one with the longest prefix.

## Switching fabrics  (switching_fabrics, section 4.2)

**1. Switching fabrics** _(course_slide Chapter_4_V7 #23)_  
Bullets: Input buffer to output buffer · Switching rate: N x line rate · Memory, bus, crossbar

The switching fabric transfers a packet from the input buffer to the appropriate output buffer. The switching rate is the rate at which packets can be transferred from inputs to outputs, often measured as a multiple of the input and output line rate: with N inputs, a switching rate of N times the line rate is desirable. There are three types of switching fabrics: memory, bus, and crossbar.

**2. Switching via memory** _(course_slide Chapter_4_V7 #24)_  
Bullets: CPU-controlled · Copied to memory · 2 bus crossings per datagram

The first generation routers were traditional computers, with switching under the direct control of the CPU. Each datagram is copied into the system's memory, then out to the output port. The speed is limited by the memory bandwidth, with 2 bus crossings per datagram.

**3. Switching via a bus** _(course_slide Chapter_4_V7 #25)_  
Bullets: Shared bus · Bus contention · 32 Gbps: enough for enterprise

In switching via a bus, a datagram goes from the input port memory to the output port memory over a shared bus. Bus contention limits the switching speed to the bus bandwidth: only one datagram can cross at a time. A 32 Gbps bus, as in the Cisco 5600, is sufficient speed for access and enterprise routers.

**4. Switching via an interconnection network** _(course_slide Chapter_4_V7 #26)_  
Bullets: Crossbar, banyan · Fixed-length cells · 60 Gbps

Interconnection networks, such as crossbars and banyan networks, first developed to connect processors in a multiprocessor, overcome the bus bandwidth limitations. An advanced design fragments a datagram into fixed length cells, and switches the cells through the fabric. The Cisco 12000 switches 60 Gbps through its interconnection network.

**5. The three fabrics side by side** _(explainer:switching_fabrics)_  
Bullets: Memory: twice across the bus · Bus: one at a time · Crossbar: in parallel

The figure puts the three side by side. In switching via memory, the datagram is copied into the routing processor's memory and out again, so it crosses the bus twice. In switching via a bus, the input port sends it straight to the output port, but only one datagram can use the bus at a time. Via a crossbar, each input has its own line to each output, so datagrams going to different output ports cross at the same time: the crossbar is the fastest.

**6. Summary: switching fabrics** _(none)_  
Bullets: 

A switching fabric moves packets from input ports to output ports. Memory switching is limited by two bus crossings, bus switching by one shared bus, and interconnection networks such as the crossbar switch many datagrams at once, at tens of gigabits per second.

_Predict (before scene 5):_ Which switching fabric can move two datagrams to different output ports at the same time? → The crossbar.  
_Pause and think:_ Why is switching via memory slow? → Each datagram crosses the system bus twice, so the memory bandwidth limits it.

## Input and output port queueing  (router_queueing, section 4.2)

**1. Input port queuing** _(course_slide Chapter_4_V7 #27)_  
Bullets: Fabric slower than inputs: queue · Overflow: loss · HOL blocking

If the switch fabric is slower than the input ports combined, queueing may occur at the input queues, with queueing delay, and loss when an input buffer overflows. Head-of-the-Line blocking, HOL, is when a queued datagram at the front of a queue prevents others in the queue from moving forward. On the slide, two red datagrams want the same output port, and only one red datagram can be transferred. One packet time later, the green packet experiences HOL blocking: its own output is free, but it waits behind the blocked red packet.

**2. HOL blocking, step by step** _(anim_explainer:hol_blocking)_  
Bullets: Front datagram blocked · The one behind waits too

The animation shows the input port queues in front of the switching fabric. The fabric can take only one datagram to each output port at a time, so one datagram is blocked. That blocked datagram, at the front of its queue, holds up the one behind it, even though the one behind is going to an output port that nobody is using.

**3. Output ports** _(course_slide Chapter_4_V7 #28)_  
Bullets: Buffer when fabric is faster than the link · Loss: no buffers · Scheduling, neutrality

At the output port, buffering is required when datagrams arrive from the fabric faster than the link's transmission rate. Datagrams can be lost due to congestion and a lack of buffers. A scheduling discipline chooses among the queued datagrams for transmission. Priority scheduling decides who gets the best performance, which raises the question of network neutrality.

**4. Output port queueing** _(course_slide Chapter_4_V7 #29)_  
Bullets: Arrivals exceed line speed · Delay and loss

When the arrival rate through the switch exceeds the output line speed, packets buffer at the output port. On the slide, at time t, more packets go from the inputs to one output than it can send, and one packet time later they are still queued. The result is queueing delay and loss due to output port buffer overflow.

**5. How much buffering?** _(course_slide Chapter_4_V7 #30)_  
Bullets: RTT x C · 10 Gbps x 0.250 s = 2.5 Gbit · With N flows: RTT x C / sqrt(N)

How much buffering does an output port need? The RFC 3439 rule of thumb: the average buffering equals the typical RTT, say 250 milliseconds, times the link capacity C. For a C = 10 Gbps link, the buffer size B is 10 gigabits per second times 0.250 seconds, which is 2.5 gigabits of buffer. A more recent recommendation says that with N TCP flows, the buffering needed is RTT times C divided by the square root of N.

**6. Summary: router queueing** _(none)_  
Bullets: 

Queues form at the input ports when the fabric is too slow, where HOL blocking can hold back datagrams, and at the output ports when arrivals exceed the line speed. Full buffers mean loss; the rule of thumb sizes the buffer at RTT times the link capacity.

_Predict (before scene 5):_ Using the router queueing rule of thumb, how much buffer does a 10 Gbps link need with an RTT of 250 ms? → 10 Gbps x 0.25 s = 2.5 Gbit.  
_Pause and think:_ What is Head-of-the-Line blocking in router queueing? → A datagram at the front of an input queue holds up the datagrams behind it.

## Packet scheduling  (packet_scheduling, section 4.2)

**1. FIFO scheduling and discard policies** _(course_slide Chapter_4_V7 #31)_  
Bullets: FIFO: order of arrival · Tail drop · Priority drop · Random drop

Scheduling means choosing the next packet to send on a link. FIFO, first in first out, scheduling sends packets in the order of their arrival to the queue. If a packet arrives to a full queue, a discard policy decides which packet to discard. With tail drop, the arriving packet is dropped. With priority, packets are dropped or removed on a priority basis. With random, a packet is dropped or removed at random.

**2. Priority scheduling** _(course_slide Chapter_4_V7 #32)_  
Bullets: Highest priority first · Classes from header info · VoIP high, email low

Priority scheduling sends the highest priority queued packet. Arriving packets are classified into multiple classes with different priorities. The class may depend on marking or other header information, such as the IP source or destination addresses and the port numbers. The slide's real world example: VoIP packets get high priority, and SMTP email gets low priority.

**3. Round robin and WFQ** _(course_slide Chapter_4_V7 #34)_  
Bullets: RR: one packet per class in turn · WFQ: by weight Wi

Round robin, RR, scheduling has multiple classes too. It cyclically scans the class queues, sending one complete packet from each class, if one is available. Weighted fair queuing, WFQ, is a generalized round robin: each class gets a weighted amount of service in each cycle, according to its weight, Wi.

**4. Five packets, four policies** _(anim_explainer:packet_scheduling)_  
Bullets: FIFO: 1 2 3 4 5 · Priority: 1 3 4 2 5 · RR: 1 2 3 5 4 · WFQ: 1 3 2 4 5

The figure shows the same five arrivals, from two classes, sent with each policy. FIFO sends them in the order they arrived: 1, 2, 3, 4, 5. Priority scheduling sends class A first: 1, 3, 4, 2, 5. Round robin takes one packet from each class in turn: 1, 2, 3, 5, 4. Weighted fair queueing gives class A twice the share of class B, so the WFQ order is 1, 3, 2, 4, 5.

**5. Summary: packet scheduling** _(none)_  
Bullets: 

A scheduler picks the next packet to send. FIFO goes by arrival, priority by class, round robin takes classes in turn, and WFQ gives each class a share by weight. When the queue is full, tail drop, priority or random discard decides who is lost.

_Predict (before scene 4):_ Class A has priority over class B. In what order does priority scheduling send the five packets? → 1, 3, 4, 2, 5.  
_Pause and think:_ How does weighted fair queuing generalize round robin scheduling? → Each class gets service in each cycle in proportion to its weight.

## IPv4 datagram format  (ipv4_datagram, section 4.3)

**1. The Internet network layer** _(course_slide Chapter_4_V7 #38)_  
Bullets: IP: addressing, datagram format · Routing: RIP, OSPF, BGP · ICMP: errors, signaling

The Internet network layer, in hosts and routers, has three parts. The IP protocol gives the addressing conventions, the datagram format, and the packet handling conventions. Routing protocols, RIP, OSPF and BGP, do path selection and fill the forwarding table. And the ICMP protocol does error reporting and router signaling.

**2. The IP datagram format** _(course_slide Chapter_4_V7 #39)_  
Bullets: Version, header length, type, length · Identifier, flags, offset · TTL, protocol, checksum · 32-bit source and destination

The IP datagram header is 32 bits wide. The first row has the IP protocol version number, the header length, counted in 32-bit words, the type of service, and the total datagram length in bytes. The next row is for fragmentation and reassembly: a 16-bit identifier, flags, and the fragment offset. Then come the time to live, which is the maximum number of remaining hops, decremented at each router; the upper layer protocol, such as TCP, 6, or UDP, 17; and the header checksum. Then the 32-bit source IP address, the 32-bit destination IP address, options, such as a timestamp or record route, and the data.

**3. How much overhead?** _(course_slide Chapter_4_V7 #39)_  
Bullets: 20 bytes of TCP header · 20 bytes of IP header · 40 bytes + app overhead

How much overhead does a datagram carry? A TCP segment has a 20-byte header, and the IP datagram adds 20 more bytes of header, so 40 bytes of headers come before the application data, plus whatever the application layer adds.

**4. Summary: the IPv4 datagram** _(none)_  
Bullets: 

The IPv4 header carries the version, lengths, fragmentation fields, a time to live that each router decrements, the upper layer protocol number, a checksum, and the 32-bit source and destination addresses. With TCP, 40 bytes of headers ride on every datagram.

_Predict (before scene 2):_ What happens to the IPv4 time to live field at each router? → The time to live is decremented by one.  
_Pause and think:_ Which number does the IP datagram's upper layer protocol field hold for TCP, and for UDP? → 6 for TCP, 17 for UDP.

## IP fragmentation and reassembly  (ip_fragmentation, section 4.3)

**1. MTU and fragmentation** _(course_slide Chapter_4_V7 #40)_  
Bullets: MTU: largest frame · One datagram: several fragments · Reassembled at the destination

Network links have an MTU, a maximum transfer size: the largest possible link-level frame. Different link types have different MTUs. So a large IP datagram may be divided, or fragmented, within the network: one datagram becomes several datagrams. They are reassembled only at the final destination, and IP header bits are used to identify and order the related fragments.

**2. MTUs of common links** _(course_slide Chapter_4_V7 #41)_  
Bullets: Ethernet: 1500 B · WiFi: 2312 B

For example, the MTU of Ethernet is 1500 bytes, and the MTU of WiFi, 802.11, is 2312 bytes. A datagram that fits on a WiFi link may have to be fragmented on an Ethernet link.

**3. The slide's example** _(course_slide Chapter_4_V7 #42)_  
Bullets: 4000 = 20 header + 3980 data · 1480 data bytes each · Offsets 0, 185, 370

The slide's example is a 4000-byte datagram: a 20-byte header plus 3980 bytes of data, on a link with an MTU of 1500 bytes. Each fragment can carry 1480 bytes in its data field. The first fragment has length 1500, offset 0, and the fragflag set. The second has length 1500 and offset 1480 divided by 8, which is 185. The third carries the remaining 3980 minus 2960, which is 1020 bytes, so its length is 1040, its offset is 2960 divided by 8, which is 370, and its fragflag is 0.

**4. Worked example: 4000 bytes over MTU 1500** _(anim_explainer:ip_fragmentation ['4000', '1500', '20', '777'])_  
Bullets: 1480 data bytes per fragment · 3 fragments, ID 777 · Last: offset 370, flag 0

Now any datagram. A 4000-byte datagram has 3980 data bytes after its 20-byte header. With an MTU of 1500, a fragment can carry at most 1500 minus 20 data bytes, rounded down to a multiple of 8: 1480 bytes, because the offset counts in units of 8 bytes. So the datagram becomes 3 fragments, all with ID 777. The offset of each fragment is its data byte position divided by 8: the second starts at offset 185. The last one has length 1040, offset 370, and fragflag 0, which marks it as the last.

**5. Summary: IP fragmentation** _(none)_  
Bullets: 

When a datagram is larger than a link's MTU, IP splits it into fragments with the same ID. Each carries a multiple of 8 data bytes, its offset in units of 8 bytes, and a flag that is 0 only on the last one. The destination reassembles them.

_Predict (before scene 4):_ A 4000-byte datagram crosses a link with an MTU of 1500. How many IP fragments do you expect? → 3 fragments.  
_Pause and think:_ Why is the IP fragmentation offset written in units of 8 bytes? → The offset field counts 8-byte units, so every fragment's data is a multiple of 8 bytes.

## DHCP  (dhcp, section 4.3)

**1. How a host gets an IP address** _(course_slide Chapter_4_V7 #51)_  
Bullets: Hard-coded by the admin · DHCP: dynamic, plug-and-play

How does a host get an IP address? There are two ways. It can be hard-coded by the system admin in a file; on Windows through the control panel, and on UNIX in /etc/rc.config. Or it can use DHCP, the Dynamic Host Configuration Protocol, to dynamically get an address from a server: plug-and-play.

**2. DHCP's goal** _(course_slide Chapter_4_V7 #52)_  
Bullets: Lease, renew, reuse · Mobile users · Discover, offer, request, ack

The goal of DHCP is to allow a host to dynamically obtain its IP address from a network server when it joins the network. The host can renew its lease on an address in use. Addresses are reused, because a host only holds an address while it is connected. DHCP also supports mobile users who want to join a network. It works in four messages: the host broadcasts a DHCP discover message; the DHCP server responds with a DHCP offer; the host requests an IP address with a DHCP request; and the server sends the address with a DHCP ack.

**3. The four messages** _(anim_message_exchange:dhcp)_  
Bullets: Discover: 0.0.0.0 to broadcast · Offer: yiaddr 223.1.2.4 · Request, ACK

Here is the exchange from the slide's scenario. The arriving client sends a DHCP discover from source 0.0.0.0, port 68, to the broadcast address 255.255.255.255, port 67: is there a DHCP server out there? The server, 223.1.2.5, broadcasts a DHCP offer: yiaddr 223.1.2.4, an IP address you can use, with transaction ID 654 and a lifetime of 3600 seconds. The client broadcasts a DHCP request: OK, I'll take that IP address. And the server confirms it with a DHCP ACK.

**4. More than an IP address** _(course_slide Chapter_4_V7 #56)_  
Bullets: First-hop router · DNS server · Network mask

DHCP can return more than just the allocated IP address on the subnet. It also returns the address of the first-hop router for the client, the name and IP address of the DNS server, and the network mask, which shows the network versus the host portion of the address.

**5. DHCP down and up the stack** _(course_slide Chapter_4_V7 #57)_  
Bullets: DHCP in UDP in IP in Ethernet · Broadcast FFFFFFFFFFFF · The server unwraps it layer by layer

A connecting laptop needs its IP address, the address of its first-hop router, and the address of a DNS server. Its DHCP request is encapsulated in UDP, encapsulated in IP, encapsulated in an Ethernet frame. The frame is broadcast on the LAN, with destination FFFFFFFFFFFF, and received at the router running the DHCP server. There, Ethernet is demultiplexed to IP, IP to UDP, and UDP to DHCP. The server's DHCP ACK travels back the same way, and the client then knows its IP address, the DNS server and its first-hop router.

**6. Summary: DHCP** _(none)_  
Bullets: 

DHCP gives a joining host its IP address with a lease, in four messages: discover, offer, request and ack, sent by broadcast because the client has no address yet. It also hands out the first-hop router, the DNS server and the network mask.

_Predict (before scene 3):_ A DHCP client has no IP address yet. Which source address do you think its discover message uses? → 0.0.0.0, sent to the broadcast address 255.255.255.255.  
_Pause and think:_ Besides the IP address, what else does DHCP give the client? → The first-hop router's address, the DNS server's name and address, and the network mask.

## Getting addresses: ISPs, ICANN and more specific routes  (address_allocation, section 4.3)

**1. How a network gets its addresses** _(course_slide Chapter_4_V7 #64)_  
Bullets: ISP block: 200.23.16.0/20 · 8 blocks of /23 · 3 bits: 2^3 = 8

How does a network get the subnet part of its IP addresses? It gets an allocated portion of its provider ISP's address space. On the slide, the ISP's block is 200.23.16.0/20. The ISP divides it into 8 blocks of /23 for 8 organizations: Organization 0 gets 200.23.16.0/23, Organization 1 gets 200.23.18.0/23, Organization 2 gets 200.23.20.0/23, and so on up to Organization 7, with 200.23.30.0/23. Why 3 bits? Going from /20 to /23 uses 3 more bits, and 2 to the 3 is 8 organizations.

**2. Route aggregation** _(course_slide Chapter_4_V7 #65)_  
Bullets: One route for 8 organizations · Fly-By-Night: 200.23.16.0/20 · ISPs-R-Us: 199.31.0.0/16

Hierarchical addressing allows efficient advertisement of routing information. The ISP Fly-By-Night-ISP tells the Internet: send me anything with addresses beginning 200.23.16.0/20. One advertisement covers all eight organizations. Another ISP, ISPs-R-Us, advertises send me anything with addresses beginning 199.31.0.0/16. This is route aggregation.

**3. More specific routes** _(course_slide Chapter_4_V7 #66)_  
Bullets: Organization 1 moves · ISPs-R-Us adds 200.23.18.0/23 · Longest prefix wins

Now Organization 1 moves to ISPs-R-Us, keeping its addresses. ISPs-R-Us now advertises 199.31.0.0/16 or 200.23.18.0/23. Fly-By-Night still advertises 200.23.16.0/20, which also covers 200.23.18.0/23. Routers use longest prefix matching, so datagrams to Organization 1 follow the more specific /23 route to ISPs-R-Us.

**4. Where ISPs get their addresses** _(course_slide Chapter_4_V7 #67)_  
Bullets: ICANN allocates addresses · Manages DNS, domain names

And how does an ISP get its block of addresses? From ICANN, the Internet Corporation for Assigned Names and Numbers. ICANN allocates addresses, manages DNS, assigns domain names, and resolves disputes.

**5. Summary: address allocation** _(none)_  
Bullets: 

Organizations get blocks from their ISP's address space, and ISPs get theirs from ICANN. Hierarchical blocks let an ISP advertise one aggregated route for all its customers, and a customer that moves is reached through a more specific route, thanks to longest prefix matching.

_Predict (before scene 3):_ The ISP owns 200.23.16.0/20 and gives /23 blocks to organizations. How many routes does it need to advertise to the Internet for them? → One: 200.23.16.0/20 covers all eight (route aggregation).  
_Pause and think:_ An ISP's /20 block is split into /23 blocks by address allocation. How many organizations get a block? → 2^3 = 8.

## NAT: network address translation  (nat, section 4.3)

**1. A home network with one address** _(course_slide Chapter_4_V7 #74)_  
Bullets: Inside: 10.0.0/24 · Outside: one address 138.76.29.7 · Different source ports

NAT, network address translation, lets a local network, such as a home network, use one address for the outside world. Inside, the devices use addresses from 10.0.0/24, such as 10.0.0.1, 10.0.0.2 and 10.0.0.3, and datagrams within the network use these addresses as usual. But all datagrams leaving the local network have the same single source NAT IP address, 138.76.29.7, with different source port numbers.

**2. Why NAT** _(course_slide Chapter_4_V7 #75)_  
Bullets: One address from the ISP · Change inside addresses freely · Change ISP freely · Not visible outside

The motivation is that the local network uses just one IP address for the outside world. A range of addresses is not needed from the ISP, just one for all devices. The addresses of the devices in the local network can change without notifying the outside world. The network can change ISP without changing the devices' addresses. And devices inside the local network are not explicitly addressable or visible from the outside world, which is a security plus.

**3. What a NAT router does** _(course_slide Chapter_4_V7 #76)_  
Bullets: Outgoing: rewrite source · Remember the pair in the table · Incoming: rewrite destination

A NAT router must do three things. For outgoing datagrams, it replaces the source IP address and port number of every datagram with the NAT IP address and a new port number; remote clients and servers will respond using that pair as the destination. It remembers, in the NAT translation table, every pair of source address and port to NAT address and new port. For incoming datagrams, it replaces the NAT address and new port in the destination fields with the matching source IP address and port number stored in the table.

**4. NAT in action** _(anim_explainer:nat ['10.0.0.1:3345', '138.76.29.7:5001', '128.119.40.186:80'])_  
Bullets: Out: 10.0.0.1:3345 becomes 138.76.29.7:5001 · Table entry · In: back to 10.0.0.1:3345

In the home network, host 10.0.0.1 sends a datagram from port 3345 to the server 128.119.40.186, port 80. The NAT router changes the source to its public address, 138.76.29.7, with a new port, 5001, and writes the pair in its NAT translation table: 138.76.29.7, 5001 on the WAN side for 10.0.0.1, 3345 on the LAN side. The reply comes back to 138.76.29.7, port 5001. The router looks up port 5001 in the table and changes the destination back to 10.0.0.1, port 3345.

**5. NAT is controversial** _(course_slide Chapter_4_V7 #78)_  
Bullets: 16-bit ports: 60,000 connections · Routers should stop at layer 3 · IPv6, end-to-end, traversal

With a 16-bit port-number field, a NAT can handle 60,000 simultaneous connections with a single LAN-side address. But NAT is controversial. Routers should only process up to layer 3. The address shortage should be solved by IPv6. NAT violates the end-to-end argument, so app designers, for example of P2P applications, must take NAT into account. And there is NAT traversal: what if a client wants to connect to a server behind a NAT?

**6. Summary: NAT** _(none)_  
Bullets: 

NAT hides a whole local network behind one public address. The NAT router rewrites the source address and port of outgoing datagrams, remembers each pair in its translation table, and rewrites the destination of replies. It saves addresses, but breaks the end-to-end model.

_Predict (before scene 4):_ Host 10.0.0.1 sends from port 3345 through the NAT router. Which source address and port does the server see? → 138.76.29.7, port 5001.  
_Pause and think:_ Where does the NAT router remember which inside host a reply belongs to? → In its NAT translation table, by the new port number.

## IPv6 and tunneling  (ipv6, section 4.3)

**1. Why IPv6** _(course_slide Chapter_4_V7 #80)_  
Bullets: 32-bit space running out · Faster processing, QoS · Fixed 40-byte header, no fragmentation

The initial motivation for IPv6 was that the 32-bit IPv4 address space would soon be completely allocated. There was additional motivation too: a header format that helps speed up processing and forwarding, and header changes that facilitate quality of service. The IPv6 datagram has a fixed-length 40-byte header, and no fragmentation is allowed in the network.

**2. The IPv6 datagram format** _(course_slide Chapter_4_V7 #81)_  
Bullets: Priority, flow label · Next header, hop limit · 128-bit addresses

The IPv6 header has the version, the priority, which identifies priority among datagrams in a flow, and the flow label, which identifies datagrams in the same flow; the concept of a flow is not well defined. Then the payload length, the next header, which identifies the upper layer protocol for the data, and the hop limit. The source and destination addresses are 128 bits each: 340 trillion trillion trillion unique IP addresses.

**3. Other changes from IPv4** _(course_slide Chapter_4_V7 #82)_  
Bullets: No checksum · Options outside the header · ICMPv6: Packet Too Big

Other changes from IPv4: the checksum is removed entirely, to reduce the processing time at each hop. Options are allowed, but outside the header, indicated by the Next Header field. And ICMPv6 is a new version of ICMP, with additional message types, such as Packet Too Big, and multicast group management functions.

**4. Tunneling** _(course_slide Chapter_4_V7 #84)_  
Bullets: No flag day · IPv6 inside IPv4

Not all routers can be upgraded at the same time: there are no flag days. So how will the network operate with mixed IPv4 and IPv6 routers? With tunneling: the IPv6 datagram is carried as the payload of an IPv4 datagram among the IPv4 routers.

**5. A tunnel, step by step** _(anim_explainer:ipv6_tunneling)_  
Bullets: A to B: IPv6 · B to E: IPv6 inside IPv4 · E to F: IPv6

In the figure, A and B, and E and F, speak IPv6, while the routers C and D in the middle speak only IPv4. A sends an IPv6 datagram, from A to F, to B. B puts the whole IPv6 datagram inside an IPv4 datagram, behind an IPv4 header from B to E: this is the tunnel. C and D forward it as an ordinary IPv4 datagram and never look inside. E takes the IPv6 datagram out and sends it on to F.

**6. IPv6 adoption** _(course_slide Chapter_4_V7 #83)_  
Bullets: Google: 39-43% (2023) · 20 years and counting

Adoption has been slow. As of March 2023, Google's statistics show IPv6 availability for around 39 to 43 percent of its global users. In 2015, NIST counted one third of all US government domains as IPv6 capable. The deployment has taken a long time, 20 years and counting. Compare this with the application-level changes of the same 20 years: the WWW, Facebook, streaming media and Skype.

**7. Summary: IPv6** _(none)_  
Bullets: 

IPv6 answers the shortage of 32-bit addresses with 128-bit ones, and simplifies the header to a fixed 40 bytes without a checksum or fragmentation. Because routers cannot all change at once, IPv6 datagrams cross IPv4 regions inside tunnels, and adoption is still growing.

_Predict (before scene 5):_ In the IPv6 tunnel, do the IPv4 routers C and D look inside the IPv6 datagram? → No: they forward an ordinary IPv4 datagram.  
_Pause and think:_ How long is an IPv6 address, and how long is the IPv6 header? → 128 bits; a fixed 40-byte header.

## Generalized forwarding and OpenFlow  (generalized_forwarding, section 4.4)

**1. Generalized forwarding and SDN** _(course_slide Chapter_4_V7 #89)_  
Bullets: Flow table in each router · From a central controller · Match, counters, actions

In generalized forwarding, each router contains a flow table that is computed and distributed by a logically centralized routing controller. Each entry of the flow table has headers to match, counters, and actions, applied to the values in the arriving packet's header.

**2. The OpenFlow abstraction** _(course_slide Chapter_4_V7 #90)_  
Bullets: Pattern: match header fields · Actions: drop, forward, modify, to controller · Priority, counters

OpenFlow 1.0, from 2009, is a standard for forwarding packets. A flow is defined by header fields, such as IP addresses, MAC addresses and port numbers. Generalized forwarding uses simple packet-handling rules. The pattern matches values in the packet header fields. The actions, for a matched packet, are to drop it, forward it, modify it, or send it to the controller. A priority disambiguates overlapping patterns, and counters keep the number of bytes and packets.

**3. Rules that make different devices** _(explainer:flow_table)_  
Bullets: Dest IP: router · TCP port 22: firewall · Dest MAC: switch

The figure lists four rules. Rule 1 matches destination IP 51.6.0.8 and forwards to port 6: destination-based forwarding. Rule 2 matches TCP destination port 22 and drops it, so SSH is blocked. Rule 3 matches source IP 128.119.1.1 and drops it, so that host is blocked. Rule 4 matches destination MAC 22:A7:23:11:E1:02 and forwards to port 3: forwarding by MAC address.

**4. One abstraction, many devices** _(course_slide Chapter_4_V7 #96)_  
Bullets: Router: prefix, forward · Switch: MAC, forward or flood · Firewall: permit or deny · NAT: rewrite

Match plus action unifies different kinds of devices in one. A router matches the longest destination IP prefix and forwards out a link. A switch matches the destination MAC address and forwards or floods. A firewall matches IP addresses and TCP or UDP port numbers and permits or denies. A NAT matches an IP address and port and rewrites the address and port.

**5. An OpenFlow network** _(course_slide Chapter_4_V7 #97)_  
Bullets: s3: 10.3.*.* to 10.2.*.* · s1: forward(4) · s2: to h3 or h4

In the slide's example, datagrams from hosts h5 and h6 should be sent to h3 or h4, via s1 and from there to s2. Switch s3 matches IP source 10.3.*.* and IP destination 10.2.*.*, and forwards to port 3. Switch s1 matches ingress port 1 with source 10.3.*.* and destination 10.2.*.*, and forwards to port 4. Switch s2 matches ingress port 2 and destination 10.2.0.3, and forwards to port 3; destination 10.2.0.4 goes to port 4.

**6. Summary: generalized forwarding** _(none)_  
Bullets: 

Generalized forwarding replaces destination-only lookups with flow tables of match plus action rules, installed by a central controller. With OpenFlow, one kind of device does the jobs of routers, switches, firewalls and NATs, depending only on its rules.

_Predict (before scene 3):_ An OpenFlow flow table rule matches TCP destination port 22 with the action drop. Which device does that rule act like? → It blocks SSH, as a firewall does.  
_Pause and think:_ Which four actions can an OpenFlow rule apply to a matched packet? → Drop, forward, modify, or send it to the controller.
