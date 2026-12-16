# Computer Networks, chapter 4: Network Layer: Data Plane

## Forwarding and routing: data plane and control plane  (network_layer_overview, section 4.1)

**1. What the network layer does** _(course_slide Chapter_4_V7 #4)_  
Bullets: Host to host · Segments into datagrams · IP in every host and router

The network layer transports segments from the sending host to the receiving host. On the sending side it encapsulates segments into datagrams, and on the receiving side it delivers the segments to the transport layer. Unlike the transport layer, network-layer protocols, IP, run in every host and in every router. A router examines the header fields of every IP datagram that passes through it.

**2. A packet crossing the routers** _(course_slide Chapter_4_V7 #5)_  
Bullets: Packet for 161.73.206.11 · Router to router, hop by hop · Ethernet at both ends

The slide's picture follows one packet. A client wants to reach a server at 161.73.206.11. Its IP layer puts the data in a packet addressed to 161.73.206.11 and hands it to the Ethernet interface. The packet then crosses a mesh of routers; each one reads only the destination address and passes the packet one hop closer, until the last router hands it to the server's Ethernet. The link on the slide plays this as an animation.

**3. Forwarding and routing** _(course_slide Chapter_4_V7 #6)_  
Bullets: Forwarding: input to output · Routing: source to destination · A trip: interchange vs plan

The network layer has two key functions. Forwarding moves packets from a router's input to the appropriate router output. Routing determines the route taken by packets from the source to the destination, with routing algorithms. The slide's analogy is taking a trip: forwarding is the process of getting through a single interchange, and routing is the process of planning the trip from the source to the destination.

**4. Data plane and control plane** _(course_slide Chapter_4_V7 #7)_  
Bullets: Data plane: local, per router · Control plane: network-wide · Traditional vs SDN

The data plane is a local, per-router function: it decides how a datagram arriving on a router input port is forwarded to a router output port, using values in the arriving packet header. The control plane is network-wide logic: it decides how a datagram is routed among routers along the end-end path from the source host to the destination host. There are two control-plane approaches: traditional routing algorithms, implemented in the routers, and software-defined networking, SDN, implemented in remote servers.

**5. Approach 1: a per-router control plane** _(course_slide Chapter_4_V7 #8)_  
Bullets: Routing in each router · Traditional routing, such as RIP · Fills the local forwarding table

In the first approach, the routing algorithm runs as a component inside each and every router, and the components talk to each other in the control plane. This is called traditional routing; for example, RIP running on one router exchanges routes with RIP on the others. Each router's routing algorithm then fills in its own forwarding table, which the data plane uses on the values in each arriving packet header, such as 0111 on the slide.

**6. Per-router versus centralized control** _(course_slide Chapter_4_V7 #9)_  
Bullets: Traditional: routing in every router · SDN: remote controller, local agents

In the second approach, a logically centralized control plane, a distinct and typically remote controller interacts with local control agents, CAs, in the routers. This is SDN. Either way, the data plane in each router forwards using the values in the packet header.

**7. Summary: the network layer** _(none)_  
Bullets: 

The network layer moves datagrams from host to host, with IP running in every host and router. Forwarding is each router's local data plane job; routing is the network-wide control plane job, done by routing algorithms in every router or by a remote SDN controller.

_Predict (before scene 3):_ In the network layer's trip analogy, is getting through one interchange forwarding or routing? → Forwarding.  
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

**1. Inside a real router** _(course_slide Chapter_4_V7 #14)_  
Bullets: CPU, RAM, boot ROM · Flash: the OS; NVRAM: the configuration · LAN, WAN, console, aux ports

Open up a real router, such as the Cisco 2503 on the slide, and you find an ordinary computer board. It has a CPU, RAM, a boot ROM, flash memory that holds the operating system, and NVRAM that keeps the configuration. Around them are the ports: Ethernet LAN ports, serial WAN ports, a BRI port for ISDN, and the console and auxiliary ports used to configure it.

**2. A router is a computer** _(course_slide Chapter_4_V7 #15)_  
Bullets: Interfaces: physical connectors · One network per interface · Ethernet, serial, DSL, fiber

The slide looks at the router's hardware from outside. A router interface is a physical connector that enables a router to send or receive packets. Each interface connects to a separate network, and consists of a socket or jack found on the outside of the router. Types of router interfaces include Ethernet, FastEthernet, serial, DSL, ISDN and fiber.

**3. Configuring a router** _(course_slide Chapter_4_V7 #16)_  
Bullets: en, config t · Bad mask /30 for 192.168.4.2 · Loopback 0: 3.3.3.3 · router rip, version 2

Configuration happens at a command line. In the slide's PuTTY session, the user enters privileged mode with en, then configuration mode with config t. On interface serial 0, the router answers the first address with Bad mask /30, the message it gives when an address is not a usable host for its mask, and then accepts 192.168.4.5 with mask 255.255.255.252, a host of the subnet 192.168.4.4/30. A loopback 0 interface gets 3.3.3.3 with mask 255.255.255.255. Finally router rip, version 2, and the network commands for 192.168.4.0 and 3.3.3.3 start the RIP routing protocol on those networks.

**4. Router architecture overview** _(course_slide Chapter_4_V7 #17)_  
Bullets: Input ports, switching fabric, output ports · Data plane: hardware, nanoseconds · Routing processor: software, milliseconds

A generic router has input ports and output ports, both interfaces, joined by a high-speed switching fabric: this is the forwarding data plane, in hardware, operating in a nanosecond time frame. Above them, the routing processor runs routing and management: the control plane, in software, operating in a millisecond time frame, for example with RIP.

**5. One datagram through the router** _(anim_explainer:router_architecture ['3', '1', '3'])_  
Bullets: Lookup at the input port · Fabric: input 1 to output 3 · Output queue, then the link

The animation follows one datagram. The routing processor computes the forwarding table. A datagram arrives at input port 1, which looks up its destination in the forwarding table and finds output port 3. The switching fabric moves the datagram from input port 1 to output port 3. There it waits in the output queue, where a full queue drops packets, until it is sent onto the next link.

**6. Input port functions** _(course_slide Chapter_4_V7 #18)_  
Bullets: Line termination: bits · Link layer: frame · Lookup: match plus action · At line speed

An input port does three jobs. Line termination is the physical layer: bit-level reception. The link layer protocol, such as Ethernet, receives the frame. Then comes decentralized switching: using header field values, the port looks up the output port in the forwarding table kept in input port memory, which is match plus action. The goal is to complete input port processing at line speed. Queuing may occur if datagrams arrive faster than the forwarding rate into the switch fabric.

**7. Two ways to forward** _(course_slide Chapter_4_V7 #19)_  
Bullets: Destination-based: only the destination IP · Generalized: any header fields

Switching can be done in two ways. Destination-based forwarding, the traditional way, forwards based only on the destination IP address. Generalized forwarding forwards based on any set of header field values.

**8. Summary: router architecture** _(none)_  
Bullets: 

A router has input ports, a switching fabric and output ports in its hardware data plane, and a routing processor in its software control plane. Each input port terminates the line, runs the link layer, and looks up the output port at line speed, by destination or by any header fields.

_Predict (before scene 5):_ Inside the router, where is the datagram's output port looked up: at the input port or at the output port? → At the input port, in its copy of the forwarding table.  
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

**3. Round robin** _(course_slide Chapter_4_V7 #33)_  
Bullets: Multiple classes · One packet per class, in turn

Round robin, RR, scheduling has multiple classes too. It cyclically scans the class queues, sending one complete packet from each class, if one is available. The slide asks for a real world example: a bank teller who serves one customer from each queue in turn, so no queue waits forever.

**4. Weighted fair queuing** _(course_slide Chapter_4_V7 #34)_  
Bullets: Generalized round robin · Service by weight Wi

Weighted fair queuing, WFQ, is a generalized round robin: each class gets a weighted amount of service in each cycle, according to its weight, Wi. A class with twice the weight gets twice the share of the link.

**5. WFQ in a wireless link** _(course_slide Chapter_4_V7 #35)_  
Bullets: Classes: low, high, voice · Weights 20, 30, 50 · Voice gets half; low never starved

The slide shows WFQ in a real product, the QoS scheduler of a wireless access point and subscriber module. Packets are sorted into three classes: low priority, high priority and voice. The weights are Low 20, High 30 and Voice 50, so voice packets get half of the wireless link, while low priority traffic still gets its 20 percent and is never starved. The same mechanism works on the uplink and the downlink.

**6. Five packets, four policies** _(anim_explainer:packet_scheduling)_  
Bullets: FIFO: 1 2 3 4 5 · Priority: 1 3 4 2 5 · RR: 1 2 3 5 4 · WFQ: 1 3 2 4 5

The figure shows the same five arrivals, from two classes, sent with each policy. FIFO sends them in the order they arrived: 1, 2, 3, 4, 5. Priority scheduling sends class A first: 1, 3, 4, 2, 5. Round robin takes one packet from each class in turn: 1, 2, 3, 5, 4. Weighted fair queueing gives class A twice the share of class B, so the WFQ order is 1, 3, 2, 4, 5.

**7. Summary: packet scheduling** _(none)_  
Bullets: 

A scheduler picks the next packet to send. FIFO goes by arrival, priority by class, round robin takes classes in turn, and WFQ gives each class a share by weight. When the queue is full, tail drop, priority or random discard decides who is lost.

_Predict (before scene 6):_ Class A has priority over class B. In what order does priority scheduling send the five packets? → 1, 3, 4, 2, 5.  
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
Bullets: Lease, renew, reuse · Mobile users

The goal of DHCP is to allow a host to dynamically obtain its IP address from a network server when it joins the network. The host can renew its lease on an address in use. Addresses are reused, because a host only holds an address while it is connected. DHCP also supports mobile users who want to join a network.

**3. The client-server scenario** _(course_slide Chapter_4_V7 #53)_  
Bullets: Three /24 subnets · Arriving client needs an address · Discovery, offer, request, acknowledge

In the slide's scenario, a router joins three subnets, 223.1.1.0/24, 223.1.2.0/24 and 223.1.3.0/24, and a DHCP server sits on one of them. An arriving DHCP client needs an address in this network. Over time it exchanges four messages with the server: discovery, offer, request and acknowledge.

**4. The four messages** _(anim_message_exchange:dhcp)_  
Bullets: Discover, offer · Request, ACK · All broadcast

The animation plays the exchange. The client broadcasts a discover: is there a DHCP server out there? The server offers an address it can use. The client broadcasts a request for that address, and the server confirms it with an ACK. Every message is a broadcast, because the client has no address of its own yet.

**5. The messages in detail** _(course_slide Chapter_4_V7 #54)_  
Bullets: Discover: 0.0.0.0:68 to 255.255.255.255:67 · Offer: yiaddr 223.1.2.4, 3600 secs · Request and ACK: ID 655

The slide fills in the fields. The discover goes from source 0.0.0.0, port 68, to the broadcast address 255.255.255.255, port 67, with yiaddr 0.0.0.0 and transaction ID 654. The server, 223.1.2.5, answers from port 67 with an offer: yiaddr 223.1.2.4, an address you can use, for a lifetime of 3600 seconds, with the same transaction ID. The request, with transaction ID 655, says OK, I'll take that IP address, and the ACK confirms yiaddr 223.1.2.4 for 3600 seconds. The transaction ID ties each reply to its question.

**6. The DHCP message format** _(course_slide Chapter_4_V7 #55)_  
Bullets: Op code, hardware type, hops · Transaction ID, seconds, flags · ciaddr, yiaddr, siaddr, giaddr · chaddr, names, options

Every DHCP message has the same format. It starts with the operation code, the hardware type, the hardware address length and the hops. Then come the transaction identifier, the seconds and the flags. Four address fields follow: the client IP address, ciaddr, the your IP address, yiaddr, which carries the offered address, the server IP address, siaddr, and the gateway IP address, giaddr. Then the client hardware address, chaddr, the server name, the boot file name, and the options. The hardware type works as in ARP: Ethernet, IEEE 802 networks, Frame Relay, ATM and others.

**7. More than an IP address** _(course_slide Chapter_4_V7 #56)_  
Bullets: First-hop router · DNS server · Network mask

DHCP can return more than just the allocated IP address on the subnet. It also returns the address of the first-hop router for the client, the name and IP address of the DNS server, and the network mask, which shows the network versus the host portion of the address.

**8. DHCP down and up the stack** _(course_slide Chapter_4_V7 #57)_  
Bullets: DHCP in UDP in IP in Ethernet · Broadcast FFFFFFFFFFFF · The server unwraps it layer by layer

A connecting laptop needs its IP address, the address of its first-hop router, and the address of a DNS server. Its DHCP request is encapsulated in UDP, encapsulated in IP, encapsulated in an Ethernet frame. The frame is broadcast on the LAN, with destination FFFFFFFFFFFF, and received at the router running the DHCP server. There, Ethernet is demultiplexed to IP, IP to UDP, and UDP to DHCP.

**9. The ACK comes back** _(course_slide Chapter_4_V7 #58)_  
Bullets: ACK: address, router, DNS · Encapsulated and forwarded · Demuxed up at the client

The answer retraces the path. The ACK carries everything the laptop asked for; at the router it is wrapped in UDP, IP and Ethernet, sent across the LAN, and unwrapped layer by layer at the client, up to DHCP. From then on the client can use its address, its router and its DNS server.

**10. The offer, field by field** _(course_slide Chapter_4_V7 #59)_  
Bullets: Ethernet: broadcast, from m2 · IP: 1.1.1.254 to 255.255.255.255 · UDP 67 to 68 · yiaddr 1.1.1.10, router 1.1.1.1, 1 hour

This slide opens up a DHCP offer. The Ethernet header goes to the broadcast MAC address FF:FF:FF:FF:FF:FF from the server's MAC address, m2. The IP header goes from the server, 1.1.1.254, to 255.255.255.255, and the protocol is 17, UDP. The UDP ports are 67, bootps, and 68, bootpc. Inside, your IP address is 1.1.1.10, the subnet mask 255.255.255.0, the router 1.1.1.1, the DNS servers 10.1.1.1 and 10.1.1.2, and the lease time 3,600 seconds, 1 hour.

**11. A real capture: request and ACK** _(course_slide Chapter_4_V7 #60)_  
Bullets: Request: host nomad, wants 192.168.1.101 · Same transaction ID · ACK: mask, router 192.168.1.1, DNS

The Wireshark capture from a home LAN shows the same fields in real traffic. The request, a Boot Request, comes from a laptop named nomad, with client MAC address 00:16:d3:23:68:8a; it asks for its old address, 192.168.1.101, and lists the parameters it wants: subnet mask, router, domain name and domain name server. The ACK, a Boot Reply with the same transaction ID, 0x6b3a11b7, gives subnet mask 255.255.255.0, router 192.168.1.1, and the two DNS servers 68.87.71.226 and 68.87.73.242.

**12. All four in a capture** _(course_slide Chapter_4_V7 #61)_  
Bullets: Discover, Offer, Request, ACK · Server 192.168.1.200 · Your IP 192.168.1.158, 6 hours

Filtered with bootp, this capture shows all four messages. The discover and the request come from 0.0.0.0; the offer and the ACK come from the server, 192.168.1.200; all four go to 255.255.255.255. The ACK gives the client 192.168.1.158 for a lease time of 6 hours, with subnet mask 255.255.255.0, the domain name classdemo.local, and 192.168.1.1 as both router and DNS server.

**13. When the server says NAK** _(course_slide Chapter_4_V7 #62)_  
Bullets: Request for the old address: NAK · Start over: discover, offer, request, ACK · Lease 1 day

This wireless capture starts differently. The laptop first sends a request for its old address, and the server, 192.168.2.1, answers with a DHCP NAK: that address is not valid on this network. So the client starts over with a new transaction: discover, offer, request and ACK. The ACK gives a lease time of 1 day, the domain mshome.net, and 192.168.2.1 as router and DNS server.

**14. Summary: DHCP** _(none)_  
Bullets: 

DHCP gives a joining host its IP address with a lease, in four messages: discover, offer, request and ack, sent by broadcast because the client has no address yet. It also hands out the first-hop router, the DNS server and the network mask.

_Predict (before scene 4):_ A DHCP client has no IP address yet. Which source address do you think its discover message uses? → 0.0.0.0, sent to the broadcast address 255.255.255.255.  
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

## Subnetting examples and exercises  (subnet_examples, section 4.3.3)

**1. Eight subnets from one /24** _(course_slide Chapter_4_V7 #68)_  
Bullets: Borrow 3 bits: 2^3 = 8 subnets · /27: 2^5 - 2 = 30 hosts · 192.168.20.0/27 to 192.168.20.224/27

The first example cuts 192.168.20.0/24 into smaller subnets. It borrows 3 bits from the host portion for the subnet portion, so 2 to the 3 gives 8 subnets, each a /27, and 5 host bits remain: 2 to the 5 minus 2, which is 30 host addresses per subnet. The subnets are 192.168.20.0/27, 192.168.20.32/27, 192.168.20.64/27, and so on up to 192.168.20.224/27. On the slide, the first four serve building LANs A, B, C and D, the next ones the site to site WANs, and the last one is unused and available.

**2. Prefix length: networks versus hosts** _(course_slide Chapter_4_V7 #69)_  
Bullets: /17: 2 networks, 32766 hosts · /20: 16 networks, 4094 hosts · /24: 256 networks, 254 hosts · /26: 1024 networks, 62 hosts

The table shows the tradeoff inside a /16 network of 65536 addresses. Each extra prefix bit doubles the number of networks and halves the hosts. A /17 gives 2 networks of 32766 usable hosts, with mask 255.255.128.0. A /20 gives 16 networks of 4094 hosts, mask 255.255.240.0. A /24 gives 256 networks of 254 hosts. A /26 gives 1024 networks of 62 hosts, mask 255.255.255.192. So more subnets always means fewer addresses in each one.

**3. Borrowing bits, step by step** _(course_slide Chapter_4_V7 #70)_  
Bullets: Borrow 2 bits: 4 subnets · Mask 255.255.255.192 (/26) · .0, .64, .128, .192

Here 192.168.1.0/24, with mask 255.255.255.0, borrows two bits to provide four subnets. The mask becomes 255.255.255.192, a /26: a 1 in the mask means that position is part of the network address. The four subnets are 192.168.1.0, 192.168.1.64, 192.168.1.128 and 192.168.1.192, each /26. In the slide's router drawing, three of them are used, and one is unused in this example. More subnets are available, but fewer addresses are available per subnet.

**4. Exercise: use the increment** _(course_slide Chapter_4_V7 #71)_  
Bullets: Increment 64 · Net-1: .64 to .127 · Net-3: .192 to .255 · 64 addresses, 62 usable

This exercise finds the network ranges of 192.168.100.0 split into four. The increment is 64, because the lowest network bit, converted back to decimal, is 64. So Net-0 runs from 192.168.100.0 to the broadcast address 192.168.100.63; Net-1 from 192.168.100.64 to 192.168.100.127; Net-2 from 192.168.100.128 to 192.168.100.191; and Net-3 from 192.168.100.192 to 192.168.100.255. Each has 64 addresses, and since the first and the last address of each subnetwork are not usable, exactly 62 usable hosts per network.

**5. Net-1 in bits** _(explainer:ip_address ['192.168.100.64/26'])_  
Bullets: Mask 255.255.255.192 · Network 192.168.100.64 · Broadcast 192.168.100.127 · 62 hosts

The figure checks Net-1 bit by bit. With mask 255.255.255.192, a /26, the last 6 bits are the host part. Setting them all to 0 gives the network address, 192.168.100.64; setting them all to 1 gives the broadcast address, 192.168.100.127. The host range is every address in between. That leaves 2 to the 6 minus 2, 62 usable hosts, just as the increment method found.

**6. Exercise: four subnets of 100 hosts** _(course_slide Chapter_4_V7 #72)_  
Bullets: 128.42.0.0/21 into 4 · At least 100 hosts each · 128.42.0.0/24 to 128.42.3.0/24

The last exercise subnets 128.42.0.0/21 into 4 equally large subnets, which can hold at least 100 hosts each. The slide's answer uses /24 subnets: 128.42.0.0/24, 128.42.1.0/24, 128.42.2.0/24 and 128.42.3.0/24. Each /24 holds well over 100 hosts, so the requirement is met.

**7. Other answers to the same exercise** _(none)_  
Bullets: /24: uses half of the /21 · /23: the whole /21, 510 hosts · /25: smallest that fits, 126 hosts

The /24 answer uses only half of the /21: a /21 holds eight /24 blocks, and 128.42.4.0 to 128.42.7.255 are left over. To split the whole /21 into four equal parts, borrow 2 bits and use /23 subnets, with 510 usable hosts each. The smallest subnets that still fit 100 hosts are /25s, with 126 usable hosts. All three answers meet the requirement; they differ in how many addresses they keep for later.

**8. A subnet calculator's output** _(course_slide Chapter_4_V7 #98)_  
Bullets: /20: 4094 hosts · Split into /23: 8 subnets · 510 hosts each, 4080 in all

The last slide shows what a subnet calculator prints for the ISP block 200.23.16.0/20. The netmask is 255.255.240.0, the broadcast address 200.23.31.255, the first host 200.23.16.1, the last host 200.23.31.254, and 4094 hosts per net. Split with netmask 255.255.254.0, a /23, it gives 8 subnets, from 200.23.16.0/23, 200.23.18.0/23 and 200.23.20.0/23 up to 200.23.30.0/23, each with 510 hosts, 4080 hosts in all.

**9. Summary: subnetting examples** _(none)_  
Bullets: 

Borrowing n host bits makes 2 to the n subnets, each with 2 to the remaining host bits minus 2 usable hosts. The increment, the value of the lowest network bit, gives each subnet's network address, and the address before the next network is its broadcast address.

_Predict (before scene 4):_ 192.168.100.0/24 is split into four equal subnets. Where do you think the second one starts? → At 192.168.100.64: the increment is 64.  
_Pause and think:_ Borrowing 3 bits from a /24: how many subnets, and how many hosts in each? → 2^3 = 8 subnets of 2^5 - 2 = 30 hosts.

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

**4. The four steps on the slide** _(course_slide Chapter_4_V7 #77)_  
Bullets: 1: 10.0.0.1:3345 sends · 2: rewritten to 138.76.29.7:5001 · 3: reply arrives · 4: back to 10.0.0.1:3345

The slide numbers the steps. One: host 10.0.0.1 sends a datagram from port 3345 to 128.119.40.186, port 80. Two: the NAT router changes the source from 10.0.0.1, 3345 to 138.76.29.7, 5001, and updates its table. Three: the reply arrives with destination 138.76.29.7, 5001. Four: the NAT router changes the destination back to 10.0.0.1, 3345.

**5. NAT in action** _(anim_explainer:nat ['10.0.0.1:3345', '138.76.29.7:5001', '128.119.40.186:80'])_  
Bullets: Out: 10.0.0.1:3345 becomes 138.76.29.7:5001 · Table entry · In: back to 10.0.0.1:3345

The animation shows the home network on the left, the NAT router in the middle, and the server on the right. The NAT router keeps the translation table. The entry pairs the WAN side, 138.76.29.7 with port 5001, with the LAN side, 10.0.0.1 with port 3345. On the way back, the router finds the reply's port 5001 in that entry, and that is how it knows which inside host the reply belongs to.

**6. NAT is controversial** _(course_slide Chapter_4_V7 #78)_  
Bullets: 16-bit ports: 60,000 connections · Routers should stop at layer 3 · IPv6, end-to-end, traversal

With a 16-bit port-number field, a NAT can handle 60,000 simultaneous connections with a single LAN-side address. But NAT is controversial. Routers should only process up to layer 3. The address shortage should be solved by IPv6. NAT violates the end-to-end argument, so app designers, for example of P2P applications, must take NAT into account. And there is NAT traversal: what if a client wants to connect to a server behind a NAT?

**7. Summary: NAT** _(none)_  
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

**5. Logical and physical view** _(course_slide Chapter_4_V7 #85)_  
Bullets: Logical: IPv6 routers, one tunnel · Physical: IPv4 routers in between

The slide draws a tunnel twice. In the logical view, four IPv6 routers seem to be linked directly, with an IPv4 tunnel between the middle two. In the physical view, that tunnel is really a path through IPv4 routers that know nothing about IPv6.

**6. The headers in the tunnel** _(course_slide Chapter_4_V7 #86)_  
Bullets: A to B: IPv6, A to F · B to E: IPv6 inside IPv4, B to E · E to F: IPv6 again

Now the headers. From A to B, and again from E to F, the datagram is plain IPv6: source A, destination F, flow X, and the data. From B to C, and on to E, it is IPv6 inside IPv4: an outer header with source B and destination E wraps the unchanged IPv6 datagram. The IPv6 source and destination, A and F, never change; only the outer IPv4 header is added and removed.

**7. A tunnel, step by step** _(anim_explainer:ipv6_tunneling)_  
Bullets: C and D: plain IPv4 · Never look inside

The animation sends one datagram through the tunnel, the IPv4 stretch between B and E. There it wears an extra IPv4 header, from B to E. Watch the routers C and D: they read only that IPv4 header and never look inside, so they need no IPv6 at all.

**8. IPv6 adoption** _(course_slide Chapter_4_V7 #83)_  
Bullets: Google: 39-43% (2023) · 20 years and counting

Adoption has been slow. As of March 2023, Google's statistics show IPv6 availability for around 39 to 43 percent of its global users. In 2015, NIST counted one third of all US government domains as IPv6 capable. The deployment has taken a long time, 20 years and counting. Compare this with the application-level changes of the same 20 years: the WWW, Facebook, streaming media and Skype.

**9. Summary: IPv6** _(none)_  
Bullets: 

IPv6 answers the shortage of 32-bit addresses with 128-bit ones, and simplifies the header to a fixed 40 bytes without a checksum or fragmentation. Because routers cannot all change at once, IPv6 datagrams cross IPv4 regions inside tunnels, and adoption is still growing.

_Predict (before scene 7):_ In the IPv6 tunnel, do the IPv4 routers C and D look inside the IPv6 datagram? → No: they forward an ordinary IPv4 datagram.  
_Pause and think:_ How long is an IPv6 address, and how long is the IPv6 header? → 128 bits; a fixed 40-byte header.

## Generalized forwarding and OpenFlow  (generalized_forwarding, section 4.4)

**1. Generalized forwarding and SDN** _(course_slide Chapter_4_V7 #89)_  
Bullets: Flow table in each router · From a central controller · Match, counters, actions

In generalized forwarding, each router contains a flow table that is computed and distributed by a logically centralized routing controller. Each entry of the flow table has headers to match, counters, and actions, applied to the values in the arriving packet's header.

**2. The OpenFlow abstraction** _(course_slide Chapter_4_V7 #90)_  
Bullets: Pattern: match header fields · Actions: drop, forward, modify, to controller · Priority, counters

OpenFlow 1.0, from 2009, is a standard for forwarding packets. A flow is defined by header fields, such as IP addresses, MAC addresses and port numbers. Generalized forwarding uses simple packet-handling rules. The pattern matches values in the packet header fields. The actions, for a matched packet, are to drop it, forward it, modify it, or send it to the controller. A priority disambiguates overlapping patterns, and counters keep the number of bytes and packets.

**3. Rules with wildcards** _(course_slide Chapter_4_V7 #91)_  
Bullets: 1: 1.2.*.* to 3.4.5.*: drop · 2: to 3.4.*.*: forward(2) · 3: from 10.1.2.3: controller

The slide's three rules use wildcards, written as stars. Rule 1: source 1.2.*.*, destination 3.4.5.*: drop. Rule 2: any source, destination 3.4.*.*: forward on port 2. Rule 3: source 10.1.2.3, any destination: send to the controller. A packet from 1.2.0.1 to 3.4.5.6 matches both rule 1 and rule 2, and this is where the priority decides: the higher-priority rule 1 drops it.

**4. A flow table in a real switch** _(course_slide Chapter_4_V7 #92)_  
Bullets: MAC src 10:20: port 1 · IP dst 5.6.7.8: port 2 · TCP dport 25: drop · Counts per rule

High-performance SDN switches use OpenFlow 1.3, and their flow table works like an instruction set. In the slide's table, traffic with MAC source 10:20 goes to port 1, counted 250 times; IP destination 5.6.7.8 goes to port 2, counted 300 times; TCP destination port 25, email, is dropped, 892 times; IP source 192.* is handled locally, 120 times; and other traffic goes to the controller, 11 times. The count column is the counter of each rule.

**5. OpenFlow 1.0 flow table entries** _(course_slide Chapter_4_V7 #93)_  
Bullets: Rule: link, network, transport fields · Action: forward, controller, drop, normal, modify · Stats: packet and byte counters

Each OpenFlow 1.0 entry has three parts. The rule matches header fields from three layers: the switch port, the VLAN ID and the MAC source, destination and type from the link layer; the IP source, destination and protocol from the network layer; and the TCP source and destination ports from the transport layer. The action is one of five: forward the packet to ports, encapsulate and forward it to the controller, drop it, send it to the normal processing pipeline, or modify fields. The stats are packet and byte counters.

**6. Examples of entries** _(course_slide Chapter_4_V7 #94)_  
Bullets: IP dst 51.6.0.8: port 6 · TCP dport 22: drop · IP src 128.119.1.1: drop

The examples fill in one field each, and the rest are wildcards. Destination-based forwarding: IP datagrams destined to 51.6.0.8 are forwarded to router output port 6. A firewall: all datagrams destined to TCP port 22 are dropped. Another firewall rule: all datagrams sent by host 128.119.1.1 are dropped.

**7. A layer 2 entry** _(course_slide Chapter_4_V7 #95)_  
Bullets: MAC dst 22:A7:23:11:E1:02 · Action: port3 · Caption's port 6 is a slip

A switch-like entry matches only the MAC destination: layer 2 frames to 22:A7:23:11:E1:02 go out on port 3. The slide's caption says output port 6, but the table's action is port3; port 6 belongs to the IP example before it.

**8. Rules that make different devices** _(explainer:flow_table)_  
Bullets: Dest IP: router · TCP port 22: firewall · Dest MAC: switch

The figure stacks those four rules in one flow table. One device holding all of them does destination forwarding, firewall filtering and MAC forwarding at once: its job is set only by its rules.

**9. One abstraction, many devices** _(course_slide Chapter_4_V7 #96)_  
Bullets: Router: prefix, forward · Switch: MAC, forward or flood · Firewall: permit or deny · NAT: rewrite

Match plus action unifies different kinds of devices in one. A router matches the longest destination IP prefix and forwards out a link. A switch matches the destination MAC address and forwards or floods. A firewall matches IP addresses and TCP or UDP port numbers and permits or denies. A NAT matches an IP address and port and rewrites the address and port.

**10. An OpenFlow network** _(course_slide Chapter_4_V7 #97)_  
Bullets: s3: 10.3.*.* to 10.2.*.* · s1: forward(4) · s2: to h3 or h4

In the slide's example, datagrams from hosts h5 and h6 should be sent to h3 or h4, via s1 and from there to s2. Switch s3 matches IP source 10.3.*.* and IP destination 10.2.*.*, and forwards to port 3. Switch s1 matches ingress port 1 with source 10.3.*.* and destination 10.2.*.*, and forwards to port 4. Switch s2 matches ingress port 2 and destination 10.2.0.3, and forwards to port 3; destination 10.2.0.4 goes to port 4.

**11. Summary: generalized forwarding** _(none)_  
Bullets: 

Generalized forwarding replaces destination-only lookups with flow tables of match plus action rules, installed by a central controller. With OpenFlow, one kind of device does the jobs of routers, switches, firewalls and NATs, depending only on its rules.

_Predict (before scene 6):_ An OpenFlow flow table rule matches TCP destination port 22 with the action drop. Which device does that rule act like? → It blocks SSH, as a firewall does.  
_Pause and think:_ Which four actions can an OpenFlow rule apply to a matched packet? → Drop, forward, modify, or send it to the controller.
