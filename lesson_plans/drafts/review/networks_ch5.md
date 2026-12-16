# Computer Networks, chapter 5: Network Layer: Control Plane

## Per-router and logically centralized control  (control_plane_intro, section 5.1)

**1. Two network-layer functions** _(course_slide Chapter_5_V7 #4)_  
Bullets: Forwarding: data plane · Routing: control plane · Per-router vs centralized

Recall the two network-layer functions. Forwarding moves packets from a router's input to the appropriate router output: the data plane. Routing determines the route taken by packets from the source to the destination: the control plane. There are two approaches to structuring the network control plane: per-router control, the traditional approach used by OSPF and RIP, and logically centralized control, SDN, software defined networking.

**2. Per-router control plane** _(course_slide Chapter_5_V7 #5)_  
Bullets: An algorithm in every router · Routers talk to each other · e.g. RIP

In per-router control, individual routing algorithm components in each and every router interact in the control plane. This is called traditional routing. For example, the RIP routing protocol runs on each router and interacts with RIP on the other routers. Each router's routing algorithm then fills its own forwarding table.

**3. Logically centralized control plane** _(course_slide Chapter_5_V7 #6)_  
Bullets: Remote controller · Local control agents (CAs) · SDN

In a logically centralized control plane, a distinct, typically remote, controller interacts with local control agents, CAs, in the routers. This is SDN. The controller computes the forwarding tables, and the control agents install them; the routers themselves don't run a routing algorithm.

**4. Summary: the control plane** _(none)_  
Bullets: 

The control plane decides the routes that the data plane follows. It can be spread over every router, as in traditional routing with RIP and OSPF, or logically centralized in a remote SDN controller that talks to control agents in the routers.

_Predict (before scene 3):_ In an SDN control plane, which part computes the forwarding tables? → The remote, logically centralized controller.  
_Pause and think:_ Which two approaches can structure the network control plane? → Per-router control (traditional) and logically centralized control (SDN).

## Routing algorithms and the graph abstraction  (routing_algorithms, section 5.2)

**1. The routing protocol goal** _(course_slide Chapter_5_V7 #8)_  
Bullets: Good paths through routers · Path: sequence of routers · Least cost, fastest, least congested

The goal of a routing protocol is to determine good paths, or routes, from sending hosts to receiving hosts, through the network of routers. A path is the sequence of routers that packets traverse from the initial source host to the final destination host. Good means least cost, fastest, or least congested. Routing is a top-10 networking challenge.

**2. The graph abstraction** _(course_slide Chapter_5_V7 #9)_  
Bullets: G = (N, E) · N: routers u to z · E: links

Routing algorithms see the network as a graph, G = N, E. N is the set of routers: u, v, w, x, y and z. E is the set of links between them: u-v, u-x, v-x, v-w, x-w, x-y, w-y, w-z and y-z. The same graph abstraction is useful in other network contexts too: in P2P, N is the set of peers and E is the set of TCP connections.

**3. Link and path costs** _(course_slide Chapter_5_V7 #10)_  
Bullets: c(w,z) = 5 · Path cost = sum of link costs · Find the least-cost path

c of x, x prime is the cost of the link between x and x prime; for example, c of w, z is 5. The cost could always be 1, or inversely related to bandwidth, or inversely related to congestion. The cost of a path is the sum of the costs of its links. The key question is: what is the least-cost path between u and z? A routing algorithm is an algorithm that finds that least-cost path.

**4. Classifying routing algorithms** _(course_slide Chapter_5_V7 #11)_  
Bullets: Global: link state · Decentralized: distance vector · Static vs dynamic

Routing algorithms are classified two ways. Global or decentralized? With global information, all routers have the complete topology and link cost information: these are link state, LS, algorithms. With decentralized information, a router knows only its physically connected neighbors and the link costs to them, and computes iteratively, exchanging information with its neighbors: these are distance vector, DV, algorithms. Static or dynamic? Static routes change slowly over time. Dynamic routes change more quickly, with periodic updates or in response to link cost changes.

**5. Summary: routing algorithms** _(none)_  
Bullets: 

Routing finds least-cost paths in a graph of routers and links, where a path costs the sum of its links. Link state algorithms use global knowledge of the topology; distance vector algorithms work from neighbors only. Routes may be static or change dynamically.

_Predict (before scene 4):_ In a routing algorithm where each router knows only its neighbors and their link costs, is that link state or distance vector? → Distance vector: decentralized information.  
_Pause and think:_ How is the cost of a path computed in the routing graph? → The sum of the costs of its links.

## Link-state routing: Dijkstra's algorithm  (dijkstra, section 5.2)

**1. A link-state routing algorithm** _(course_slide Chapter_5_V7 #12)_  
Bullets: Link state broadcast · One source to all nodes · c(x,y), D(v), p(v), N'

Dijkstra's algorithm is a link-state routing algorithm. The net topology and the link costs are known to all nodes, through link state broadcast, so all nodes have the same information. It computes the least cost paths from one node, the source, to all other nodes, which gives that node's forwarding table. It is iterative: after k iterations, it knows the least cost paths to k destinations. Its notation: c of x, y is the link cost from x to y, infinity if they are not direct neighbors; D of v is the current cost of the path from the source to v; p of v is the predecessor node along that path; and N prime is the set of nodes whose least cost path is definitely known.

**2. The algorithm** _(course_slide Chapter_5_V7 #13)_  
Bullets: N' starts with u alone · Add the cheapest w · D(v) = min(D(v), D(w) + c(w,v))

Initialization: N prime holds only u. For every node v, if v is adjacent to u, D of v is the link cost c of u, v; otherwise it is infinity. Then the loop: find w not in N prime such that D of w is a minimum, and add w to N prime. Update D of v for every v adjacent to w and not in N prime: D of v becomes the minimum of D of v and D of w plus c of w, v. The new cost to v is either the old cost to v, or the known shortest path cost to w plus the cost from w to v. Repeat until all nodes are in N prime.

**3. Dijkstra's table, step by step** _(anim_explainer:dijkstra_table)_  
Bullets: x first: w 4, y 2 · Then v, then y: w 3, z 4 · Final: v 2, w 3, x 1, y 2, z 4

The table runs the slide's second example from u. At the start only u's direct links are known: v costs 2, w costs 5, x costs 1, and y and z are infinity. The cheapest node not yet final is x, with 1, so it joins N prime; through x, w becomes 4, cheaper than 5, and y becomes 2. Next v joins, and nothing gets cheaper. Then y joins; through y, w becomes 3 and z becomes 4. Then w and z join with nothing cheaper. The least costs from u are v 2, w 3, x 1, y 2 and z 4.

**4. Shortest-path tree and forwarding table** _(course_slide Chapter_5_V7 #16)_  
Bullets: Trace predecessors: the tree · v: (u,v) · x, y, w, z: (u,x)

Tracing the predecessor nodes back from each destination gives the shortest-path tree from u. The resulting forwarding table in u says which link to use for each destination: v through link u, v, and x, y, w and z all through link u, x. Ties can exist, and they can be broken arbitrarily.

**5. The first example** _(course_slide Chapter_5_V7 #14)_  
Bullets: First row: v 7, w 3, x 5 · w joins first · z: 12 through y

The slide's first example works the same way on another graph. From u, the first row has D of v = 7, D of w = 3 and D of x = 5. w joins first, at cost 3. Step by step the set grows to u, w, x, v, y and z, and the last node, z, ends at cost 12 through y.

**6. Summary: Dijkstra's algorithm** _(none)_  
Bullets: 

Dijkstra's link-state algorithm grows a set N prime of nodes with known least costs, always adding the cheapest remaining node and updating its neighbors with the minimum of the old cost and the new path. The predecessors form the shortest-path tree, which gives the forwarding table.

_Predict (before scene 3):_ Starting Dijkstra's algorithm at u, with links u-v 2, u-x 1 and u-w 5: which node joins N' first? → x, the cheapest at cost 1.  
_Pause and think:_ In Dijkstra's algorithm, how is D(v) updated when w joins N'? → D(v) = min(D(v), D(w) + c(w,v)).

## Distance-vector routing: Bellman-Ford  (distance_vector, section 5.2)

**1. The Bellman-Ford equation** _(course_slide Chapter_5_V7 #21)_  
Bullets: dx(y) = min over v of c(x,v) + dv(y) · Dynamic programming

The distance vector algorithm is based on the Bellman-Ford equation, a form of dynamic programming. Let d x of y be the cost of the least-cost path from x to y. Then d x of y is the minimum, over all neighbors v of x, of c of x, v plus d v of y: the cost from x to the neighbor v, plus the cost from that neighbor to the destination y.

**2. A Bellman-Ford example** _(course_slide Chapter_5_V7 #22)_  
Bullets: min{2 + 5, 1 + 3, 5 + 3} = 4 · Next hop: x

Clearly, d v of z = 5, d x of z = 3, and d w of z = 3. The Bellman-Ford equation says: d u of z is the minimum of c of u, v plus d v of z, c of u, x plus d x of z, and c of u, w plus d w of z. That is the minimum of 2 plus 5, 1 plus 3, and 5 plus 3, which is 4. The node achieving the minimum, x, is the next hop in the shortest path, and it is used in the forwarding table.

**3. The distance vector algorithm** _(course_slide Chapter_5_V7 #24)_  
Bullets: Each node keeps its distance vector · Sends it to neighbors (30 s in RIP) · Update with Bellman-Ford

Each node x keeps D x of y, its estimate of the least cost from x to y, for every y: its distance vector. It knows the cost to each neighbor, and it keeps its neighbors' distance vectors. From time to time, every 30 seconds in RIP, each node sends its own distance vector to its neighbors. When x receives a new estimate from a neighbor, it updates its own vector with the Bellman-Ford equation. Under minor, natural conditions, the estimates converge to the actual least costs.

**4. Iterative, asynchronous, distributed** _(course_slide Chapter_5_V7 #25)_  
Bullets: Triggered by changes or messages · Notify only on change

The algorithm is iterative and asynchronous: each local iteration is caused by a local link cost change or by a DV update message from a neighbor. It is distributed: each node notifies its neighbors only when its own DV changes, and the neighbors then notify their neighbors if necessary. Each node waits, recomputes its estimates, and notifies its neighbors if its DV to any destination changed.

**5. Distance vectors of three routers** _(anim_explainer:distance_vector)_  
Bullets: x: 0 2 7, y: 2 0 1, z: 7 1 0 · x to z: min{2+1, 7+0} = 3 · Converged

The figure uses the slide's three routers: x to y costs 2, y to z costs 1, and x to z costs 7. At first each router knows only its own direct links: x has 0, 2, 7; y has 2, 0, 1; z has 7, 1, 0. Then every router hears its neighbors' vectors and keeps the cheapest way. For x to z: the minimum of 2 plus 1 and 7 plus 0 is 3, so x to z drops from 7 to 3, and z to x drops to 3 the same way. After this one exchange, the tables have converged.

**6. Summary: distance vector routing** _(none)_  
Bullets: 

Distance vector routing applies the Bellman-Ford equation at every node: the cost to a destination is the cheapest neighbor's cost plus the link to it. Nodes exchange vectors with their neighbors only when something changes, and the estimates converge to the least costs.

_Predict (before scene 5):_ x to y costs 2, y to z costs 1, x to z costs 7. What is x's least cost to z after one distance vector exchange? → 3: through y, 2 + 1.  
_Pause and think:_ In distance vector routing, when does a node send its distance vector to its neighbors? → When its own distance vector changes (and periodically, every 30 s in RIP).

## Distance vector: link cost changes and count to infinity  (dv_link_cost_changes, section 5.2)

**1. Good news travels fast** _(course_slide Chapter_5_V7 #29)_  
Bullets: y detects the drop · t0, t1, t2 · Good news travels fast

When a node detects a local link cost change, it updates its routing information and recalculates its distance vector, and if the DV changes, it notifies its neighbors. On the slide, the cost of the link from y to x drops to 1. At time t0, y detects the change, updates its DV, and informs its neighbors. At t1, z receives the update, computes a new least cost to x, and sends its neighbors its DV. At t2, y receives z's update, and its least costs do not change, so it sends no message. Good news travels fast.

**2. Bad news travels slow** _(course_slide Chapter_5_V7 #30)_  
Bullets: Cost rises to 60 · y and z route through each other · Count to infinity: 44 iterations

Now the link cost from y to x rises from 4 to 60. y still believes z can reach x at a cost of 5, not knowing that z's path goes through y itself. So y routes through z, z routes back through y, and they raise their costs only a little at each exchange. Bad news travels slow: this is the count to infinity problem. The slide notes that 44 iterations pass before the algorithm stabilizes.

**3. Poisoned reverse** _(course_slide Chapter_5_V7 #30)_  
Bullets: Lie: distance infinite · Stops two-node loops · Not loops of three or more

Poisoned reverse is the fix: if z routes through y to get to x, z tells y that its own distance to x is infinite, so y won't route to x via z. Will this completely solve the count to infinity problem? No: it helps for loops between two neighbors, but loops of three or more nodes can still count to infinity.

**4. Link state versus distance vector** _(course_slide Chapter_5_V7 #31)_  
Bullets: LS: O(nE) messages, O(n^2) · DV: neighbors only, loops · DV errors propagate

The slide compares the two kinds of algorithms. Message complexity: link state, with n nodes and E links, sends O of n times E messages; distance vector exchanges messages only between neighbors. Speed of convergence: link state is an O of n squared algorithm and needs O of n E messages; distance vector's convergence time varies, with possible routing loops and the count to infinity problem. Robustness, if a router malfunctions: in link state, a node can advertise an incorrect link cost, but each node computes only its own table; in distance vector, a node can advertise an incorrect path cost, and each node's table is used by others, so errors propagate through the network.

**5. Summary: link cost changes** _(none)_  
Bullets: 

In distance vector routing, a cheaper link spreads quickly, but a more expensive one can make routers count to infinity as they route through each other. Poisoned reverse stops two-node loops only. Link state algorithms avoid this, at the cost of more messages.

_Predict (before scene 2):_ In distance vector routing, the y-x link cost rises from 4 to 60. Do you expect y and z to find the new costs quickly? → No: bad news travels slow; they count up for 44 iterations.  
_Pause and think:_ What does poisoned reverse tell the neighbor in distance vector routing? → That its distance to the destination is infinite, so the neighbor won't route back through it.

## Autonomous systems and intra-AS routing  (intra_as_routing, section 5.3)

**1. Making routing scalable** _(course_slide Chapter_5_V7 #33)_  
Bullets: Idealized: flat, identical routers · Scale: billions of destinations · Administrative autonomy

Our routing study so far was idealized: all routers identical, and the network flat. That is not true in practice. Scale: with billions of destinations, we can't store all destinations in routing tables, and routing table exchange would swamp the links. Administrative autonomy: the Internet is a network of networks, and each network admin may want to control routing in its own network.

**2. Autonomous systems** _(course_slide Chapter_5_V7 #34)_  
Bullets: Autonomous systems (domains) · Intra-AS: same protocol inside · Inter-AS: gateways

The Internet's approach is to aggregate routers into regions known as autonomous systems, ASes, also called domains. Intra-AS routing is routing among routers in the same AS: all routers in an AS must run the same intra-domain protocol, while routers in different ASes can run different ones. Inter-AS routing is routing among ASes. Gateway routers, at the edge of an AS, perform inter-domain routing as well as intra-domain routing.

**3. Interconnected ASes** _(course_slide Chapter_5_V7 #35)_  
Bullets: AS1, AS2, AS3 · Intra-AS: inside destinations · Both: external destinations

On the slide, three ASes, AS1, AS2 and AS3, are interconnected through their gateway routers, such as 1c, 2a and 3a. Each router's forwarding table is configured by both the intra-AS and the inter-AS routing algorithms. Intra-AS routing determines the entries for destinations within the AS. Inter-AS and intra-AS routing together determine the entries for external destinations.

**4. Intra-AS routing protocols** _(course_slide Chapter_5_V7 #38)_  
Bullets: Interior gateway protocols · RIP, OSPF, IGRP

Intra-AS routing protocols are also known as interior gateway protocols, IGPs. The most common are RIP, the Routing Information Protocol; OSPF, Open Shortest Path First; and IGRP, the Interior Gateway Routing Protocol, which is Cisco proprietary.

**5. Summary: intra-AS routing** _(none)_  
Bullets: 

The Internet scales routing by grouping routers into autonomous systems. Inside an AS, all routers run one interior gateway protocol, such as RIP or OSPF; between ASes, gateway routers run inter-AS routing, and both together fill each forwarding table.

_Predict (before scene 3):_ Must routers in two different autonomous systems run the same intra-AS routing protocol? → No: only routers inside the same AS must.  
_Pause and think:_ Name the most common intra-AS routing protocols. → RIP, OSPF and IGRP.

## RIP and OSPF  (rip_ospf, section 5.3)

**1. RIP** _(course_slide Chapter_5_V7 #40)_  
Bullets: Distance vector, hop count · Max 15 hops · Every 30 s, up to 25 subnets

RIP, the Routing Information Protocol, was included in the BSD-UNIX distribution in 1982. It uses a distance vector algorithm, with the number of hops as its distance metric: each link has cost 1, and the maximum is 15 hops. Distance vectors are exchanged with neighbors every 30 seconds in a response message, also called an advertisement. Each advertisement lists up to 25 destination subnets.

**2. RIP link failure and recovery** _(course_slide Chapter_5_V7 #42)_  
Bullets: 180 s silence: link dead · Poisoned reverse: 16 = infinity · route-d, over UDP

If no advertisement is heard from a neighbor after 180 seconds, the hold time, the neighbor or link is declared dead. Routes via that neighbor are invalidated, and new advertisements are sent to the neighbors, which in turn send out new advertisements if their tables changed. Poisoned reverse is used to prevent ping-pong loops, with an infinite distance of 16 hops. RIP's tables are managed by an application-level process called route-d, and its advertisements are sent in UDP packets.

**3. OSPF** _(course_slide Chapter_5_V7 #45)_  
Bullets: Open · Link state, Dijkstra · Flooded to the whole AS, over IP

OSPF, Open Shortest Path First, is open: publicly available. It uses a link state algorithm: link state packets are disseminated, every node builds a topology map, and routes are computed with Dijkstra's algorithm. An OSPF advertisement carries one entry per neighbor, and advertisements are flooded to the entire AS, carried in OSPF messages directly over IP. The IS-IS routing protocol is nearly identical to OSPF.

**4. OSPF's advanced features** _(course_slide Chapter_5_V7 #47)_  
Bullets: Authenticated messages · Several same-cost paths · Costs per type of service · Hierarchical

OSPF has advanced features that RIP lacks. Security: all OSPF messages are authenticated, to prevent malicious intrusion. Multiple same-cost paths are allowed, while RIP allows only one. For each link, there can be multiple cost metrics for different types of service. There is integrated unicast and multicast support. And there is hierarchical OSPF for large domains.

**5. Hierarchical OSPF** _(course_slide Chapter_5_V7 #48)_  
Bullets: Areas around a backbone · Area border routers · Boundary router

In hierarchical OSPF, the AS is split into areas, such as area 1, area 2 and area 3, around a backbone. Internal routers work inside one area. Area border routers connect an area to the backbone, backbone routers run OSPF within the backbone, and the boundary router connects the AS to other ASes.

**6. Summary: RIP and OSPF** _(none)_  
Bullets: 

RIP is a distance vector protocol that counts hops, up to 15, and advertises every 30 seconds over UDP. OSPF is a link state protocol that floods advertisements over IP and runs Dijkstra, adding authentication, equal-cost paths and a hierarchy of areas.

_Predict (before scene 3):_ RIP counts hops. Which hop count does RIP treat as infinity? → 16 hops.  
_Pause and think:_ Which algorithm does OSPF use to compute routes, and which does RIP use? → OSPF: link state with Dijkstra; RIP: distance vector.

## BGP  (bgp, section 5.4)

**1. BGP: the glue of the Internet** _(course_slide Chapter_5_V7 #49)_  
Bullets: eBGP: from neighbor ASes · iBGP: spreads routes to internal routers · Good routes by policy

BGP, the Border Gateway Protocol, is the de facto inter-domain routing protocol: the glue that holds the Internet together. BGP provides each AS with a means to obtain subnet reachability information from neighboring ASes, with eBGP; to propagate reachability information to all AS-internal routers, with iBGP; and to determine good routes to other networks, based on reachability information and policy. It also allows a subnet to advertise its existence to the rest of the Internet.

**2. BGP basics** _(course_slide Chapter_5_V7 #50)_  
Bullets: Peers over TCP · Path vector protocol · Advertising = a promise to forward

In a BGP session, two BGP routers, called peers, exchange BGP messages over a semi-permanent TCP connection, advertising paths to different destination network prefixes: BGP is a path vector protocol. When AS3 advertises a prefix to AS1, AS3 promises that it will forward datagrams towards that prefix. AS3 can aggregate prefixes in its advertisement.

**3. Distributing path information** _(course_slide Chapter_5_V7 #51)_  
Bullets: 3a to 1c: eBGP · 1c to AS1: iBGP · 1b to 2a: eBGP

Using the eBGP session between 3a and 1c, AS3 sends prefix reachability information to AS1. Router 1c can then use iBGP to distribute the new prefix information to all routers in AS1. Router 1b can then re-advertise the new reachability information to AS2, over the 1b to 2a eBGP session. When a router learns of a new prefix, it creates an entry for the prefix in its forwarding table.

**4. BGP route selection and messages** _(course_slide Chapter_5_V7 #52)_  
Bullets: Local preference, AS-PATH, NEXT-HOP · Hot potato routing · OPEN, UPDATE, KEEPALIVE, NOTIFICATION

A router may learn about more than one route to a destination AS. It selects a route by, in order: the local preference value attribute, a policy decision; the shortest AS-PATH; the closest NEXT-HOP router, which is hot potato routing; and additional criteria. There are four BGP messages. OPEN opens the TCP connection to the peer and authenticates the sender. UPDATE advertises a new path, or withdraws an old one. KEEPALIVE keeps the connection alive in the absence of UPDATES, and also ACKs an OPEN request. NOTIFICATION reports errors in a previous message, and is also used to close the connection.

**5. BGP routing policy** _(course_slide Chapter_5_V7 #55)_  
Bullets: X is dual-homed · X won't carry B to C traffic · B routes only for its customers

Policy shapes what is advertised. A, B and C are provider networks, and W, X and Y are customers. X is dual-homed: attached to two networks, B and C. X does not want to route traffic from B to C via X, so X will not advertise to B a route to C. Similarly, A advertises the path A W to B, and B advertises B A W to X. Should B advertise B A W to C? No way: B gets no revenue for routing C B A W, since neither W nor C is B's customer. B wants to route only to and from its own customers.

**6. Summary: BGP** _(none)_  
Bullets: 

BGP glues the ASes together. Peers exchange path vectors over TCP, eBGP between ASes and iBGP inside them, and every advertisement is a promise to forward. Routes are chosen by local preference, AS-PATH length and hot potato routing, and business policy decides what is advertised at all.

_Predict (before scene 5):_ Should provider B advertise to provider C a BGP path to W through A, when neither W nor C is B's customer? → No: B earns nothing for carrying that traffic, so its policy keeps the route to itself.  
_Pause and think:_ Which BGP session spreads prefix information to all routers inside one AS? → iBGP.

## The SDN control plane  (sdn_control_plane, section 5.5)

**1. Why a logically centralized control plane** _(none)_  
Bullets: Easier management · Programmable flow tables · Open: hardware, control, apps

In software defined networking, SDN, the control plane is taken out of the routers. Why? It makes network management easier and avoids router misconfigurations. Table-based forwarding, as in OpenFlow, lets switches be programmed. A centralized implementation of the control plane software is easier to change. And it opens the market: the switch hardware, the control plane, and the applications can come from different vendors.

**2. The four SDN features** _(none)_  
Bullets: Flow-based forwarding · Separate data and control planes · External control · Programmable

The textbook lists four key features of the SDN architecture. Flow-based forwarding: packets are forwarded by any header fields, through flow tables. Separation of the data plane and the control plane: the switches do the forwarding, and servers run the control. Network control functions external to the data plane switches: a controller and network control applications. And a programmable network: control applications use the controller's interface to program it.

**3. The SDN controller** _(none)_  
Bullets: Southbound: OpenFlow to switches · Network-wide state · Northbound API to apps

The SDN controller has three layers. The communication layer talks with the controlled devices, using a protocol such as OpenFlow. The network-wide state management layer keeps the state of the network's links, switches and hosts. And the interface to the network control applications layer, its northbound API, lets applications such as routing, access control and load balancing read the state and program the flow tables. The controller is logically centralized but usually implemented on several servers, for scale and dependability.

**4. OpenFlow messages** _(none)_  
Bullets: Over TCP, port 6653 · Controller: modify-state, read-state, send-packet · Switch: packet-in, flow-removed, port-status

OpenFlow runs over TCP, on port 6653. From the controller to a switch: configuration, modify-state, which adds, deletes or modifies flow table entries, read-state, and send-packet, which sends a packet out of a given port. From a switch to the controller: packet-in, which hands a packet to the controller, flow-removed, and port-status, which reports a change in a port.

**5. Summary: the SDN control plane** _(none)_  
Bullets: 

SDN separates the control plane from the switches: a logically centralized controller keeps the network-wide state, talks to the switches with OpenFlow, and lets control applications program flow-based forwarding through its northbound interface.

_Predict (before scene 3):_ A switch in a software defined network has no flow table match for a packet. Which OpenFlow message sends it to the controller? → With an OpenFlow packet-in message.  
_Pause and think:_ Which four features define the SDN architecture? → Flow-based forwarding, separate data and control planes, control outside the switches, and a programmable network.

## ICMP  (icmp, section 5.6)

**1. ICMP: the Internet Control Message Protocol** _(none)_  
Bullets: Error reporting · Echo request and reply: ping · Carried inside IP

ICMP, the Internet Control Message Protocol, is used by hosts and routers to communicate network-layer information to each other, mostly error reporting, such as an unreachable host, network, port or protocol. It also carries echo request and reply, used by ping. ICMP sits just above IP: its messages are carried as IP payload.

**2. ICMP message types** _(none)_  
Bullets: Type and code · 0/8: echo reply/request · 3: unreachable · 11: TTL expired

An ICMP message has a type field and a code field, and it carries the header and the first 8 bytes of the IP datagram that caused it. Type 0, code 0 is an echo reply, and type 8, code 0 is an echo request. Type 3 is destination unreachable: code 0 network, 1 host, 2 protocol, 3 port. Type 11, code 0 is TTL expired, and type 4, code 0, source quench, is a congestion control message that is not used.

**3. Traceroute and ICMP** _(none)_  
Bullets: UDP with TTL 1, 2, 3... · Router: ICMP TTL expired · Destination: port unreachable

Traceroute is built on ICMP. The source sends a series of UDP segments to the destination, the first with TTL 1, the second with TTL 2, and so on, to an unlikely port number. When the n-th datagram reaches the n-th router, its TTL expires, and the router discards it and sends the source an ICMP message, type 11 code 0, which includes the router's name and IP address. The source times the reply. When a segment finally reaches the destination, the destination returns an ICMP port unreachable message, type 3 code 3, and the source stops.

**4. Summary: ICMP** _(none)_  
Bullets: 

ICMP carries network-layer error and control messages inside IP datagrams, each identified by a type and a code. Ping uses its echo request and reply, and traceroute uses its TTL expired and port unreachable messages to discover every router on the path.

_Predict (before scene 3):_ Traceroute sends a UDP segment with TTL 1. What does the first router send back? → An ICMP TTL expired message, type 11 code 0.  
_Pause and think:_ Which ICMP message tells the traceroute source that it has reached the destination? → Port unreachable, type 3 code 3.

## Network management and SNMP  (network_management, section 5.7)

**1. What network management is** _(none)_  
Bullets: Thousands of components · Monitor, configure, control · Performance at reasonable cost

Autonomous systems have thousands of interacting hardware and software components. Network management includes the deployment, integration and coordination of the hardware, software and human elements to monitor, test, poll, configure, analyze, evaluate and control the network, so that it meets its real-time, operational performance and quality of service requirements at a reasonable cost.

**2. The management framework** _(none)_  
Bullets: Managing server · Managed devices: MIB objects · Agent · Management protocol

The framework has a few parts. The managing server, with the network managers, is where the managing application runs. The managed devices, such as routers, switches and hosts, contain managed objects, whose data is collected in a Management Information Base, MIB. Each managed device runs a network management agent that talks to the managing server. And a network management protocol carries the queries and commands between them.

**3. SNMP** _(none)_  
Bullets: Request-response: Get, Set · Trap: unsolicited event report · Usually over UDP

SNMP, the Simple Network Management Protocol, version 2, is the common management protocol. It works in two ways. In request-response mode, the managing server sends a request to an agent, and the agent replies, for example with GetRequest, GetNextRequest or SetRequest. In trap mode, the agent sends an unsolicited trap message to the server to report an exceptional event, such as a link going down. SNMP messages are usually carried over UDP.

**4. Summary: network management** _(none)_  
Bullets: 

Network management monitors and controls a large network from a managing server. Agents on the managed devices keep their data in a MIB, and SNMP lets the server get and set that data, while the agents send traps for unexpected events.

_Predict (before scene 3):_ A link goes down. In network management with SNMP, how does the agent tell the managing server without being asked? → With a trap message.  
_Pause and think:_ What is a MIB in network management? → The Management Information Base: the data of a device's managed objects.
