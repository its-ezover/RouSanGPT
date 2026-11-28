# Networks Chapter 2: The Application Layer (study notes)

RouSanGPT's own study notes for Chapter 2 of the Computer Networks course (top-down
approach, Kurose & Ross). Written in our own words; follow the lecture slides for the
professor's exact notation.

## Creating a network application

- Network apps (social networking, the Web, email, games, streaming video, video
  conferencing, search) are programs that run on **different end systems** and
  communicate over the network: for example web server software talks to browser
  software.
- No need to write software for network-core devices: they do not run user
  applications. Running apps on end systems allows rapid development and spread.

## Application architectures: client-server and peer-to-peer

- **Client-server:**
  - **Server:** always-on host with a permanent IP address, often in data centers for
    scaling.
  - **Clients:** contact and communicate with the server; may be intermittently
    connected; may have dynamic IP addresses; do not communicate directly with each
    other. Examples: HTTP, IMAP, FTP.
- **Peer-to-peer (P2P):**
  - No always-on server; arbitrary end systems communicate directly.
  - Peers request service from other peers and provide service in return.
  - **Self-scalability:** new peers bring new service capacity as well as new demands.
  - Peers are intermittently connected and change IP addresses: complex management.
    Example: P2P file sharing (BitTorrent).

## Processes communicating

- **Process:** a program running within a host. Within the same host, two processes
  communicate using inter-process communication (defined by the OS). Processes in
  different hosts communicate by exchanging **messages**.
- **Client process:** the process that initiates communication. **Server process:**
  the process that waits to be contacted. (P2P applications have both.)

## Sockets

- A process sends and receives messages to and from its **socket**.
- Analogy: a socket is like a door. The sending process shoves the message out of the
  door, relying on the transport infrastructure on the other side of the door to
  deliver it to the socket at the receiving process.
- Two sockets are involved: one on each side.

## Addressing processes

- To receive messages, a process must have an **identifier**.
- A host has a unique 32-bit **IP address**, but many processes can run on one host, so
  the IP address is not enough.
- The identifier includes **both the IP address and the port number** associated with
  the process on the host. Example port numbers: HTTP server 80, mail server (SMTP) 25.
- Example: to send an HTTP message to the gaia.cs.umass.edu web server: IP address
  128.119.245.12, port 80.

## What an application-layer protocol defines

- **Types of messages exchanged:** request, response.
- **Message syntax:** what fields are in messages and how fields are delineated.
- **Message semantics:** the meaning of the information in fields.
- **Rules:** when and how processes send and respond to messages.
- **Open protocols:** defined in RFCs, everyone has access to the definition, allow
  interoperability (HTTP, SMTP). **Proprietary protocols:** for example Skype, Zoom.

## What transport service does an app need

- **Data integrity:** some apps (file transfer, web transactions) require 100% reliable
  data transfer; others (audio) can tolerate some loss.
- **Timing:** some apps (Internet telephony, interactive games) require low delay to be
  "effective".
- **Throughput:** some apps (multimedia) require a minimum amount of throughput
  ("bandwidth-sensitive"); other apps ("elastic apps") make use of whatever throughput
  they get.
- **Security:** encryption, data integrity.

| Application | Data loss | Throughput | Time sensitive |
|---|---|---|---|
| File transfer / download | no loss | elastic | no |
| Email | no loss | elastic | no |
| Web documents | no loss | elastic | no |
| Real-time audio/video | loss-tolerant | audio 5 kbps-1 Mbps, video 10 kbps-5 Mbps | yes, 10s of ms |
| Streaming audio/video | loss-tolerant | same as above | yes, a few seconds |
| Interactive games | loss-tolerant | kbps+ | yes, 10s of ms |
| Text messaging | no loss | elastic | yes and no |

## Internet transport protocols: TCP and UDP

- **TCP service:**
  - **Reliable transport** between the sending and receiving process.
  - **Flow control:** the sender won't overwhelm the receiver.
  - **Congestion control:** throttle the sender when the network is overloaded.
  - **Connection-oriented:** setup required between client and server processes.
  - Does not provide: timing, minimum throughput guarantee, security.
- **UDP service:**
  - **Unreliable data transfer** between sending and receiving process.
  - Does not provide: reliability, flow control, congestion control, timing,
    throughput guarantee, security, or connection setup.
  - Why bother with UDP? It is lightweight and fast: no handshake, no state, small
    header; apps can build only the services they need on top.

| Application | Application-layer protocol | Transport protocol |
|---|---|---|
| File transfer | FTP [RFC 959] | TCP |
| Email | SMTP [RFC 5321] | TCP |
| Web documents | HTTP 1.1 [RFC 7320] | TCP |
| Internet telephony | SIP [RFC 3261], RTP, proprietary | TCP or UDP |
| Streaming audio/video | HTTP [RFC 7320], DASH | TCP |
| Interactive games | WOW, FPS (proprietary) | UDP or TCP |

## Securing TCP: TLS

- Plain TCP and UDP sockets send data in **cleartext**, including passwords, across the
  Internet.
- **Transport Layer Security (TLS):** provides encrypted TCP connections, data
  integrity and end-point authentication.
- TLS is implemented in the application layer: apps use TLS libraries, which in turn use
  TCP. Cleartext sent into the "socket" travels across the Internet encrypted. (HTTPS
  is HTTP over TLS.)

## The Web and HTTP: basics

- A web page consists of **objects**, each of which can be stored on a different web
  server. An object can be an HTML file, a JPEG image, a Java applet, an audio file...
- A web page consists of a **base HTML file** which includes several referenced
  objects, each addressable by a **URL**, for example
  `www.someschool.edu/someDept/pic.gif` (host name + path name).
- **HTTP (hypertext transfer protocol):** the Web's application-layer protocol.
  Client/server model: the **client** (browser) requests, receives (using the HTTP
  protocol) and "displays" Web objects; the **server** (Web server) sends (using
  HTTP) objects in response to requests.
- **HTTP uses TCP:** the client initiates a TCP connection (creates a socket) to the
  server, port 80; the server accepts the TCP connection; HTTP messages
  (application-layer protocol messages) are exchanged between browser and Web server;
  the TCP connection is closed.
- **HTTP is "stateless":** the server maintains no information about past client
  requests. (Protocols that maintain "state" are complex: past history must be kept,
  and if server or client crashes their views of the state may become inconsistent.)

## HTTP connections: non-persistent and persistent

- **Non-persistent HTTP:** at most one object is sent over a TCP connection, then the
  connection is closed. Downloading multiple objects requires multiple connections.
- **Persistent HTTP:** multiple objects can be sent over a single TCP connection
  between client and server.
- **RTT (round-trip time):** the time for a small packet to travel from client to server
  and back.
- **Non-persistent HTTP response time** = **2 RTT + file transmission time** per object:
  one RTT to initiate the TCP connection, one RTT for the HTTP request and the first few
  bytes of the response to return, plus the object's transmission time.
- **Non-persistent HTTP issues:** requires 2 RTTs per object; OS overhead for each TCP
  connection; browsers often open multiple parallel TCP connections to fetch referenced
  objects in parallel.
- **Persistent HTTP (HTTP/1.1):** the server leaves the connection open after sending a
  response; subsequent HTTP messages between the same client and server are sent over
  the open connection; the client sends requests as soon as it encounters a referenced
  object; as little as **one RTT for all the referenced objects** (cutting response time
  in half).
- Worked example: a base HTML file references 10 small objects, transmission times
  negligible. Non-persistent, serial: (1 + 10) × 2 RTT = 22 RTT. Non-persistent with
  parallel connections: 2 RTT for the base file + 2 RTT for the 10 objects in parallel
  = 4 RTT. Persistent with pipelining: 2 RTT for the base + 1 RTT for all objects =
  3 RTT.

## HTTP request message

- Two types of HTTP messages: **request** and **response**. They are in ASCII
  (human-readable format).
- Request message format:
  - **Request line:** method, URL, version, for example `GET /index.html HTTP/1.1`
  - **Header lines:** `Host: www-net.cs.umass.edu`, `User-Agent: Firefox/3.6.10`,
    `Accept: text/html,application/xhtml+xml`, `Accept-Language: en-us,en;q=0.5`,
    `Accept-Encoding: gzip,deflate`, `Connection: keep-alive`
  - A blank line (carriage return, line feed: `\r\n`) at the start of a line indicates
    the end of the header lines; then the optional entity body.
- **Methods:**
  - **POST:** a web page often includes form input; user input is sent from client to
    server in the entity body of the HTTP POST request message.
  - **GET (for sending data to the server):** include user data in the URL field of the
    HTTP GET request message (following a '?'): `www.somesite.com/animalsearch?monkeys&banana`
  - **HEAD:** requests the headers (only) that would be returned if the URL were
    requested with GET.
  - **PUT:** uploads a new file (object) to the server; completely replaces the file
    at the URL with the content in the entity body.

## HTTP response message and status codes

- Format: **status line** (protocol, status code, status phrase), for example
  `HTTP/1.1 200 OK`, then header lines (`Date`, `Server`, `Last-Modified`, `ETag`,
  `Accept-Ranges`, `Content-Length`, `Keep-Alive`, `Connection`,
  `Content-Type: text/html; charset=ISO-8859-1`), a blank line, then the data
  (for example the requested HTML file).
- **Status codes** (in the first line of the server-to-client response):
  - **200 OK:** request succeeded, the requested object is later in this message.
  - **301 Moved Permanently:** the requested object moved; the new location is
    specified later in this message (`Location:` field).
  - **400 Bad Request:** the request message was not understood by the server.
  - **404 Not Found:** the requested document was not found on this server.
  - **505 HTTP Version Not Supported.**

## Cookies: keeping "state"

- Web sites and client browsers use **cookies** to maintain some state between
  transactions.
- Four components:
  1. a cookie header line of the HTTP **response** message (`Set-Cookie:`)
  2. a cookie header line in the next HTTP **request** message (`Cookie:`)
  3. a cookie file kept on the user's host, managed by the user's browser
  4. a back-end database at the Web site
- Example: Susan uses the browser on her laptop and visits a specific e-commerce site
  for the first time. When the initial HTTP request arrives at the site, the site
  creates a unique ID (for example 1678) and an entry in its back-end database for that
  ID; the response includes `Set-Cookie: 1678`. Subsequent HTTP requests from Susan to
  this site contain the cookie ID value, allowing the site to "identify" Susan and take
  cookie-specific actions.
- What cookies can be used for: authorization, shopping carts, recommendations, user
  session state (Web email).
- Cookies and privacy: cookies permit sites to learn a lot about you on their site;
  third-party persistent cookies (tracking cookies) allow a common identity (cookie
  value) to be tracked across multiple web sites.

## Web caches (proxy servers)

- **Goal:** satisfy the client request without involving the origin server.
- The user configures the browser to point to a (local) **Web cache**. The browser sends
  all HTTP requests to the cache: if the object is in the cache, the cache returns the
  object to the client; otherwise the cache requests the object from the origin server,
  caches the received object, then returns it to the client.
- The Web cache acts as **both client and server**: server for the original requesting
  client, client to the origin server.
- The server tells the cache about the object's allowable caching in the response
  header: `Cache-Control: max-age=<seconds>` or `Cache-Control: no-cache`.
- **Why Web caching?** It reduces the response time for client requests (the cache is
  closer to the client), reduces traffic on an institution's access link, and lets
  "poor" content providers deliver content more effectively (the Internet is dense
  with caches).

## Caching example: the numbers

- Scenario: access link rate **1.54 Mbps**; RTT from the institutional router to any
  origin server **2 s**; web object size **100 kbits**; average request rate from
  browsers to origin servers **15 requests/s**, so the average data rate to browsers is
  15 × 100 kbits = 1.50 Mbps. The institutional LAN is 1 Gbps.
- Performance without a cache:
  - Access link utilization = 1.50 / 1.54 = **0.97** (traffic intensity close to 1).
  - LAN utilization = 1.5 Mbps / 1 Gbps = 0.0015.
  - End-end delay = Internet delay + access link delay + LAN delay = 2 s + minutes +
    microseconds: **problem, large queueing delays at high utilization.**
- **Option 1, buy a faster access link (154 Mbps):** access link utilization =
  1.5 / 154 = 0.0097; end-end delay ≈ 2 s + ms + µs. Works, but expensive.
- **Option 2, install a local web cache:** suppose the cache **hit rate is 0.4**: 40% of
  requests are satisfied at the cache (almost immediately, ~ms), 60% at the origin.
  - Rate to browsers over the access link = 0.6 × 1.50 Mbps = 0.9 Mbps.
  - Access link utilization = 0.9 / 1.54 = **0.58**: low (milliseconds) queueing delay.
  - Average end-end delay = 0.6 × (delay from origin servers) + 0.4 × (delay when
    satisfied at cache) = 0.6 × (2.01 s) + 0.4 × (~ms) ≈ **1.2 s**.
  - Lower average delay than with the 154 Mbps link, and cheaper.

## Conditional GET

- **Goal:** don't send the object if the cache has an up-to-date cached version: no
  object transmission delay (or use of network resources).
- **Client (cache):** specifies the date of the cached copy in the HTTP request:
  `If-modified-since: <date>`.
- **Server:** the response contains no object if the cached copy is up to date:
  `HTTP/1.0 304 Not Modified`. Otherwise it sends `HTTP/1.0 200 OK` with the data.

## HTTP/2 and HTTP/3

- **HTTP/1.1** introduced multiple, pipelined GETs over a single TCP connection. The
  server responds in order (FCFS: first-come-first-served scheduling) to GET requests.
  With FCFS, a small object may have to wait for transmission behind large object(s):
  **head-of-line (HOL) blocking**. Loss recovery (retransmitting lost TCP segments)
  stalls object transmission.
- **HTTP/2 [RFC 7540, 2015]:** decreased delay in multi-object HTTP requests.
  Methods, status codes and most header fields are unchanged from HTTP/1.1. The
  transmission order of requested objects is based on a client-specified object
  priority (not necessarily FCFS). The server can **push** unrequested objects to the
  client. Objects are divided into **frames**, and frame transmission is scheduled
  (interleaved) to mitigate HOL blocking.
- **HTTP/3:** adds security, per-object error and congestion control (more
  pipelining) over **UDP** (the QUIC protocol).

## Email: SMTP and mail access

- Three major components: **user agents** (mail readers: Outlook, iPhone mail client),
  **mail servers** (a mailbox for incoming messages and a message queue of outgoing,
  to-be-sent messages), and **SMTP** (simple mail transfer protocol) between mail
  servers to send email messages.
- **SMTP [RFC 5321]:** uses TCP to reliably transfer email messages from client (the
  mail server initiating the connection) to server, **port 25**. Direct transfer: the
  sending server (acting like a client) to the receiving server. Three phases:
  handshaking (greeting), transfer of messages, closure. Command/response interaction
  (like HTTP): commands are ASCII text, responses are a status code and phrase.
- Scenario, Alice sends email to Bob: Alice uses her UA to compose the email "to"
  bob@someschool.edu; her UA sends the message to her mail server, where it is placed in
  the message queue; the client side of SMTP at Alice's mail server opens a TCP
  connection with Bob's mail server; the SMTP client sends Alice's message over the TCP
  connection; Bob's mail server places the message in Bob's mailbox; Bob invokes his
  user agent to read the message.
- **SMTP compared with HTTP:** HTTP is a client **pull**, SMTP a client **push**. Both
  have an ASCII command/response interaction and status codes. HTTP: each object is
  encapsulated in its own response message; SMTP: multiple objects are sent in a
  multipart message. SMTP uses persistent connections and requires the message
  (header and body) to be in 7-bit ASCII; the SMTP server uses CRLF.CRLF to determine
  the end of the message.
- **Mail message format [RFC 2822]:** header lines (To:, From:, Subject:), different
  from SMTP MAIL FROM / RCPT TO commands; a blank line; the body (the "message", ASCII
  characters only).
- **Mail access protocols** (retrieval from the server): **IMAP** (Internet Mail Access
  Protocol [RFC 3501]): messages stored on the server, IMAP provides retrieval,
  deletion and folders of stored messages on the server. **HTTP:** Gmail, Hotmail and
  Yahoo! Mail provide a web-based interface on top of SMTP (to send) and IMAP (or POP)
  to retrieve email messages.

## DNS: the Domain Name System

- People have many identifiers (name, passport number); Internet hosts and routers
  have **IP addresses** (32 bit, used for addressing datagrams) and **names** (for
  example cs.umass.edu, used by humans). DNS maps between them.
- DNS is: a **distributed database** implemented in a hierarchy of many name servers,
  and an **application-layer protocol**: hosts and DNS servers communicate to resolve
  names (address/name translation). It is a core Internet function implemented as an
  application-layer protocol: complexity at the network's "edge".
- **DNS services:** hostname-to-IP-address translation; **host aliasing** (canonical and
  alias names); **mail server aliasing**; **load distribution** (replicated Web
  servers: many IP addresses correspond to one name).
- **Why not centralize DNS?** Single point of failure, traffic volume, distant
  centralized database, maintenance. It doesn't scale. (Comcast DNS servers alone
  handle about 600 billion queries a day.)

## DNS hierarchy

- **Root DNS servers** → **top-level domain (TLD) servers** (.com, .org, .edu, country
  domains like .jo, .uk) → **authoritative DNS servers** (for example amazon.com's,
  pbs.org's, umass.edu's).
- A client wants the IP address for www.amazon.com (first approximation): the client
  queries a root server to find the .com DNS server; queries the .com DNS server to get
  the amazon.com DNS server; queries the amazon.com DNS server to get the IP address
  for www.amazon.com.
- **Root name servers:** the official contact-of-last-resort for names that cannot be
  resolved. An incredibly important Internet function: the Internet couldn't function
  without it. **DNSSEC** provides security (authentication and message integrity).
  ICANN manages the root DNS domain. There are 13 logical root name "servers"
  worldwide, each "server" replicated many times (~200 servers in the US).
- **TLD servers:** responsible for .com, .org, .net, .edu, .aero, .jobs, .museums and all
  top-level country domains. Network Solutions is the authoritative registry for the
  .com and .net TLDs; Educause for .edu.
- **Authoritative DNS servers:** an organization's own DNS server(s), providing
  authoritative hostname-to-IP mappings for the organization's named hosts. Can be
  maintained by the organization or a service provider.
- **Local DNS name server:** when a host makes a DNS query, it is sent to its local DNS
  server, which returns a reply from its local cache of recent name-to-address
  translation pairs (possibly out of date), or forwards the request into the DNS
  hierarchy for resolution. Each ISP has a local DNS name server. The local DNS server
  doesn't strictly belong to the hierarchy.

## DNS name resolution: iterated and recursive queries

- **Iterated query:** the contacted server replies with the name of the server to
  contact: "I don't know this name, but ask this server". Example: a host at
  engineering.nyu.edu wants the IP address for gaia.cs.umass.edu: host → local DNS
  server; local → root (reply: the .edu TLD server); local → TLD (reply: the umass.edu
  authoritative server); local → authoritative (reply: the IP address); local → host.
- **Recursive query:** puts the burden of name resolution on the contacted name server:
  host → local → root → TLD → authoritative, and back down the same chain. Heavy load
  at the upper levels of the hierarchy.
- **Caching:** once (any) name server learns a mapping, it caches the mapping and
  immediately returns it in response to a query. Caching improves response time; cache
  entries time out (disappear) after some time (**TTL**); TLD servers are typically
  cached in local name servers. Cached entries may be out of date: if a named host
  changes its IP address, this may not be known Internet-wide until all TTLs expire
  ("best-effort name-to-address translation").

## DNS records and messages

- DNS is a distributed database storing **resource records (RR)**, format:
  **(name, value, type, ttl)**.
  - **type=A:** name is a hostname, value is its IP address.
  - **type=NS:** name is a domain (for example foo.com), value is the hostname of the
    authoritative name server for this domain.
  - **type=CNAME:** name is an alias for some "canonical" (the real) name; value is the
    canonical name (www.ibm.com is really servereast.backup2.ibm.com).
  - **type=MX:** value is the name of the SMTP mail server associated with name.
- **DNS protocol messages:** query and reply messages, both have the same format.
  Message header: **identification** (16-bit number for the query; the reply to the
  query uses the same number), **flags** (query or reply, recursion desired, recursion
  available, reply is authoritative). Then sections: questions (name, type fields for a
  query), answers (RRs in response to the query), authority (records for authoritative
  servers), additional info (additional "helpful" info that may be used).
- **Getting your info into the DNS** (example: new startup "Network Utopia"): register
  the name networkuptopia.com at a DNS registrar (for example Network Solutions):
  provide the names and IP addresses of the authoritative name server (primary and
  secondary); the registrar inserts NS and A RRs into the .com TLD server:
  (networkutopia.com, dns1.networkutopia.com, NS) and (dns1.networkutopia.com,
  212.212.212.1, A). Create authoritative server locally with IP address 212.212.212.1:
  a type A record for www.networkuptopia.com and a type MX record for networkutopia.com.
- **DNS security:** DDoS attacks (bombard root servers with traffic: not successful to
  date, thanks to traffic filtering and local DNS servers caching IPs of TLD servers;
  bombarding TLD servers is potentially more dangerous); spoofing attacks (intercept
  DNS queries, return bogus replies: DNS cache poisoning; RFC 4033: DNSSEC
  authentication services).

## P2P applications and file distribution

- **Peer-to-peer architecture:** no always-on server; arbitrary end systems communicate
  directly; peers request service from other peers and provide service in return.
  Examples: P2P file sharing (BitTorrent), streaming (KanKan), VoIP (Skype).
- **File distribution time, client-server:** the server must sequentially send
  (upload) N file copies: time to send N copies = N·F/us. Each client must download a
  copy: min client download rate d_min; max client download time F/d_min.
  **D_c-s ≥ max{ N·F/us , F/d_min }**: increases linearly in N.
- **File distribution time, P2P:** the server must upload at least one copy: F/us. Each
  client must download a copy: F/d_min. Clients as an aggregate must download N·F bits;
  the max upload rate (limiting the max download rate) is us + Σui.
  **D_P2P ≥ max{ F/us , F/d_min , N·F/(us + Σui) }**: increases linearly in N, but so
  does the denominator, since each peer brings service capacity.
- Example: client upload rate u, F/u = 1 hour, us = 10u, d_min ≥ us: for large N, P2P's
  distribution time levels off (below 1 hour) while client-server grows linearly
  (N/10 hours for N clients).
- **BitTorrent:** the file is divided into 256 kB **chunks**; peers in a **torrent**
  send/receive file chunks. A **tracker** tracks peers participating in the torrent.
  A peer joining the torrent has no chunks but accumulates them over time from other
  peers; it registers with the tracker to get a list of peers and connects to a subset
  ("neighbours"). While downloading, a peer uploads chunks to other peers; a peer may
  change the peers it exchanges chunks with; **churn:** peers come and go. Once a peer
  has the entire file, it may (selfishly) leave or (altruistically) remain.
  - **Requesting chunks:** at any time, different peers have different subsets of
    chunks; periodically Alice asks each peer for the list of chunks they have, and
    requests missing chunks from peers, **rarest first**.
  - **Sending chunks: tit-for-tat:** Alice sends chunks to the four peers currently
    sending her chunks at the highest rate; other peers are choked by Alice; the top 4
    are re-evaluated every 10 s. Every 30 s she randomly selects another peer and
    starts sending chunks ("optimistically unchoke" this peer); the newly chosen peer
    may join the top 4. Result: higher upload rate, find better trading partners, get
    the file faster.

## Video streaming and content distribution networks (CDNs)

- Stream video traffic is a major consumer of Internet bandwidth (Netflix and YouTube
  are a large share of residential ISP traffic). Challenges: scale (how to reach about
  1 billion users?) and heterogeneity (different users have different capabilities:
  wired versus mobile, bandwidth rich versus poor). Solution: a distributed,
  application-level infrastructure.
- **Video:** a sequence of images displayed at a constant rate (for example 24
  images/s). A digital image is an array of pixels, each represented by bits. Coding
  uses redundancy within and between images to decrease the number of bits:
  **spatial** coding (within an image: instead of sending N values of the same colour,
  send only two values, the colour value and the number of repeated values N) and
  **temporal** coding (from one image to the next: instead of sending a complete frame
  at i+1, send only the differences from frame i). **CBR (constant bit rate):** the
  video encoding rate is fixed; **VBR (variable bit rate):** the encoding rate changes
  with the amount of spatial and temporal coding. Examples: MPEG-1 (CD-ROM) 1.5 Mbps,
  MPEG-2 (DVD) 3-6 Mbps, MPEG-4 (often used on the Internet) 64 kbps-12 Mbps.
- **Streaming stored video, the challenges:** server-to-client bandwidth varies over
  time with changing network congestion levels (in the house, access network, network
  core, video server); packet loss and delay due to congestion delay playout or result
  in poor video quality. **Continuous playout constraint:** during client video playout,
  the playout timing must match the original timing, but network delays are variable
  (jitter), so a client-side **buffer** is needed. Other challenges: client
  interactivity (pause, fast-forward, rewind, jump through the video), and video
  packets may be lost and retransmitted.
- **DASH (Dynamic, Adaptive Streaming over HTTP):** the server divides the video file
  into multiple chunks; each chunk is encoded at multiple different rates; different
  rate encodings are stored in different files; files are replicated in various CDN
  nodes; a **manifest file** provides URLs for the different chunks. The client
  periodically estimates the server-to-client bandwidth; consulting the manifest, it
  requests one chunk at a time, choosing the maximum coding rate sustainable given the
  current bandwidth; it can choose different coding rates at different points in time
  (depending on the available bandwidth at the time) and from different servers. The
  "intelligence" is at the client: when to request a chunk (so that buffer starvation
  or overflow does not occur), what encoding rate to request (higher quality when more
  bandwidth is available), and where to request the chunk (a URL server that is "close"
  to the client or has high available bandwidth).
- **CDNs (content distribution networks):** how to stream content (selected from
  millions of videos) to hundreds of thousands of simultaneous users? Option 1: a
  single, large "mega-server": a single point of failure, a point of network
  congestion, a long (and possibly congested) path to distant clients; it doesn't
  scale. Option 2: store/serve multiple copies of videos at multiple geographically
  distributed sites (a CDN):
  - **enter deep:** push CDN servers deep into many access networks, close to users
    (Akamai: 240,000 servers deployed in more than 120 countries).
  - **bring home:** a smaller number (10s) of larger clusters in POPs near access
    networks (used by Limelight).
- The CDN stores copies of content at CDN nodes (Netflix stores copies of MadMen).
  The subscriber requests content from the CDN: it is directed to a nearby copy and
  retrieves the content; it may choose a different copy if the network path is
  congested. "Over the top" (OTT) challenges: coping with a congested Internet from the
  "edge": what content to place in which CDN node? From which CDN node to retrieve
  content? At which rate?

## Socket programming with UDP and TCP

- **Goal:** learn how to build client/server applications that communicate using
  sockets. Socket: the door between the application process and the end-end transport
  protocol. Two socket types for two transport services: **UDP** (unreliable datagram)
  and **TCP** (reliable, byte stream-oriented).
- Example application: the client reads a line of characters (data) from its keyboard
  and sends the data to the server; the server receives the data and converts the
  characters to uppercase; the server sends the modified data to the client; the client
  receives the modified data and displays the line on its screen.
- **UDP: no "connection" between client and server.** No handshaking before sending
  data; the sender explicitly attaches the IP destination address and port number to
  each packet; the receiver extracts the sender's IP address and port number from the
  received packet. Transmitted data may be lost or received out of order. UDP provides
  unreliable transfer of groups of bytes ("datagrams").
  - Python UDP client: `clientSocket = socket(AF_INET, SOCK_DGRAM)`;
    `clientSocket.sendto(message.encode(), (serverName, serverPort))`;
    `modifiedMessage, serverAddress = clientSocket.recvfrom(2048)`.
  - Python UDP server: `serverSocket = socket(AF_INET, SOCK_DGRAM)`;
    `serverSocket.bind(('', serverPort))`; loop: `message, clientAddress =
    serverSocket.recvfrom(2048)`; `serverSocket.sendto(modified.encode(), clientAddress)`.
- **TCP: the client must contact the server.** The server process must first be
  running, and must have created a socket (door) that welcomes the client's contact.
  The client creates a TCP socket, specifying the IP address and port number of the
  server process; when the client creates the socket, the client TCP establishes a
  connection to the server TCP. When contacted by the client, the server TCP creates a
  **new socket** for the server process to communicate with that particular client:
  this allows the server to talk with multiple clients; source port numbers are used to
  distinguish clients. TCP provides reliable, in-order byte-stream transfer ("pipe")
  between client and server processes.
  - Python TCP client: `clientSocket = socket(AF_INET, SOCK_STREAM)`;
    `clientSocket.connect((serverName, serverPort))`; `clientSocket.send(...)`;
    `clientSocket.recv(1024)`.
  - Python TCP server: `serverSocket = socket(AF_INET, SOCK_STREAM)`;
    `serverSocket.bind(('', serverPort))`; `serverSocket.listen(1)`; loop:
    `connectionSocket, addr = serverSocket.accept()`; read, modify, send back,
    `connectionSocket.close()`.

## Key facts of Chapter 2 (summary)

| Item | Value |
|---|---|
| HTTP port | 80 (HTTPS 443) |
| SMTP port | 25 |
| DNS | port 53, usually over UDP |
| Non-persistent HTTP, per object | 2 RTT + transmission time |
| Persistent HTTP, all referenced objects | as little as 1 RTT |
| Client-server distribution time | max{N·F/us, F/d_min} |
| P2P distribution time | max{F/us, F/d_min, N·F/(us + Σui)} |
| Access link utilization (caching example) | rate over link / link capacity |
