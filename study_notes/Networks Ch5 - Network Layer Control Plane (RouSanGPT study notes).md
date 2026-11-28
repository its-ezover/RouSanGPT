# Networks Chapter 5: The Network Layer, Control Plane (study notes)

RouSanGPT's own study notes for Chapter 5 of the Computer Networks course (top-down
approach, Kurose & Ross). Written in our own words; follow the lecture slides for the
professor's exact notation.

## Network-layer functions and the control plane

- **Forwarding:** move packets from a router's input to the appropriate router output
  (data plane).
- **Routing:** determine the route taken by packets from source to destination (control
  plane).
- Two approaches to structuring the network control plane:
  - **per-router control (traditional):** individual routing algorithm components in each
    and every router interact with each other to compute forwarding tables.
  - **logically centralized control (software-defined networking, SDN):** a remote
    controller computes and installs forwarding tables in routers; local control agents
    (CAs) in the routers interact with it.

## Routing protocols: goal and graph abstraction

- **Goal:** determine "good" paths (equivalently, routes) from sending hosts to receiving
  host, through a network of routers. **Path:** the sequence of routers packets traverse
  from a given initial source host to the final destination host. **"Good":** least
  "cost", "fastest", "least congested".
- Routing is a "top-10" networking challenge.
- **Graph abstraction:** G = (N, E): N = set of routers = {u, v, w, x, y, z}; E = set of
  links = {(u,v), (u,x), (v,x), (v,w), (x,w), (x,y), (w,y), (w,z), (y,z)}.
- **c(a,b):** the cost of the direct link connecting a and b, for example c(w,z) = 5;
  the cost is defined by the network operator: it could always be 1, or inversely related
  to bandwidth, or related to congestion. If a and b are not directly connected, the cost
  is ∞.
- **Cost of a path:** c(x1, x2, x3, ..., xp) = c(x1,x2) + c(x2,x3) + ... + c(xp−1,xp).
- **Key question:** what is the least-cost path between u and z? The routing algorithm
  finds it.

## Routing algorithm classification

- **Global or decentralized information?**
  - **global:** all routers have the complete topology and link cost info: **"link
    state" (LS) algorithms**.
  - **decentralized:** iterative process of computation, exchange of info with neighbours;
    routers initially only know the link costs to attached neighbours: **"distance
    vector" (DV) algorithms**.
- **Static or dynamic?**
  - **static:** routes change slowly over time.
  - **dynamic:** routes change more quickly: periodic updates, or in response to link
    cost changes.

## Dijkstra's link-state routing algorithm

- **Centralized:** the network topology and link costs are known to all nodes,
  accomplished via "link state broadcast"; all nodes have the same info.
- Computes the least-cost paths from one node ("source") to all other nodes, giving the
  **forwarding table** for that node.
- **Iterative:** after k iterations, the least-cost paths to k destinations are known.
- **Notation:**
  - **c(x,y):** the direct link cost from node x to y; = ∞ if not direct neighbours.
  - **D(v):** the current estimate of the cost of the least-cost path from the source to
    destination v.
  - **p(v):** the predecessor node along the path from the source to v.
  - **N':** the set of nodes whose least-cost path is definitively known.
- **The algorithm:**
  1. **Initialization:** N' = {u}; for all nodes v: if v is adjacent to u then D(v) =
     c(u,v), else D(v) = ∞.
  2. **Loop:** find w not in N' such that D(w) is a minimum; add w to N'; update D(v) for
     all v adjacent to w and not in N': **D(v) = min( D(v), D(w) + c(w,v) )** (the new
     least-path-cost to v is either the old least-cost path to v, or the known
     least-cost path to w plus the direct cost from w to v).
  3. **until** all nodes are in N'.

## Dijkstra's algorithm: worked example

- Network: c(u,v) = 2, c(u,x) = 1, c(u,w) = 5, c(v,x) = 2, c(v,w) = 3, c(x,w) = 3,
  c(x,y) = 1, c(w,y) = 1, c(w,z) = 5, c(y,z) = 2. Source u.

| Step | N' | D(v), p(v) | D(w), p(w) | D(x), p(x) | D(y), p(y) | D(z), p(z) |
|---|---|---|---|---|---|---|
| 0 | u | 2, u | 5, u | **1, u** | ∞ | ∞ |
| 1 | ux | **2, u** | 4, x | | 2, x | ∞ |
| 2 | uxv | | 4, x | | **2, x** | ∞ |
| 3 | uxvy | | **3, y** | | | 4, y |
| 4 | uxvyw | | | | | **4, y** |
| 5 | uxvywz | | | | | |

- (When two nodes tie, as v and y with cost 2 at step 2, either can be chosen; the final
  costs are the same. Some slides add y before v.)
- **Least costs from u:** v = 2, x = 1, y = 2, w = 3, z = 4.
- **Constructing the least-cost-path tree** by tracing the predecessor nodes: z ← y ← x
  ← u; w ← y ← x ← u; v ← u.
- **Resulting forwarding table in u:**

| Destination | Outgoing link |
|---|---|
| v | (u,v) |
| x | (u,x) |
| y | (u,x) |
| w | (u,x) |
| z | (u,x) |

## Dijkstra's algorithm: discussion

- **Algorithm complexity (n nodes):** each of n iterations must check all nodes w not in
  N': n(n+1)/2 comparisons: **O(n²)** complexity. More efficient implementations are
  possible: **O(n log n)** (with a heap).
- **Message complexity:** each router must broadcast its link state information to the
  other n routers; efficient (and interesting!) broadcast algorithms need O(n) link
  crossings to disseminate a broadcast message from one source; each router's message
  crosses O(n) links: overall message complexity **O(n²)**.
- **Oscillations are possible** when link costs depend on traffic volume: for example
  with link costs equal to the amount of carried traffic, routes can flip back and forth
  between the clockwise and the counter-clockwise paths at each recomputation.

## Distance vector algorithm: the Bellman-Ford equation

- Based on the **Bellman-Ford (BF) equation** (dynamic programming):
- Let **D_x(y)** = the cost of the least-cost path from x to y. Then
  **D_x(y) = min over v { c(x,v) + D_v(y) }**: the minimum, taken over all neighbours v
  of x, of the direct cost from x to neighbour v plus v's estimated least cost to y.
- **Bellman-Ford example:** suppose u's neighbouring nodes x, v, w know that for
  destination z: D_v(z) = 5, D_x(z) = 3, D_w(z) = 3. Then
  D_u(z) = min{ c(u,v) + D_v(z), c(u,x) + D_x(z), c(u,w) + D_w(z) }
  = min{ 2 + 5, 1 + 3, 5 + 3 } = **4**. The node achieving the minimum (x) is the next
  hop on the estimated least-cost path to the destination z.

## Distance vector algorithm: how it runs

- **Key idea:** from time to time, each node sends its own distance vector estimate to
  its neighbours. When x receives a new DV estimate from any neighbour, it updates its
  own DV using the B-F equation: **D_x(y) ← min_v { c(x,v) + D_v(y) }** for each node
  y ∈ N. Under minor, natural conditions, the estimate D_x(y) converges to the actual
  least cost d_x(y).
- Each node: **wait** for (a change in local link cost or a message from a neighbour);
  **recompute** the DV estimates using the DV received from the neighbour; **if the DV to
  any destination has changed, notify the neighbours**.
- **Iterative, asynchronous:** each local iteration is caused by a local link cost change
  or a DV update message from a neighbour.
- **Distributed, self-stopping:** each node notifies its neighbours only when its DV
  changes; neighbours then notify their neighbours, only if necessary; no notification
  received, no actions taken.

## Distance vector: worked example with three nodes

- Nodes x, y, z with c(x,y) = 2, c(x,z) = 7, c(y,z) = 1.
- **Initially (t = 0)**, each node knows only its own row: x: (0, 2, 7); y: (2, 0, 1);
  z: (7, 1, 0); other rows are ∞.
- After receiving its neighbours' vectors, x computes:
  - D_x(y) = min{ c(x,y) + D_y(y), c(x,z) + D_z(y) } = min{ 2 + 0, 7 + 1 } = **2**
  - D_x(z) = min{ c(x,y) + D_y(z), c(x,z) + D_z(z) } = min{ 2 + 1, 7 + 0 } = **3**
- x's distance vector changed (z went from 7 to 3), so x sends its new DV to y and z.
  z similarly finds D_z(x) = min{7 + 0, 1 + 2} = 3. After a couple of exchanges, all
  tables agree: x: (0, 2, 3); y: (2, 0, 1); z: (3, 1, 0), and nothing more is sent.

## Distance vector: link cost changes

- A node detects a local link cost change, updates its routing info, recalculates its
  local DV, and if the DV changes, notifies its neighbours.
- **"Good news travels fast":** example: x-y 4 → 1, y-z 1, x-z 50. At t0, y detects the
  change, updates its DV and informs its neighbours; at t1, z receives y's update, updates
  its table, computes a new least cost to x and sends its neighbours its DV; at t2, y
  receives z's update, updates its distance table; y's least costs do not change, so y
  does not send a message to z. Done in 2 iterations.
- **"Bad news travels slow" (count-to-infinity problem):** example: the link cost x-y
  changes from 4 to 60 (y-z = 1, x-z = 50). y sees the direct link to x has cost 60,
  but z has said it has a path to x at cost 5 (through y!). So y computes "my new cost
  to x will be 6, via z", notifies z of the new cost 6. z learns that the path to x via y
  has new cost 6, so z computes "my new cost to x will be 7 via y" and notifies y... The
  costs creep up by 1 or 2 per exchange: about **44 iterations** before the algorithm
  stabilizes (when z's route via the direct link of cost 50 finally wins). A routing loop
  exists meanwhile.
- **Poisoned reverse:** if z routes through y to get to x, z tells y its (z's) distance to
  x is infinite (so y won't route to x via z). This solves loops between two nodes, but
  not loops involving three or more nodes.

## Comparison of LS and DV algorithms

| | Link state (LS) | Distance vector (DV) |
|---|---|---|
| Message complexity | n routers: O(n²) messages sent | exchange between neighbours only; convergence time varies |
| Speed of convergence | O(n²) algorithm, O(n²) messages; may have oscillations | convergence time varies; may have routing loops; count-to-infinity problem |
| Robustness (router malfunction or compromise) | a router can advertise an incorrect link cost; each router computes only its own table | a DV router can advertise an incorrect path cost ("I have a really low-cost path to everywhere": black-holing); each router's DV is used by others: errors propagate through the network |

## Making routing scalable: autonomous systems

- Our routing study so far is idealized: all routers identical, the network "flat". Not
  true in practice:
  - **scale:** billions of destinations: can't store all destinations in routing tables!
    Routing table exchange would swamp links!
  - **administrative autonomy:** the Internet is a network of networks; each network
    admin may want to control routing in its own network.
- **Internet approach to scalable routing:** aggregate routers into regions known as
  **"autonomous systems" (AS)** (also called "domains").
  - **intra-AS (also "intra-domain") routing:** routing among routers within the same AS
    ("network"). All routers in the AS must run the same intra-domain protocol; routers
    in different ASes can run different intra-domain routing protocols. **Gateway
    router:** at the "edge" of its own AS, has link(s) to router(s) in other ASes.
  - **inter-AS (also "inter-domain") routing:** routing among ASes; gateways perform
    inter-domain routing (as well as intra-domain routing).
- **Interconnected ASes:** the forwarding table is configured by both the intra- and
  inter-AS routing algorithms: intra-AS routing determines entries for destinations
  within the AS; inter-AS and intra-AS determine entries for external destinations.
- **Inter-AS routing, a role in intra-domain forwarding:** suppose a router in AS1
  receives a datagram destined outside of AS1: the router should forward the packet to a
  gateway router in AS1, but which one? AS1's inter-domain routing must learn which
  destinations are reachable through AS2 and which through AS3, and propagate this
  reachability info to all routers in AS1.

## Intra-AS routing: RIP and OSPF

- Most common intra-AS routing protocols: **RIP: Routing Information Protocol** [RFC
  1723] (classic DV: DVs exchanged every 30 s; no longer widely used); **EIGRP:
  Enhanced Interior Gateway Routing Protocol** (DV based; formerly Cisco-proprietary for
  decades, became open in 2013 [RFC 7868]); **OSPF: Open Shortest Path First** [RFC 2328]
  (link-state routing; the IS-IS protocol (ISO standard, not RFC standard) is
  essentially the same as OSPF).
- **RIP details:** the distance metric is the **number of hops** (max = 15 hops; 16 means
  ∞/unreachable); each advertisement lists up to 25 destination subnets; DVs are
  exchanged with neighbours every **30 seconds** in a response message (also called an
  advertisement). **Link failure:** if no advertisement is heard after 180 s, the
  neighbour/link is declared dead: routes via the neighbour are invalidated, new
  advertisements are sent to the neighbours, which in turn send out new advertisements
  (if their tables changed); link failure info quickly (?) propagates to the entire net;
  poisoned reverse is used to prevent ping-pong loops. RIP routing tables are managed by
  an application-level process called route-d (daemon); advertisements are sent in UDP
  packets, periodically repeated.
- **OSPF (Open Shortest Path First) routing:** "open": publicly available. Classic
  link-state: each router floods OSPF link-state advertisements (directly over IP rather
  than using TCP/UDP) to all other routers in the entire AS; multiple link cost metrics
  are possible: bandwidth, delay; each router has the full topology and uses **Dijkstra's
  algorithm** to compute its forwarding table. **Security:** all OSPF messages are
  authenticated (to prevent malicious intrusion).
- **Hierarchical OSPF:** a two-level hierarchy: local area and backbone. Link-state
  advertisements are flooded only within an area, or the backbone; each node has the
  detailed area topology, but only knows the direction to subnets in other areas. **Area
  border routers:** "summarize" distances to destinations in their own area, advertise
  in the backbone. **Local routers:** flood LS within the area only, compute routing
  within the area, forward packets to outside via the area border router. **Backbone
  router:** runs OSPF limited to the backbone. **Boundary router:** connects to other
  ASes.

## Inter-AS routing: BGP

- **BGP (Border Gateway Protocol):** the de facto inter-domain routing protocol: "the
  glue that holds the Internet together". It allows a subnet to advertise its existence,
  and the destinations it can reach, to the rest of the Internet: "I am here, here is
  who I can reach, and how".
- BGP provides each AS a means to:
  - **eBGP:** obtain subnet reachability information from neighbouring ASes.
  - **iBGP:** propagate reachability information to all AS-internal routers.
  - determine "good" routes to other networks based on reachability information and
    **policy**.
- **BGP session:** two BGP routers ("peers") exchange BGP messages over a semi-permanent
  **TCP connection**: advertising **paths** to different destination network prefixes
  (BGP is a "path vector" protocol). When AS3 gateway 3a advertises the path AS3,X to
  AS2 gateway 2c, AS3 promises to AS2 that it will forward datagrams towards X.
- **Path attributes and BGP routes:** a BGP advertised route is prefix + attributes
  (the prefix is the destination being advertised). Two important attributes:
  **AS-PATH:** the list of ASes through which the prefix advertisement has passed;
  **NEXT-HOP:** indicates the specific internal-AS router to the next-hop AS.
  **Policy-based routing:** a router receiving a route advertisement to a destination X
  uses policy to accept/reject the path (for example never route through AS W, or
  country Y); AS policy also determines whether to advertise a path to other
  neighbouring ASes.
- **BGP messages** (exchanged between peers over a TCP connection): **OPEN** (opens the
  TCP connection to a remote BGP peer and authenticates the sending BGP peer),
  **UPDATE** (advertises a new path, or withdraws an old one), **KEEPALIVE** (keeps the
  connection alive in the absence of UPDATES; also ACKs an OPEN request),
  **NOTIFICATION** (reports errors in a previous message; also used to close the
  connection).
- **BGP route selection:** a router may learn about more than one route to a destination
  AS; it selects a route based on: 1. local preference value attribute: policy
  decision; 2. shortest AS-PATH; 3. closest NEXT-HOP router: **hot potato routing**;
  4. additional criteria.
- **Hot potato routing:** choose the local gateway that has the least **intra-domain**
  cost (for example 2d chooses 2a, even though more AS hops to X): don't worry about the
  inter-domain cost!
- **BGP achieving policy via advertisements:** an ISP only wants to route traffic to/from
  its customer networks (does not want to carry transit traffic between other ISPs).
  Example: A advertises path Aw to B and to C; B chooses not to advertise BAw to C (B
  gets no "revenue" for routing CBAw, since none of C, A, w are B's customers); C does not
  learn about the CBAw path; C will route CAw (not using B) to get to w. A customer
  network that is **dual-homed** (attached to two provider networks) won't route from one
  provider to the other via itself.
- **Why different intra-AS and inter-AS routing?** **Policy:** inter-AS: the admin wants
  control over how its traffic is routed and who routes through its network; intra-AS: a
  single admin, so no policy decisions are needed. **Scale:** hierarchical routing saves
  table size and reduces update traffic. **Performance:** intra-AS can focus on
  performance; inter-AS: policy dominates over performance.

## SDN control plane

- **Software-defined networking (SDN):** the Internet network layer has historically been
  implemented via a distributed, per-router control approach: a monolithic router
  contains switching hardware and runs a proprietary implementation of Internet standard
  protocols (IP, RIP, IS-IS, OSPF, BGP) in a proprietary router OS (for example Cisco
  IOS); different "middleboxes" for different network-layer functions: firewalls, load
  balancers, NAT boxes... ~2005: renewed interest in rethinking the network control
  plane.
- **Why a logically centralized control plane?** Easier network management: avoid router
  misconfigurations, greater flexibility of traffic flows; table-based forwarding
  (OpenFlow API) allows "programming" routers: centralized "programming" is easier
  (compute tables centrally and distribute), distributed "programming" is more difficult
  (compute tables as the result of a distributed algorithm (protocol) implemented in each
  and every router); open (non-proprietary) implementation of the control plane fosters
  innovation: let 1000 flowers bloom.
- **Traffic engineering is difficult with traditional routing:** for example, wanting
  u-to-z traffic to flow along uvwz rather than uxyz requires redefining link weights so
  the traffic routing algorithm computes routes accordingly (or a new routing algorithm
  is needed); wanting to split u-to-z traffic along uvwz and uxyz (load balancing) can't
  be done (or requires a new routing algorithm); wanting w to route blue and red traffic
  differently from w to z: can't do it (with destination-based forwarding and LS, DV
  routing).
- **SDN main ideas:** (1) generalized "flow-based" forwarding (OpenFlow); (2) control
  and data plane separation; (3) control plane functions external to the data-plane
  switches; (4) programmable control applications (routing, access control, load
  balancing) running on the network-control applications layer, above the SDN controller
  (network OS), which talks to the data-plane switches through a southbound API
  (OpenFlow) and to the applications through a northbound API.
- **SDN controller (network OS):** maintains network state information; interacts with
  network control applications "above" via the northbound API; interacts with network
  switches "below" via the southbound API; implemented as a distributed system for
  performance, scalability, fault-tolerance, robustness. Examples: OpenDaylight (ODL),
  ONOS.
- **OpenFlow protocol:** operates between controller and switch; TCP used to exchange
  messages (optional encryption). Controller-to-switch messages: **features** (the
  controller queries switch features, the switch replies), **configure** (the controller
  queries/sets switch configuration parameters), **modify-state** (add, delete, modify
  flow entries in the OpenFlow tables), **packet-out** (the controller can send this
  packet out of a specific switch port). Switch-to-controller messages: **packet-in**
  (transfer a packet (and its control) to the controller), **flow-removed** (flow table
  entry deleted at the switch), **port status** (inform the controller of a change on a
  port). Network operators don't "program" switches by creating/sending OpenFlow messages
  directly: they use a higher-level abstraction at the controller.

## ICMP: Internet Control Message Protocol

- Used by hosts and routers to communicate network-level information: **error
  reporting** (unreachable host, network, port, protocol) and **echo request/reply**
  (used by ping).
- Network layer "above" IP: ICMP messages are carried in IP datagrams.
- **ICMP message:** type, code, plus the first 8 bytes of the IP datagram causing the
  error.

| Type | Code | Description |
|---|---|---|
| 0 | 0 | echo reply (ping) |
| 3 | 0 | destination network unreachable |
| 3 | 1 | destination host unreachable |
| 3 | 2 | destination protocol unreachable |
| 3 | 3 | destination port unreachable |
| 3 | 6 | destination network unknown |
| 3 | 7 | destination host unknown |
| 4 | 0 | source quench (congestion control, not used) |
| 8 | 0 | echo request (ping) |
| 9 | 0 | route advertisement |
| 10 | 0 | router discovery |
| 11 | 0 | TTL expired |
| 12 | 0 | bad IP header |

- **Traceroute and ICMP:** the source sends sets of UDP segments to the destination: the
  1st set has TTL = 1, the 2nd set TTL = 2, etc. A datagram in the n-th set arrives at
  the n-th router: the router discards the datagram and sends the source an ICMP message
  (type 11, code 0); the ICMP message possibly includes the name of the router and its IP
  address; when the ICMP message arrives at the source, it records the RTT. **Stopping
  criteria:** the UDP segment eventually arrives at the destination host; the destination
  returns an ICMP "port unreachable" message (type 3, code 3); the source stops.

## Network management and SNMP

- **What is network management?** Autonomous systems ("networks"): 1000s of interacting
  hardware/software components; other complex systems requiring monitoring and
  configuration control: jet airplanes, nuclear power plants, others?
- "Network management includes the deployment, integration and coordination of the
  hardware, software, and human elements to monitor, test, poll, configure, analyze,
  evaluate, and control the network and element resources to meet the real-time,
  operational performance, and Quality of Service requirements at a reasonable cost."
- **Components:** **managing server** (an application, typically with network managers
  (humans) in the loop); **network management protocol** (used by the managing server to
  query, configure and manage devices; used by devices to inform the managing server of
  data and events); **managed device** (equipment with manageable, configurable hardware
  and software components); **data** (the device's "state": configuration data, operational
  data, device statistics).
- **Network operator approaches to management:** CLI (Command Line Interface: the
  operator issues (types, scripts) directly to individual devices, for example via ssh);
  **SNMP/MIB** (the operator queries/sets device data (MIB) using the Simple Network
  Management Protocol); **NETCONF/YANG** (a more abstract, network-wide, holistic view;
  emphasis on multi-device configuration management; YANG: data modeling language;
  NETCONF: communicate YANG-compatible actions/data to/from/among remote devices).
- **SNMP protocol:** two ways to convey MIB info and commands: **request/response mode**
  (the managing server sends a request, the agent replies) and **trap mode** (the agent
  sends an unsolicited trap message to the managing server). Message types:
  GetRequest, GetNextRequest, GetBulkRequest (manager-to-agent: "get me data" (data
  instance, next data in list, block of data)); SetRequest (manager-to-agent: set the MIB
  value); Response (agent-to-manager: value, response to a Request); Trap
  (agent-to-manager: inform the manager of an exceptional event).
- **MIB (Management Information Base):** a managed device's operational (and some
  configuration) data, gathered into the device's MIB module; 400 MIB modules defined in
  RFCs, many more vendor-specific MIBs. **Structure of Management Information (SMI):**
  the data definition language. Example: MIB variables for the UDP protocol:
  udpInDatagrams (32-bit counter: total number of UDP datagrams delivered to this node),
  udpNoPorts (number of undeliverable datagrams, no application at the port),
  udpInErrors (number of undeliverable datagrams, other reasons), udpOutDatagrams (number
  of datagrams sent), udpTable (one entry for each port currently in use).

## Key facts of Chapter 5 (summary)

| Item | Value |
|---|---|
| Dijkstra update rule | D(v) = min( D(v), D(w) + c(w,v) ) |
| Bellman-Ford equation | D_x(y) = min_v { c(x,v) + D_v(y) } |
| Dijkstra complexity | O(n²), O(n log n) with a heap |
| LS message complexity | O(n²) |
| RIP metric | hop count, max 15 (16 = infinity), updates every 30 s, dead after 180 s |
| OSPF | link state, Dijkstra, flooded directly over IP, authenticated, hierarchical areas |
| BGP | path vector over TCP; eBGP between ASes, iBGP inside an AS |
| BGP route selection order | local preference, shortest AS-PATH, hot potato (closest NEXT-HOP), others |
| Traceroute stops on | ICMP type 3 code 3 (port unreachable) |
| TTL expired | ICMP type 11 code 0 |
