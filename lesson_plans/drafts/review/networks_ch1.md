# Computer Networks, chapter 1: Introduction

## What is the Internet  (what_is_the_internet, section 1.1)

**1. Two views of the Internet** _(none)_  
Bullets: Nuts and bolts: its parts · Service view: what it gives apps

What is the Internet? The course answers this question in two ways. The first view looks at its parts, the nuts and bolts that make the Internet. The second view looks at what the Internet does for us: the services it gives to applications. Both views describe the same network.

**2. The nuts and bolts view** _(course_slide Chapter_1_V7 #6)_  
Bullets: End systems run network apps · Links: fiber, copper, radio, satellite · Routers and switches forward packets

In the nuts and bolts view, the Internet is billions of connected computing devices: laptops, smartphones, servers and PCs. The course calls these devices hosts, or end systems, and they run the network apps. The end systems are joined by communication links made of fiber, copper, radio or satellite. A link sends bits at a transmission rate, also called its bandwidth. Between the links, routers and switches forward packets, the chunks of data, toward their destination.

**3. A network of networks** _(course_slide Chapter_1_V7 #7)_  
Bullets: Interconnected ISPs · Protocols: TCP, IP, HTTP, 802.11 · Standards: RFC, IETF

Seen from further away, the Internet is a network of networks: interconnected ISPs, the Internet Service Providers, from a home network up to regional and global ISPs. Protocols control how messages are sent and received; TCP, IP, HTTP, Skype and 802.11, the WiFi protocol, are examples. For all these parts to work together, they follow Internet standards: RFCs, Requests for Comments, written by the IETF, the Internet Engineering Task Force.

**4. The service view** _(course_slide Chapter_1_V7 #8)_  
Bullets: Infrastructure that serves apps · A programming interface for apps

In the service view, the Internet is an infrastructure that provides services to applications: the Web, voice over IP, email, games, e-commerce and social networks. The Internet also gives these apps a programming interface. The interface provides hooks that let a sending app program connect to the Internet and hand over its data, and that let the receiving app program get it. It also offers service options, as the next chapters show.

**5. Summary: what the Internet is** _(none)_  
Bullets: 

So the Internet has two faces. In the nuts and bolts view it is end systems, links and packet switches, organized as a network of networks of ISPs, held together by protocols and standards. In the service view it is an infrastructure that serves applications through a programming interface.

_Predict (before scene 2):_ What do you think the Internet is made of? → End systems, communication links and packet switches.  
_Pause and think:_ In the service view, what does the Internet give to applications? → Services, such as the Web and email, and a programming interface to send and receive data.

## What is a protocol  (protocols, section 1.1)

**1. What is a protocol?** _(none)_  
Bullets: All Internet activity follows protocols

Everything that happens on the Internet is governed by protocols. To see what a protocol is, the course starts with something people do every day: asking a stranger for the time. Then it shows the same pattern between two computers.

**2. Human and network protocols** _(course_slide Chapter_1_V7 #9)_  
Bullets: Specific messages, specific actions · Format and order of messages · Actions on send and receive

Humans follow protocols too. Before asking what the time is, we say hi, and we wait for a hi back. Only then do we ask. Specific messages are sent, and specific actions are taken when a message, or another event, arrives. Network protocols work the same way, but between machines instead of humans. So a protocol defines the format and the order of the messages sent and received among network entities, and the actions taken when a message is sent or received.

**3. A protocol in action** _(course_slide Chapter_1_V7 #10)_  
Bullets: Hi, hi, got the time?, 2:00 · TCP connection request, response, GET, file

The slide puts the two side by side. On the left, a person says hi, gets a hi back, asks got the time, and receives the answer, two o'clock. On the right, a computer sends a TCP connection request, and the server answers with a TCP connection response. Then the computer sends a GET request for a web page, and the server answers with the file. In both cases, each message must come in the right order, and each side knows what to do when a message arrives.

**4. Summary: protocols** _(none)_  
Bullets: 

Both sides follow the same agreed rules: which messages exist, in what order they are sent, and what each side does when one is sent or received. All communication on the Internet, from TCP to HTTP, follows such rules.

_Predict (before scene 3):_ When a computer asks a web server for a page, which protocol messages do you think come first? → A TCP connection request and response, then the GET request and the file.  
_Pause and think:_ What three things does a protocol define? → The format of the messages, their order, and the actions taken on sending or receiving them.

## Access networks  (access_networks, section 1.2)

**1. A closer look at network structure** _(course_slide Chapter_1_V7 #12)_  
Bullets: Edge: hosts, clients and servers · Access networks, physical media · Core: interconnected routers

The slide splits the network into three parts. The network edge holds the hosts, clients and servers, with servers often in data centers. The access networks and physical media are the wired and wireless communication links that connect the hosts. The network core is the interconnected routers: a network of networks. This video is about the middle part, the access networks.

**2. Access networks: reaching the edge router** _(course_slide Chapter_1_V7 #13)_  
Bullets: Residential, institutional, mobile · Bandwidth? Shared or dedicated?

Access networks connect end systems to the edge router, the first router on the path to the rest of the Internet. There are residential access networks, institutional access networks of schools and companies, and mobile access networks. For each, keep two questions in mind: what is its bandwidth, in bits per second, and is it shared or dedicated?

**3. DSL: the telephone line** _(course_slide Chapter_1_V7 #14)_  
Bullets: Existing phone line, dedicated · DSLAM: data to Internet, voice to phone net · < 2.5 Mbps up, < 24 Mbps down

Digital subscriber line, DSL, uses the existing telephone line, dedicated to one home, to the central office. Voice and data are transmitted at different frequencies over the same line. At the home, a splitter separates them, and a DSL modem handles the data. At the central office, the DSL access multiplexer, the DSLAM, sends the data to the Internet and the voice to the telephone network. The slide gives rates below 2.5 Mbps upstream and below 24 Mbps downstream.

**4. Cable access** _(none)_  
Bullets: Hybrid fiber coax (HFC) · Cable modem termination system · Shared among homes

Cable access uses the cable television company's network. Fiber and coaxial cable together form a hybrid fiber coax network, HFC, and the cable modem termination system at the cable headend connects the homes to the Internet. Unlike DSL, cable is a shared medium: many homes share the same cable to the headend, so the rate each home gets depends on how many are sending at the same time.

**5. Fiber to the home: the splitter** _(course_slide Chapter_1_V7 #15)_  
Bullets: FTTH: fiber all the way · CO to splitter: the ODN · PLC chip: 1 fiber into 4

A third option, fiber to the home, FTTH, brings optical fiber all the way to the house. The slide shows how one fiber serves several homes: in the optical distribution network, the ODN, a fiber from the central office, the CO, reaches a splitter. Its planar lightwave circuit chip, the PLC, splits the light of the input fiber into 4 output fibers, each ending in an LC connector, which run on to multi-dwelling units and houses.

**6. A splitter box for FTTH** _(course_slide Chapter_1_V7 #16)_  
Bullets: Wall or pole mounted box · 1 fiber into 8, 16, 32 or 64 · Homes share the fiber

In the street, the splitters sit in a distribution terminal box, such as the wall or pole mounted box on the slide. One incoming fiber is split into 8, 16, 32 or 64 fibers, one for each home, so many homes share the fiber back to the central office, as cable homes share their cable.

**7. Access network: home network** _(course_slide Chapter_1_V7 #17)_  
Bullets: Modem: to the headend or central office · Router, firewall, NAT · WiFi access point: 54 Mbps · Wired Ethernet: 1 Gbps

Inside the home, the slide's devices are often combined in a single box. The cable or DSL modem is the home's link to the access ISP. A router with a firewall and NAT connects the home's devices. A wireless access point, here at 54 Mbps, serves laptops and phones, and wired Ethernet, at 1 Gbps, serves the desktop computers.

**8. Enterprise access networks** _(course_slide Chapter_1_V7 #18)_  
Bullets: End systems into an Ethernet switch · Switch to the institutional router · 10 Mbps to 10 Gbps

Companies and universities use enterprise access networks based on Ethernet. End systems connect into an Ethernet switch, the switch connects to the institutional router, and that router links to the ISP. Ethernet rates are 10 Mbps, 100 Mbps, 1 Gbps and 10 Gbps.

**9. Wireless access networks** _(course_slide Chapter_1_V7 #19)_  
Bullets: Base station = access point · WiFi: within a building · Cellular: 10s of km

Wireless access networks are shared. They connect an end system to a router through a base station, also known as an access point. Wireless LANs cover a building, around 100 feet, with WiFi, 802.11b, g and n, at 11, 54 and 450 Mbps. Wide-area wireless access is provided by a cellular operator and reaches 10s of kilometers, with 3G, 4G LTE and 5G.

**10. A host sends packets** _(course_slide Chapter_1_V7 #20)_  
Bullets: Message into packets of L bits · Rate R = link capacity · Transmission delay = L/R

Whatever the access network, the host sends data the same way. It splits the application's message into chunks of L bits each. It transmits each packet into the access network at the transmission rate R, also called the link capacity or the link bandwidth. So the time needed to transmit one packet into the link is L divided by R, the packet transmission delay.

**11. Summary: access networks** _(none)_  
Bullets: 

Access networks connect end systems to the edge router. DSL uses a dedicated telephone line, cable is shared among homes, and fiber reaches the home directly. Enterprises use Ethernet switches, and wireless access goes through a base station. On every access link, a packet of L bits takes L over R seconds to transmit.

_Predict (before scene 4):_ DSL gives each home its own line to the central office. Do you think cable access is shared or dedicated? → Shared: many homes share the cable to the headend.  
_Pause and think:_ How long does it take a host to transmit a packet of L bits into a link of rate R? → L divided by R seconds.

## Physical media  (physical_media, section 1.2)

**1. What a physical medium is** _(none)_  
Bullets: A bit crosses several media · Guided: solid medium · Unguided: atmosphere, space

Bits travel from one end system to another as electromagnetic waves or optical pulses, through a physical medium. A bit may cross many different media on its way: copper, then fiber, then radio. The textbook sorts physical media into two groups. Guided media are solid: the waves follow a twisted pair of copper wires, a coaxial cable or an optical fiber. Unguided media let the waves spread through the air or space, as in wireless LANs and satellite channels.

**2. Twisted pair and coaxial cable** _(none)_  
Bullets: Twisted pair: cheapest, most common · Category 6: up to 10 Gbps · Coax: shared, cable TV

Twisted pair copper wire is the least expensive and the most used guided medium. Two insulated copper wires are twisted together to reduce interference from nearby pairs. Category 6 cable used in local area networks reaches 10 Gbps. Coaxial cable has two concentric copper conductors. It is used in cable television networks, and many end systems can share the same cable, so it is a shared medium.

**3. Optical fiber** _(none)_  
Bullets: Light pulses in glass · Tens to hundreds of Gbps · Low attenuation, no interference

An optical fiber is a thin glass fiber that carries light pulses, each pulse a bit. Fiber supports very high bit rates, up to tens or even hundreds of gigabits per second. Its signals lose very little strength over long distances, and they are immune to electromagnetic interference. That is why fiber is used in long links, such as the overseas links of the Internet backbone.

**4. Radio and satellite channels** _(none)_  
Bullets: Radio: no wire, fading · Geostationary: 36,000 km, 280 ms · Low earth orbit: closer

Terrestrial radio channels need no wire and pass through walls, but their signals suffer path loss, shadow fading and interference. Some cover a few meters, some a local area such as WiFi, and some a wide area such as cellular access. Satellite channels link two ground stations through a satellite. A geostationary satellite stays above the same spot, 36,000 kilometers up, so its signal has a propagation delay of about 280 milliseconds. Low earth orbiting satellites are much closer, and rotate around the Earth.

**5. Summary: physical media** _(none)_  
Bullets: 

Bits travel over guided media, which are twisted pair, coaxial cable and optical fiber, or over unguided media, which are terrestrial radio and satellite channels. Copper is cheap and common, fiber is fast and clean over long distances, and radio frees us from wires at the cost of fading and interference.

_Predict (before scene 4):_ Why do you think long backbone links use optical fiber instead of copper? → Fiber carries very high rates with little loss over long distances and no electromagnetic interference.  
_Pause and think:_ Which physical media are guided, and which are unguided? → Guided: twisted pair, coaxial cable, optical fiber. Unguided: terrestrial radio and satellite.

## Packet switching: store and forward  (packet_switching, section 1.3)

**1. The network core** _(course_slide Chapter_1_V7 #22)_  
Bullets: Mesh of interconnected routers · Messages broken into packets · Full link capacity

The network core is a mesh of interconnected routers. It uses packet switching: hosts break application-layer messages into packets, and the network forwards each packet from one router to the next, across the links on the path from the source to the destination. Each packet is transmitted at the full link capacity.

**2. Store and forward** _(course_slide Chapter_1_V7 #23)_  
Bullets: Whole packet arrives first · One hop: L/R = 7.5/1.5 = 5 sec · Two links: 2L/R

A router uses store and forward: the entire packet must arrive at the router before it can be transmitted on the next link. Transmitting a packet of L bits into a link of R bits per second takes L over R seconds. In the slide's one-hop example, L is 7.5 Mbits and R is 1.5 Mbps, so the transmission delay is 7.5 divided by 1.5, which is 5 seconds. With one router between source and destination, the packet is transmitted twice, so the end-to-end delay is 2L over R, assuming zero propagation delay.

**3. A big file as one chunk** _(course_slide Chapter_1_V7 #24)_  
Bullets: L = 25 Mbits, R = 5 Mbps · 3 links: 3 x 25/5 = 15 sec · Zero propagation assumed · Not possible in practice

The next slide's example sends a big message or file of L equal to 25 Mbits over three links of R equal to 5 Mbps, with two routers between the hosts. Sent as one big chunk, the file takes 25 over 5, which is 5 seconds, on each link, and each router waits for all of it. So the end-to-end delay is 3 times 25 over 5, which is 15 seconds, assuming zero propagation. In practice a file is never sent as one chunk: it is split into packets, and the links then work at the same time.

**4. Worked example: 3 links** _(anim_explainer:end_to_end_delay ['12000', '10000000', '2', '3'])_  
Bullets: L/R = 1.2 ms per link · Each link adds L/R + d · Total: 9.6 ms

Now take one packet of 12000 bits over 3 links of 10 Mbps, with 2 routers between the sender and the receiver, and a propagation delay of 2 milliseconds on each link. On the first link, pushing all 12000 bits out takes L over R, 1.2 milliseconds, and then the last bit travels for 2 milliseconds. Each router waits for the whole packet before it sends it on, so every link adds the same 3.2 milliseconds again. The packet arrives after 3 times 3.2, which is 9.6 milliseconds.

**5. Many packets in a pipeline** _(course_slide Chapter_1_V7 #25)_  
Bullets: L/R = 5000 bits / 5 Mbps = 1 ms · First packet at 3 ms · Total: 3 + 4999 x 1 = 5002 ms

When many packets are sent one after another, the links work at the same time, like a pipeline. In the slide's example, each packet has 5000 bits and every link runs at 5 Mbps, so L over R is 1 millisecond for each packet across any link. The first packet reaches the destination at t equals 3 milliseconds, after three links. After that, a new packet arrives every millisecond. So 5000 packets take 3 plus 4999 times 1 millisecond, which is 5002 milliseconds.

**6. Queueing and loss** _(course_slide Chapter_1_V7 #27)_  
Bullets: Arrival rate > link rate: queue · Full buffer: packets dropped

Packets can also wait. On the slide, two hosts send on 100 Mb per second links into a router whose output link runs at only 1.5 Mb per second. If the arrival rate of bits to a link exceeds its transmission rate for a period of time, packets queue in the router's memory and wait to be transmitted. If that memory, the buffer, fills up, arriving packets are dropped, which means they are lost.

**7. Routing and forwarding** _(course_slide Chapter_1_V7 #28)_  
Bullets: Routing: the path, by algorithms · Forwarding: input to output, by table

Two key functions make the network core work. Routing determines the source to destination route taken by packets, using routing algorithms. Forwarding moves a packet from the router's input to the right output: the router looks up a header value, the destination address, in its local forwarding table, which gives the output link. Routing is a network-wide decision, and forwarding is a local action in each router.

**8. Summary: packet switching** _(none)_  
Bullets: 

Packet switching splits messages into packets that routers store and forward. Each link costs L over R to transmit a packet, plus its propagation delay. When packets arrive faster than a link can send them, they queue, and a full buffer drops them. Routing picks the path, and forwarding sends each packet to the right output.

_Predict (before scene 4):_ A 12000-bit packet crosses 3 links of 10 Mbps with 2 ms of propagation each. How long does the whole trip take? → 3 x (1.2 + 2) = 9.6 ms.  
_Pause and think:_ With store and forward, how long does a packet of L bits take over two links of R bps, with no propagation delay? → 2L/R.

## Circuit switching vs packet switching  (circuit_switching, section 1.3)

**1. An alternative core: circuit switching** _(course_slide Chapter_1_V7 #29)_  
Bullets: Resources reserved for a call · Dedicated, guaranteed · Idle if not used

Circuit switching is the alternative to packet switching. End to end resources are allocated to, and reserved for, a call between the source and the destination. In the slide's diagram, each link has four circuits, and the call gets the second circuit in the top link and the first circuit in the right link. The resources are dedicated, with no sharing, so the performance is circuit-like, which means guaranteed. But a circuit segment sits idle when the call does not use it. Circuit switching is commonly used in traditional telephone networks.

**2. The telephone network** _(course_slide Chapter_1_V7 #31)_  
Bullets: Caller 214-403-2211, called 707-663-2211 · End office, long-distance office, trunk · Area code, exchange code, line number

The telephone network is the classic circuit-switched network. On the slide, a caller in Dallas, Texas, with number 214-403-2211, calls 707-663-2211 in Rohnert Park, California. Thousands of users connect directly to their end office. The call goes from the caller's end office to a long-distance office, over an intercity trunk to the long-distance office of area code 707, then to the called user's end office. The North American Numbering Plan splits each number into an area code, an exchange code and a subscriber line number, and international calls add a country code.

**3. Packet switching allows more users** _(course_slide Chapter_1_V7 #30)_  
Bullets: 1 Mb/s link, 100 kb/s per active user · Circuit: 10 users · Packet: 35 users, P(> 10 active) < 0.0004

Which uses the link better? The slide's example has a 1 Mb per second link, and each user needs 100 kb per second when active. A user is active only 10 percent of the time. With circuit switching, each user reserves 100 kb per second, so the link supports 10 users. With packet switching and 35 users, more than 10 users are active at the same time with a probability of less than 0.0004. So packet switching lets 35 users share the link almost as well as 10 reserved circuits.

**4. Binomial coefficients** _(course_slide Chapter_1_V7 #32)_  
Bullets: C(n, r) = n! / (r! (n - r)!) · C(7, 3) = 35 · Exactly 10 of 35: C(35,10) p^10 (1-p)^25

Where does that small probability come from? From the binomial distribution. The number of ways to choose r users out of n is the binomial coefficient: n factorial over r factorial times n minus r factorial. On the slide, C of 7 and 3 works out to 35: there are 35 ways to pick 3 users out of 7. The chance that exactly 10 of 35 users are active is C of 35 and 10, times p to the 10, times 1 minus p to the 35 minus 10.

**5. Adding up the terms** _(course_slide Chapter_1_V7 #33)_  
Bullets: p = 0.1, 1 - p = 0.9 · P(k > 10) = 1 - P(k <= 10) · Sum of 11 terms = 0.99957 · Answer: 0.00042

The handwritten solution uses the complement. A given user is active with probability p equal to 0.1, so it is idle with probability 0.9. The chance that more than 10 users are active is 1 minus the chance that at most 10 are. That chance is the sum, for k from 0 to 10, of C of 35 and k, times 0.1 to the k, times 0.9 to the 35 minus k. The eleven terms add up to 0.99957, so the answer is 1 minus 0.99957, about 0.00042.

**6. The same sum in a spreadsheet** _(course_slide Chapter_1_V7 #34)_  
Bullets: CDF: F(k; n, p) = P(X <= k) · Sum for k = 0 to 10: 0.999576 · 1 - 0.999576 = 0.000424

The cumulative distribution function gives the same sum: F of k, n and p is the probability that X is at most k. The slide's spreadsheet lists, for N equal to 35 and each k from 0 to 10, the factorials, p to the k, 1 minus p to the N minus k, and the binomial term. The column adds up to 0.999576, so the probability of more than 10 active users is 0.000424.

**7. Where 0.0004 comes from** _(explainer:packet_vs_circuit ['1', '0.1', '35', '0.1'])_  
Bullets: Binomial: k of 35 active · Too many: more than 10 · P = 0.0004

The figure draws the whole distribution. Each bar is the chance that exactly k of the 35 users are active at the same time, when each one is active with probability 0.1. The link is overloaded only when more than 10 users are active, so we add up the red bars to the right of 10. They add up to 0.0004. So with packet switching, the 35 users almost never overload the link.

**8. Packet switching: great, but not free** _(course_slide Chapter_1_V7 #35)_  
Bullets: Great for bursty data · No call setup · Congestion: delay and loss

Packet switching is great for bursty data: resources are shared, and it is simpler, with no call setup. But excessive congestion is possible, which brings packet delay and loss. So protocols are needed for reliable data transfer and congestion control. Giving circuit-like behavior on a packet network, such as bandwidth guarantees for audio and video apps, is still an unsolved problem.

**9. Summary: circuit vs packet switching** _(none)_  
Bullets: 

Circuit switching reserves resources for each call, which guarantees performance but wastes idle circuits. Packet switching shares the link on demand. With bursty users, it serves many more of them, 35 instead of 10 in the example, at the cost of possible delay and loss.

_Predict (before scene 3):_ A 1 Mbps link, users that need 100 kbps when active and are active 10% of the time. How many users can circuit switching support? → 10 users: 1 Mbps / 100 kbps.  
_Pause and think:_ With 35 users each active with probability 0.1, what is the chance that more than 10 are active at once? → About 0.0004.

## Internet structure: a network of networks  (internet_structure, section 1.3)

**1. Connecting the access networks** _(none)_  
Bullets: Access ISPs must be interconnected · Direct links between all would not scale

End systems connect to the Internet through access ISPs. But the access ISPs must also be connected to each other, so that any two hosts can send packets to each other. Connecting each access ISP directly to every other one would not scale. So the Internet grew a structure, a network of networks, driven by economics and national policy.

**2. Global ISPs, IXPs and regional networks** _(course_slide Chapter_1_V7 #37)_  
Bullets: Access nets connect to ISPs · ISPs meet at IXPs or peer · Regional networks in between

Instead, access networks connect to global ISPs, and several competing global ISPs exist. The ISPs must be connected to each other too. They meet at Internet exchange points, IXPs, or peer directly. Regional networks may arise to connect access networks to the ISPs.

**3. Content provider networks** _(course_slide Chapter_1_V7 #38)_  
Bullets: Google, Microsoft, Akamai · Content close to end users

Content provider networks, such as those of Google, Microsoft and Akamai, may run their own network. They do this to bring their services and content close to the end users.

**4. Tier-1 ISPs at the center** _(course_slide Chapter_1_V7 #39)_  
Bullets: Tier-1: Level 3, Sprint, AT&T, NTT · Content provider: private network · Then regional and access ISPs

At the center is a small number of well-connected large networks. These are the tier-1 commercial ISPs, such as Level 3, Sprint, AT and T, and NTT, with national and international coverage. A content provider network, such as Google's, is a private network that connects its data centers to the Internet, often bypassing the tier-1 and regional ISPs. Below these sit the regional ISPs, and below them the access ISPs.

**5. IXPs around the world** _(course_slide Chapter_1_V7 #40)_  
Bullets: TeleGeography World IX Map · IXPs of our region · ISPs meet to exchange traffic

Where are the Internet exchange points? TeleGeography's World IX Map, at internetexchangemap.com, marks every IXP. The slide's map of our own region marks the exchange points of the neighbouring countries, where local and international ISPs meet to exchange traffic instead of carrying it far away.

**6. A tier-1 ISP up close** _(course_slide Chapter_1_V7 #41)_  
Bullets: POP: point of presence · Links to backbone, peers, customers

Inside a tier-1 ISP such as Sprint, routers are grouped in points of presence, POPs, where customer ISPs connect to the provider. From the POPs, links run to and from the backbone, to peering with other ISPs, and to and from customers.

**7. Summary: Internet structure** _(none)_  
Bullets: 

The Internet is a network of networks. Access ISPs connect to regional ISPs, which connect to a few tier-1 ISPs at the center. ISPs meet at IXPs or peer directly, and content providers such as Google run private networks that bring content close to users.

_Predict (before scene 2):_ If every access ISP had a direct link to every other access ISP, would that scale? → No: the number of links would grow with the square of the number of ISPs.  
_Pause and think:_ What is an IXP in the Internet structure? → An Internet exchange point: where ISPs connect to each other in the Internet structure.

## Delay in packet-switched networks  (packet_delay, section 1.4)

**1. How loss and delay occur** _(course_slide Chapter_1_V7 #43)_  
Bullets: Arrival rate > link capacity · Packets wait: delay · No free buffer: loss

Packets queue in router buffers. When the packet arrival rate to a link temporarily exceeds the output link capacity, packets queue and wait for their turn. The packet being transmitted suffers delay, and the packets queueing behind it suffer delay too. If no free buffers are left, arriving packets are dropped, which is loss.

**2. Processing and queueing delay** _(course_slide Chapter_1_V7 #44)_  
Bullets: d_nodal = d_proc + d_queue + d_trans + d_prop · Processing: bit errors, output link · Queueing: depends on congestion

The total nodal delay is the sum of four parts: processing, queueing, transmission and propagation delay. The first is nodal processing: the router checks for bit errors and determines the output link, typically in less than a millisecond. The second is queueing delay: the time waiting at the output link for transmission. It depends on the congestion level of the router.

**3. Transmission and propagation delay** _(course_slide Chapter_1_V7 #45)_  
Bullets: d_trans = L/R · d_prop = d/s · Very different!

The third part is the transmission delay: L over R, where L is the packet length in bits and R the link bandwidth in bits per second. The fourth is the propagation delay: d over s, where d is the length of the physical link and s the propagation speed, about 2 times 10 to the 8 meters per second. The two are very different. Transmission delay is the time to push the bits onto the link. Propagation delay is the time for one bit to travel along the link.

**4. Worked example: the four delays** _(none)_  
Bullets: d_trans = 1 ms · d_prop = 10 ms

Take a packet of 1000 bits on a 1 Mbps link that is 2000 kilometers long, with a propagation speed of 2e8 meters per second. The transmission delay is L over R: 1000 divided by 1000000, which is 1 milliseconds. The propagation delay is d over s: 2000 kilometers divided by the speed, which is 10 milliseconds. So here the bits travel for longer than it takes to push them onto the link.

**5. Multiplexing: sharing resources** _(course_slide Chapter_1_V7 #46)_  
Bullets: Multiplexing = sharing resources · Cost: waiting, buffers, loss · Gain: lower system cost

Why do packets queue at all? Because the links are shared. Multiplexing means sharing resources: it trades off time and space for money. The cost is waiting time, buffer space and packet loss; the gain is money, a lower overall system cost. On the slide, three users each have their own server on the left, while on the right they share one server.

**6. Statistical multiplexing** _(course_slide Chapter_1_V7 #47)_  
Bullets: Average <= service rate <= peak · Service < average: unstable · Gain = peak / service rate · Cost: buffering, delay, loss

Statistical multiplexing reduces the resource requirements by exploiting statistical knowledge of the system: the service rate is set between the average rate and the peak rate. If the service rate is below the average rate, the system becomes unstable, so the first design goal is stability. For a stable multiplexed system, the gain is the peak rate over the service rate, and the cost is buffering, queueing delays and data loss.

**7. Stability of a multiplexed system** _(course_slide Chapter_1_V7 #48)_  
Bullets: Input rate > output rate: unstable · Reserve enough capacity · Or detect overload and adapt

When the average input rate is greater than the average output rate, the system becomes unstable: in the slide's drawing, arriving packets wait in the buffer of the queue faster than the transmitter, the server, can send them, and the queue grows without end. Stability is ensured in two ways: reserve enough capacity so that the average demand is less than the reserved capacity, or dynamically detect overload and adapt either the demand or the capacity.

**8. Traffic intensity** _(course_slide Chapter_1_V7 #49)_  
Bullets: Traffic intensity = La/R · ~0 small, ~1 large, > 1 infinite

How large is the queueing delay? With a the average packet arrival rate in packets per second, the traffic intensity is L times a divided by R. When La over R is close to 0, the average queueing delay is small. When it approaches 1, the average queueing delay becomes large. When it is greater than 1, more work arrives than can be served, and the average delay is infinite.

**9. The performance tradeoff** _(course_slide Chapter_1_V7 #50)_  
Bullets: ~0: small delay, wasteful · -> 1: large delay · > 1: instability · Best: La/R ~ 0.8

So what traffic intensity should a designer aim for? Near 0, the average queueing delay is small, but the design is wasteful: the link is mostly idle. As La over R approaches 1, the delay becomes large, and above 1 the average delay is infinite and the service degrades without bound, which is instability. Statistics suggest that the best tradeoff is when La over R is about 0.8.

**10. Summary: the four delays** _(none)_  
Bullets: 

A packet's nodal delay is the sum of processing, queueing, transmission and propagation delay. Transmission is L over R, propagation is d over s, and queueing depends on the traffic intensity La over R, growing without bound as it passes 1. Shared links make queueing the price of statistical multiplexing, and a traffic intensity of about 0.8 balances delay against cost.

_Predict (before scene 4):_ A 1000-bit packet on a 1 Mbps link 2000 km long: which is larger, the transmission or the propagation delay? → The propagation delay: 10 ms against 1 ms.  
_Pause and think:_ What happens to the average queueing delay when the traffic intensity La/R is greater than 1? → The average queueing delay is infinite: more work arrives than the link can serve.

## Packet loss and traceroute  (loss_and_traceroute, section 1.4)

**1. Measuring real delays** _(course_slide Chapter_1_V7 #51)_  
Bullets: Delay to each router on the path · 3 probes per router · Time from sending to reply

What do real Internet delay and loss look like? The traceroute program measures the delay from the source to each router along the end to end path towards a destination. For every router i on the path, the source sends three packets that will reach router i. Router i returns packets to the sender, and the sender times the interval between transmission and reply. So each router on the path gets three probes.

**2. A traceroute output** _(course_slide Chapter_1_V7 #52)_  
Bullets: One line per router · Three delays per router · * = no response

The slide shows a traceroute from gaia.cs.umass.edu to www.eurecom.fr. For each router on the path, the output gives its number, its name and address, and the three delay measurements. The first router, cs-gw, answers within 1 to 2 milliseconds. Further along the path the delays grow, and the largest jump appears where the path crosses the ocean on a trans-oceanic link. A star in the output means no response: the probe was lost, or the router did not reply.

**3. Packet loss** _(course_slide Chapter_1_V7 #53)_  
Bullets: Buffer has finite capacity · Full buffer: packet dropped · Retransmitted, or not at all

Loss happens because the queue, or buffer, before a link has a finite capacity. A packet arriving to a full queue is dropped, that is, lost. A lost packet may be retransmitted by the previous node, by the source end system, or not at all.

**4. Summary: loss and traceroute** _(none)_  
Bullets: 

Traceroute shows real delays by probing each router on the path three times and timing the replies. Delays grow along the path, and a star marks a lost probe. Loss itself comes from finite buffers: a packet that arrives to a full queue is dropped.

_Predict (before scene 2):_ Along a path that crosses an ocean, where do you expect the traceroute delays to jump? → At the trans-oceanic link.  
_Pause and think:_ How many probe packets does traceroute send to each router on the path? → Three.

## Throughput  (throughput, section 1.4)

**1. What throughput is** _(course_slide Chapter_1_V7 #54)_  
Bullets: Rate of bits from sender to receiver · Instantaneous vs average · Server link Rs, client link Rc

Throughput is the rate, in bits per time unit, at which bits are transferred between a sender and a receiver. The instantaneous throughput is the rate at a given point in time, and the average throughput is the rate over a longer period. Picture a server sending a file of F bits to a client. The server's link is a pipe that carries bits at rate Rs bits per second, and the client's link carries them at rate Rc bits per second.

**2. The bottleneck link** _(course_slide Chapter_1_V7 #55)_  
Bullets: Rs < Rc: throughput Rs · Rs > Rc: throughput Rc · Bottleneck link

What is the average end to end throughput? If Rs is less than Rc, the server's link is the limit, and the throughput is Rs. If Rs is greater than Rc, the client's link is the limit, and the throughput is Rc. The link on the end to end path that constrains the throughput is called the bottleneck link. So the throughput is the minimum of the rates along the path. With Rs = 2 Mbps and Rc = 1 Mbps, it is 1 Mbps.

**3. Throughput in the Internet** _(course_slide Chapter_1_V7 #56)_  
Bullets: min(Rc, Rs, R/10) · Rc or Rs often the bottleneck

In the Internet, 10 connections may fairly share a backbone bottleneck link of R bits per second. Each connection then gets R over 10 of it, so the per connection end to end throughput is the minimum of Rc, Rs and R over 10. With Rs = 2, Rc = 1 and R = 10 Mbps shared by 10 connections, each gets the minimum of 2, 1 and 1, which is 1 Mbps. In practice, Rc or Rs is often the bottleneck.

**4. Summary: throughput** _(none)_  
Bullets: 

Throughput is the rate at which bits reach the receiver. It is set by the bottleneck link: the minimum of the rates along the path, including a shared link's fair share. In the Internet today, the access links at the edges are usually the bottleneck.

_Predict (before scene 2):_ The server's link sends 2 Mbps and the client's link 1 Mbps. What is the end to end throughput? → 1 Mbps: the minimum of the two.  
_Pause and think:_ With Rs = 2, Rc = 1 and a 10 Mbps link shared by 10 connections, what is each connection's throughput? → min(2, 1, 1) = 1 Mbps.

## Protocol layers and the Internet stack  (protocol_layers, section 1.5)

**1. Why organize a network?** _(course_slide Chapter_1_V7 #58)_  
Bullets: Many pieces: hosts, routers, links, apps · Organize with layers

Networks are complex, with many pieces: hosts, routers, links of various media, applications, protocols, hardware and software. Is there any hope of organizing the structure of a network, or at least our discussion of networks? The answer is layering.

**2. Why layering?** _(course_slide Chapter_1_V7 #59)_  
Bullets: Identify pieces and relationships · Modular: easy to maintain · Change is transparent

Layering deals with complex systems. An explicit structure allows identification of the pieces of the system and their relationships: a layered reference model for discussion. Modularization eases maintenance and updating of the system. A change in how a layer's service is implemented is transparent to the rest of the system. The slide's example is an airline: a change in the gate procedure does not affect the rest of the system. The slide also asks: is layering considered harmful? A layer may duplicate a function of a lower layer, or need information hidden in another layer.

**3. The Internet protocol stack** _(course_slide Chapter_1_V7 #60)_  
Bullets: Application: HTTP, SMTP, FTP · Transport: TCP, UDP · Network: IP, routing · Link: Ethernet, WiFi · Physical: bits

The Internet protocol stack has five layers. The application layer supports network applications, with FTP, SMTP and HTTP. The transport layer moves data from process to process, with TCP and UDP. The network layer routes datagrams from the source to the destination, with IP and routing protocols. The link layer moves data between neighboring network elements, with Ethernet, 802.11, which is WiFi, and PPP. The physical layer carries the bits on the wire.

**4. The ISO/OSI reference model** _(course_slide Chapter_1_V7 #61)_  
Bullets: Presentation: encryption, compression · Session: synchronization, recovery · Internet: done in the application

The ISO/OSI reference model has two more layers. The presentation layer lets applications interpret the meaning of data, for example with encryption, compression and machine-specific conventions. The session layer provides synchronization, checkpointing and recovery of a data exchange. The Internet stack is missing these layers. If an application needs these services, they must be implemented in the application itself.

**5. Summary: protocol layers** _(none)_  
Bullets: 

Layering organizes a complex network into modules, each offering a service to the one above. The Internet stack has five layers: application, transport, network, link and physical. The OSI model adds presentation and session, whose jobs the Internet leaves to the applications.

_Predict (before scene 3):_ Which layer of the Internet stack do you think moves data from one process to another? → The transport layer, with TCP and UDP.  
_Pause and think:_ Which two layers of the OSI model are missing from the Internet protocol stack? → Presentation and session.

## Encapsulation  (encapsulation, section 1.5)

**1. Encapsulation: headers on the way down** _(course_slide Chapter_1_V7 #62)_  
Bullets: Message · Segment = Ht + message · Datagram = Hn + segment · Frame = Hl + datagram

As data goes down the protocol stack, each layer adds its own header. The application layer hands a message to the transport layer. The transport layer adds its header, Ht, and the result is a segment. The network layer adds its header, Hn, and the result is a datagram. The link layer adds its header, Hl, and the result is a frame. The physical layer sends the frame's bits.

**2. The headers, step by step** _(anim_explainer:encapsulation)_  
Bullets: Down: add Ht, Hn, Hl · Up: each layer removes its header

The animation follows one message down the stack and back up. Going down, the message gets Ht, then Hn, then Hl, so the frame carries all three headers in front of the message. At the destination the frame goes up the stack, and each layer removes the header of its own layer and passes the rest up, until the application receives the original message.

**3. Switches and routers on the path** _(course_slide Chapter_1_V7 #62)_  
Bullets: Switch: link + physical · Router: + network · Transport, application: only in hosts

Between the source and the destination, the frame passes a link-layer switch and a router. A switch implements only the link and physical layers, so it looks at the frame's link header. A router also implements the network layer, so it looks at the datagram's network header to decide where to forward it. Neither of them looks inside the segment: the transport and application layers live only in the end systems.

**4. Summary: encapsulation** _(none)_  
Bullets: 

Each layer wraps the data from the layer above with its own header: message, segment, datagram, frame. Routers and switches open only the layers they implement, and the receiving host unwraps the headers one by one on the way up.

_Predict (before scene 2):_ When the frame arrives at the destination, which header do you think is removed first? → The link header, Hl.  
_Pause and think:_ What is a transport-layer segment plus a network header called? → A datagram.

## Networks under attack  (networks_under_attack, section 1.6)

**1. Network security** _(none)_  
Bullets: Designed for mutually trusting users · How bad guys attack · How to defend

The Internet was not first designed with security in mind: its original picture was a group of users who trusted each other, attached to a transparent network. Today, bad guys attack it. Network security studies how they attack computer networks, how to defend networks against attacks, and how to design architectures that are immune to them.

**2. Malware** _(none)_  
Bullets: Spyware, botnets · Virus: needs user interaction · Worm: no user interaction

Bad guys can put malware into your host through the Internet. Malware can delete files, install spyware that collects private information, and turn your host into part of a botnet, a network of compromised devices that the attacker controls. Much malware is self-replicating. A virus needs some user interaction to infect a device, such as opening an email attachment. A worm enters a device with no explicit user interaction.

**3. Denial of service** _(none)_  
Bullets: Vulnerability attack · Bandwidth flooding · Connection flooding · DDoS: many sources

A denial of service attack, DoS, makes a network, host or other infrastructure unusable by legitimate users. There are three kinds. A vulnerability attack sends a few well-crafted messages to a vulnerable application or operating system, which can stop or crash it. A bandwidth flooding attack sends a deluge of packets, so the target's access link becomes clogged. A connection flooding attack opens a large number of half-open or fully open TCP connections. In a distributed DoS, DDoS, the attacker controls many sources that all blast traffic at the target.

**4. Sniffing and spoofing** _(none)_  
Bullets: Sniffing: passive, copies packets · Spoofing: false source address · Defenses: cryptography, authentication

A packet sniffer is a passive receiver that records a copy of every packet that passes by, for example on a shared wireless or Ethernet medium. Because it is passive, it is hard to detect; the best defense is cryptography. IP spoofing injects packets with a false source address, so the receiver believes they come from someone else. End-point authentication, a way to be sure where a message really comes from, is the answer to spoofing.

**5. Summary: networks under attack** _(none)_  
Bullets: 

Attackers spread malware through viruses and worms and build botnets. They deny service with vulnerability attacks and flooding, often distributed. They sniff packets passively and spoof source addresses. Cryptography and authentication are the main defenses.

_Predict (before scene 3):_ An attacker sends a deluge of packets to a server's access link. Which kind of denial of service attack is that? → Bandwidth flooding.  
_Pause and think:_ What is the difference between a virus and a worm? → A virus needs user interaction to infect a device; a worm does not.

## Packet vs circuit switching problem (R13)  (r13_problem, section 1.3)

**1. The problem: R13** _(course_slide Chapter_1_V7 #64)_  
Bullets: 2 Mbps link, 1 Mbps per user · Active 20 percent of the time · Parts (a) to (d)

Review question R13 puts statistical multiplexing to work. Users share a 2 Mbps link. Each user transmits continuously at 1 Mbps when transmitting, but only 20 percent of the time. It asks four things: how many users circuit switching supports; why packet switching has essentially no queueing delay with two or fewer users but a queueing delay with three; the probability that a given user is transmitting; and, with three users, the probability that all three transmit at once, which is the fraction of time the queue grows.

**2. (a) and (b): circuits and queues** _(course_slide Chapter_1_V7 #68)_  
Bullets: (a) 2 Mbps / 1 Mbps = 2 users · (b) 2 users: at most 2 Mbps, no queue · (b) 3 users: 3 Mbps, a queue

For part a, circuit switching reserves 1 Mbps for each user, so 2 Mbps over 1 Mbps gives 2 users: each user needs half of the link. For part b, with packet switching, two or fewer users transmitting at the same time need at most 2 Mbps, which the link can carry, so there is essentially no queueing delay before the link. Three users at once need 3 Mbps, more than the 2 Mbps link, so the packets queue before the link.

**3. (c) and (d): the probabilities** _(explainer:packet_vs_circuit ['2', '1', '3', '0.2'])_  
Bullets: (c) p = 0.2 · (d) 0.2^3 = 0.008 · Queue grows 0.008 of the time

For part c, a given user transmits 20 percent of the time, so the probability is 0.2. With packet switching, in part d, with 3 users, each transmitting independently with probability 0.2, all three transmit at once with probability 0.2 to the power 3, which is 0.008. The figure's bars are the chances that 0, 1, 2 or 3 users are active; only the red one, all 3 active, overloads the link. So the queue grows during a fraction 0.008 of the time, less than one percent.

**4. Summary: R13** _(none)_  
Bullets: 

Circuit switching serves only 2 users of this 2 Mbps link. Packet switching lets them share it: the link overloads only when all three transmit at once, with probability 0.008, so the queue grows less than one percent of the time.

_Predict (before scene 3):_ With three users, each transmitting 20 percent of the time, how often do you think all three transmit at once? → 0.2^3 = 0.008: less than one percent of the time.  
_Pause and think:_ Why is there no queueing delay when two users transmit at the same time? → Two users need at most 2 Mbps, which the 2 Mbps link can carry.

## Binomial users problem (P8)  (p8_problem, section 1.3)

**1. The problem: P8** _(course_slide Chapter_1_V7 #69)_  
Bullets: 3 Mbps link, 150 kbps per user · Active 10 percent of the time · 120 users: exactly n? 21 or more?

Problem P8 is a larger version. Users share a 3 Mbps link, and each user requires 150 kbps when transmitting, but transmits only 10 percent of the time. It asks how many users circuit switching supports, the probability that a given user is transmitting, then, with 120 users, the probability that exactly n users transmit at once, using the binomial distribution, and the probability that 21 or more users transmit at once.

**2. (a) and (b)** _(course_slide Chapter_1_V7 #74)_  
Bullets: (a) 3 Mbps / 150 kbps = 20 users · (b) p = 0.1

For part a, circuit switching reserves 150 kbps per user, so the 3 Mbps link supports 3 Mbps over 150 kbps, which is 20 users. For part b, a user transmits 10 percent of the time, so the probability that a given user is transmitting is p equal to 0.1.

**3. (c) Exactly n of 120** _(course_slide Chapter_1_V7 #72)_  
Bullets: Binomial: n of 120 · C(120, n) 0.1^n (1 - 0.1)^(120-n)

For part c, each of the 120 users transmits independently with probability 0.1, so the number transmitting is binomial. The probability that exactly n of the 120 users transmit at the same time is C of 120 and n, times 0.1 to the n, times 1 minus 0.1 to the 120 minus n.

**4. (d) 21 or more users** _(explainer:packet_vs_circuit ['3', '0.15', '120', '0.1'])_  
Bullets: Exact: sum of the red bars = 0.0079 · Mean 12, deviation 3.286 · CLT: 1 - Phi(2.74) = 0.003

Part d asks for 21 or more. With packet switching, the link is overloaded only when more than 20 users transmit. The exact answer adds the binomial terms from 21 to 120, the red bars of the figure: 0.0079. The slide's solution approximates the sum with the central limit theorem instead. The number of active users has a mean of n p, 12, and a standard deviation of the square root of n p times 1 minus p, 3.286. So 21 users lie 2.74 standard deviations above the mean, the normal table gives Phi of 2.74 as 0.997, and the probability is 1 minus 0.997, about 0.003. Both say that the link is overloaded less than one percent of the time.

**5. Summary: P8** _(none)_  
Bullets: 

Circuit switching supports 20 users of this link. With packet switching, 120 users share it, and more than 20 are active at once with probability 0.0079, or about 0.003 by the central limit theorem: almost never.

_Predict (before scene 4):_ With 120 users active 10 percent of the time, about how many are active on average? → n p = 12 users, well below the 20 the link can carry.  
_Pause and think:_ How many users does circuit switching support on the 3 Mbps link? → 20 users: 3 Mbps / 150 kbps.

## Chapter 1 suggested questions: delays  (ch1_hw_delay, section 1.4)

**1. Question 2: a file over a 5 Mbps link** _(none)_  
Bullets: Continuous: 20 + 45 = 65 ms · 200 packets of 500 bits · Wait for each ACK: 17.975 s

The suggested questions start with delays. Question 2 sends a file of 100,000 bits over a direct 5 Mbps link with a propagation delay of 45 milliseconds, in packets of 500 bits. Sent continuously, the file takes 100,000 over 5 million, 20 milliseconds, to transmit, plus 45 to propagate: 65 milliseconds. If the sender must wait for each packet's acknowledgement, each of the 200 packets takes 0.1 milliseconds to send, and there are 199 waits of a full round trip, 90 milliseconds: 17.91 seconds. So the total is about 17.975 seconds.

**2. Question 2 (c): 10 packets every 45 ms** _(none)_  
Bullets: 20 bursts of 10 packets · One burst per 45 ms · Total: 900 ms

In part c, the link transfers data at an infinite rate, but only 10 packets can be sent every 45 milliseconds. The 200 packets then go in 20 bursts of 10, one burst every 45 milliseconds, and the last burst still needs 45 milliseconds to arrive: 20 times 45 is 900 milliseconds.

**3. Question 3: where is the bit?** _(none)_  
Bullets: Delay = L/R + m/s · Last bit leaves A at d_trans · d_prop = d_trans: m = 25 km

Question 3 compares the two delays on one link of rate R, m meters long, with propagation speed s. The end-to-end delay is L over R plus m over s. At time t equal to d trans, the last bit is just leaving host A. If d prop is greater than d trans, at time d trans the first bit is still on the link; if d prop is less than d trans, it has already reached host B. In part e, with s equal to 2.5 times 10 to the 8 meters per second, L equal to 1000 bits and R equal to 10 Mbps, d trans is 0.1 milliseconds, so d prop equals d trans when m is s times L over R: 25000 meters, 25 kilometers.

**4. Question 4: voice in packets** _(none)_  
Bullets: Gather 800 bits: 14.29 ms · Transmit: 0.52 ms · Propagate: 1 ms · Total: 15.8 ms

Question 4 sends voice. Host A turns analog voice into a 56 kbps bit stream and groups the bits into 100-byte packets, so the first bit of a packet waits until 800 bits are gathered: 800 over 56,000, 14.29 milliseconds. Transmitting the packet on the 1.54 Mbps link takes 800 over 1.54 million, 0.52 milliseconds, and the propagation delay is 1 millisecond. So a bit is decoded about 14.29 plus 0.52 plus 1, which is 15.8 milliseconds, after it was created.

**5. The same problem on the slide** _(course_slide Chapter_1_V7 #75)_  
Bullets: 100B x 8 / 56k · + 100B x 8 / 1.54M · + 1 ms = 15.8 ms

The slide's version adds the three terms the same way: 100 bytes times 8 over 56 kbps, plus 100 bytes times 8 over 1.54 Mbps, plus 1 millisecond, which is about 15.8 milliseconds. Its link is 3 km long, with a signal speed of 3 times 10 to the 8 meters per second.

**6. Question 6: the bandwidth-delay product** _(none)_  
Bullets: R x t_prop = 25 Mb · Bit width s/R = 15 m · Continuous: 1.295 s · Stop and wait: 48.795 s

Question 6 has a 20 Mbps link between hosts 375,000 kilometers apart, at the speed of light. The propagation delay is 1.25 seconds, so the bandwidth-delay product, R times t prop, is 25 megabits: that many bits fit on the link. A file of 900,000 bits is smaller, so at most all 900,000 bits are on the link at once. The width of a bit is s over R: 3 times 10 to the 8 over 20 million, 15 meters. Sent continuously, the file takes 1.295 seconds. Split into 20 packets of 45,000 bits, each acknowledged before the next is sent, it takes 48.795 seconds.

**7. Summary: the chapter 1 delay questions** _(none)_  
Bullets: 

A file sent continuously costs its transmission time plus one propagation delay; waiting for every acknowledgement adds a full round trip per packet, 17.975 seconds instead of 65 milliseconds. Voice packets add the time to gather their bits, 15.8 milliseconds in all. And the bandwidth-delay product tells how many bits fit on a long link: 25 megabits here.

_Predict (before scene 2):_ If the sender must wait for an acknowledgement after every 500-bit packet, will the 100,000-bit file take milliseconds or seconds? → Seconds: 17.975 s, because every packet waits a full 90 ms round trip.  
_Pause and think:_ In question 4, which part of the 15.8 ms is the largest? → Gathering the 800 bits of a packet: 14.29 ms.

## Chapter 1 suggested questions: switching  (ch1_hw_switching, section 1.3)

**1. Question 1: three ways to send a file** _(none)_  
Bullets: Packet: (N + P - 1)(F/P + H)/R + N M/S · Virtual circuit: add setup t_s · Circuit: t_s + P(F/P + H)/R + N M/S

Question 1 sends a file of F bits as P packets over N links of R bps, each M meters long with propagation speed S, and H bits of header per packet. Each packet is F over P plus H bits. In a packet-switched network, the first packet needs N store-and-forward hops and the other P minus 1 packets follow one per transmission time, so the file takes N plus P minus 1 transmission times, plus N times M over S of propagation. A virtual-circuit network adds its setup time t s first. In a circuit-switched network there is no store and forward: after t s, all P packets cross in P times their transmission time, plus N times M over S.

**2. Question 5: 40 users on 3 Mbps** _(none)_  
Bullets: (a) 30 users · (b) p = 0.3 · (c) exactly 30: 4.93e-09 · (d) more than 30: 7.73e-10

Question 5 shares a 3 Mbps link among users who need 100 kbps when transmitting, 30 percent of the time. Circuit switching supports 3 Mbps over 100 kbps, 30 users. With packet switching, a given user transmits with probability 0.3. With 40 users, exactly 30 transmit at once with probability C of 40 and 30, times 0.3 to the 30, times 0.7 to the 10, about 4.93e-09. More than 30 transmit with probability 7.73e-10, the sum of the terms from 31 to 40: practically never.

**3. Question 7: a message without segmentation** _(none)_  
Bullets: First switch: 2.5 s · Total: 2.5 + 3 + 2.5 = 8 s

Question 7 sends a 7.5 Mbit message over three links of 3, 2.5 and 3 Mbps, ignoring propagation, queueing and processing. Without segmentation, each switch stores the whole message before sending it on. Reaching the first switch takes 7.5 over 3, 2.5 seconds, and the whole trip takes 2.5 plus 3 plus 2.5, which is 8 seconds.

**4. Question 7: with segmentation** _(none)_  
Bullets: Packet i: (i - 1) x 1.2 + 3.2 ms · 3000 packets: 3.602 s · 2500 packets: 3.002 s · Drawback: header overhead

With packets of 3000 bits, the first packet reaches the first switch after 1 millisecond, and the second packet is fully received there at 2 milliseconds, while the first one crosses the second link. The 2.5 Mbps link is the slowest, so packets leave the second switch one every 1.2 milliseconds: packet i arrives at i minus 1 times 1.2, plus 3.2 milliseconds. The question says 3000 packets, which gives 3.602 seconds; but 7.5 Mbit in packets of 3000 bits is 2500 packets, which gives 3.002 seconds. Either way, segmentation is more than twice as fast as 8 seconds, because the links work at the same time. Its drawbacks are mainly the header overhead of every packet, and packets that must be put back in order.

**5. Question 8: the best segment size** _(none)_  
Bullets: Delay = (F/S + 1)(S + H)/R · Small S: header overhead · Best: S = sqrt(H F)

Question 8 sends a file of F bits over two links through one switch, in segments of S bits, each with H bits of header, so packets of S plus H bits. The delay is the number of packets plus 1, times S plus H over R: F over S plus 1, times S plus H, over R. Small segments waste header bits; large segments make the switch wait longer. The delay is smallest when S is the square root of H times F.

**6. Summary: the chapter 1 switching questions** _(none)_  
Bullets: 

Packet switching pipelines a file: N plus P minus 1 transmission times instead of N times the whole file. Segmenting the 7.5 Mbit message cuts 8 seconds to about 3.602, and the best segment size is the square root of H times F. With bursty users, more than 30 of 40 users transmit at once with probability 7.73e-10.

_Predict (before scene 4):_ Will splitting the 7.5 Mbit message into small packets make it arrive sooner or later than 8 seconds? → Sooner: about 3.602 s, because the three links work at the same time.  
_Pause and think:_ How many users can circuit switching support in question 5? → 30 users: 3 Mbps / 100 kbps.
