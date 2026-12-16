# Computer Networks, chapter 2: Application Layer

## Network application architectures  (app_architectures, section 2.1)

**1. Creating a network app** _(course_slide Chapter_2_V7 #5)_  
Bullets: Programs on end systems · No software for the network core · Rapid development

Creating a network app means writing programs that run on different end systems and communicate over the network, such as web server software that communicates with browser software. There is no need to write software for the network-core devices: they do not run user applications. Keeping applications on the end systems allows for rapid app development and propagation.

**2. Two possible structures** _(course_slide Chapter_2_V7 #6)_  
Bullets: Client-server · Peer-to-peer (P2P)

An application can have one of two possible structures, called application architectures: client-server, and peer-to-peer, P2P. The architecture decides which end systems run which part of the app, and who talks to whom.

**3. Client-server architecture** _(course_slide Chapter_2_V7 #7)_  
Bullets: Server: always on, permanent address · Clients: dynamic addresses · Clients never talk directly

In the client-server architecture, the server is an always-on host with a permanent IP address, often placed in data centers for scaling. Clients communicate with the server. They may be connected only occasionally and may have dynamic IP addresses, and they do not communicate directly with each other. The Web is an example: browsers talk only to web servers.

**4. P2P architecture** _(course_slide Chapter_2_V7 #8)_  
Bullets: No always-on server · Peers request and provide service · Self scalability · Complex management

In the P2P architecture there is no always-on server. Arbitrary end systems, the peers, communicate directly. Peers request service from other peers and provide service in return to other peers. This gives self scalability: new peers bring new service capacity, as well as new service demands. But peers are irregularly connected and change IP addresses, which makes management complex. Gnutella and Kazaa are examples.

**5. Summary: application architectures** _(none)_  
Bullets: 

Network apps run only on end systems. In the client-server architecture, clients talk to an always-on server with a permanent address. In the P2P architecture, peers serve each other directly, which scales by itself but is complex to manage.

_Predict (before scene 4):_ In a peer-to-peer app, what happens to the service capacity when new peers join? → It grows: new peers bring new service capacity, as well as new demands.  
_Pause and think:_ In the client-server architecture, do clients communicate directly with each other? → No: clients communicate only with the server.

## Processes, sockets and addressing  (processes_and_sockets, section 2.1)

**1. Processes communicating** _(course_slide Chapter_2_V7 #10)_  
Bullets: Process: program running in a host · Different hosts: exchange messages · Client initiates, server waits

What actually communicates is not a host but a process: a program running within a host. Within the same host, two processes communicate using inter-process communication, defined by the operating system. Processes in different hosts communicate by exchanging messages. The client process is the process that initiates communication, and the server process is the process that waits to be contacted. Applications with a P2P architecture have both client processes and server processes.

**2. Sockets** _(course_slide Chapter_2_V7 #11)_  
Bullets: Socket = door · Shove the message out the door · Above: app developer; below: OS

A process sends messages into, and receives messages from, its socket. The slide compares a socket to a door. The sending process shoves the message out the door, and relies on the transport infrastructure on the other side of the door to deliver the message to the socket at the receiving process. The app developer controls everything above the socket, and the operating system controls the transport layer below it.

**3. Addressing processes** _(course_slide Chapter_2_V7 #12)_  
Bullets: Identifier = IP address + port · HTTP server: 80, mail server: 25 · 128.119.245.12, port 80

To receive messages, a process must have an identifier. Is the IP address of the host enough? No: many processes can be running on the same host. So the identifier includes both the host's IP address and a port number associated with the process. Examples are port 80 for an HTTP server and port 25 for a mail server. To send an HTTP message to the web server gaia.cs.umass.edu, the identifier is IP address 128.119.245.12 with port number 80.

**4. What an application-layer protocol defines** _(course_slide Chapter_2_V7 #13)_  
Bullets: Message types · Syntax · Semantics · Rules · Open (RFC) vs proprietary

An application-layer protocol defines four things. First, the types of messages exchanged, such as request and response. Second, the message syntax: what fields are in the messages, and how the fields are delineated. Third, the message semantics: the meaning of the information in the fields. Fourth, the rules for when and how processes send and respond to messages. Open protocols, such as HTTP and SMTP, are defined in RFCs and allow interoperability. Proprietary protocols, such as Skype's, are not.

**5. Summary: processes and sockets** _(none)_  
Bullets: 

Processes on different hosts communicate through sockets, the doors between the application and the transport layer. A process is identified by its host's IP address plus a port number. The application-layer protocol fixes the message types, their syntax and meaning, and the rules for sending them.

_Predict (before scene 3):_ Is a host's IP address enough to identify the process that should receive a message? → No: many processes run on the same host, so a port number is needed too.  
_Pause and think:_ Which port number does an HTTP server process usually use? → Port 80.

## Transport services for applications  (transport_for_apps, section 2.1)

**1. What an app needs from transport** _(course_slide Chapter_2_V7 #15)_  
Bullets: Data integrity · Timing · Throughput · Security

What transport service does an app need? There are four kinds of needs. Data integrity: some apps, such as file transfer and web transactions, require 100 percent reliable data transfer, while others, such as audio, can tolerate some loss. Timing: some apps, such as Internet telephony and interactive games, require low delay to be effective. Throughput: some apps, such as multimedia, require a minimum amount of throughput, while elastic apps make use of whatever throughput they get. Security: for example encryption and data integrity.

**2. Requirements of common apps** _(course_slide Chapter_2_V7 #16)_  
Bullets: File, email, Web: no loss, elastic · Real-time A/V: loss-tolerant, 100s ms · Stored A/V: few secs

The table lists common apps. File transfer, email, web documents and text messaging allow no loss, are elastic, and are not time sensitive. Real-time audio and video are loss-tolerant, need a throughput of 5 kbps to 1 Mbps for audio and 10 kbps to 5 Mbps for video, and are time sensitive, within 100s of milliseconds. Stored audio and video tolerate a delay of a few seconds. Interactive games are loss-tolerant, need a few kbps or more, and need 100s of milliseconds.

**3. TCP and UDP services** _(course_slide Chapter_2_V7 #18)_  
Bullets: TCP: reliable, flow + congestion control, connections · UDP: unreliable, no setup · Neither: timing, throughput, security

The Internet offers two transport protocols. TCP gives reliable transport between the sending and receiving process, flow control so the sender won't overwhelm the receiver, congestion control to throttle the sender when the network is overloaded, and it is connection-oriented: setup is required between the client and server processes. TCP does not provide timing, a minimum throughput guarantee, or security. UDP gives only unreliable data transfer: no reliability, flow control, congestion control, timing, throughput guarantee, security or connection setup. Why bother with UDP? Because it adds no setup delay and no throttling, which suits apps that tolerate loss.

**4. Apps and their protocols** _(course_slide Chapter_2_V7 #19)_  
Bullets: Email, Web, file transfer: over TCP · Streaming, telephony: TCP or UDP

The slide matches apps to their protocols. Email uses SMTP, remote terminal access uses Telnet, the Web uses HTTP, and file transfer uses FTP; all of them run over TCP. Streaming multimedia uses HTTP, as YouTube does, or RTP, over TCP or UDP. Internet telephony uses SIP, RTP or a proprietary protocol, as Skype does, usually over UDP.

**5. Securing TCP with TLS** _(course_slide Chapter_2_V7 #20)_  
Bullets: TCP, UDP: no encryption · TLS: encrypted TCP connection · Implemented in the app layer

Plain TCP and UDP have no encryption: cleartext passwords sent into a socket traverse the Internet in cleartext. Transport Layer Security, TLS, also known as Secure Sockets Layer, SSL, fixes this. It provides an encrypted TCP connection, data integrity, and end-point authentication. TLS is at the application layer: apps use TLS libraries that talk to TCP.

**6. Summary: transport for apps** _(none)_  
Bullets: 

Apps differ in what they need: data integrity, timing, throughput and security. TCP gives reliability, flow and congestion control over a connection; UDP gives a bare, unreliable service. Neither guarantees timing or throughput, and TLS adds encryption on top of TCP.

_Predict (before scene 3):_ An Internet telephony app tolerates some loss but needs low delay. Which transport protocol do you think it prefers? → UDP: it adds no connection setup and never throttles the sender.  
_Pause and think:_ Which services does TCP provide that UDP does not? → Reliable transfer, flow control, congestion control and connection setup.

## HTTP overview  (http_overview, section 2.2)

**1. Web pages and objects** _(course_slide Chapter_2_V7 #23)_  
Bullets: A page = base HTML + objects · Each object has a URL · URL = host name + path name

First, a review. A web page consists of objects. An object can be an HTML file, a JPEG image, a Java applet or an audio file. A web page consists of a base HTML file which includes several referenced objects. Each object is addressable by a URL. In www.someschool.edu/someDept/pic.gif, the host name is www.someschool.edu, and the path name is /someDept/pic.gif.

**2. HTTP: the Web's protocol** _(course_slide Chapter_2_V7 #24)_  
Bullets: Hypertext transfer protocol · Client: browser · Server: web server

HTTP, the hypertext transfer protocol, is the Web's application layer protocol. It follows the client server model. The client is a browser that requests, receives, and displays web objects, such as Firefox on a PC or Safari on an iPhone. The server is a web server, such as Apache, that sends objects in response to requests. Both use the HTTP protocol.

**3. HTTP uses TCP, and is stateless** _(course_slide Chapter_2_V7 #25)_  
Bullets: TCP connection to port 80 · Exchange HTTP messages · Close · Stateless

HTTP uses TCP. First, the client initiates a TCP connection, creating a socket, to the server on port 80. Second, the server accepts the TCP connection from the client. Third, HTTP messages are exchanged between the browser and the web server. Fourth, the TCP connection is closed. HTTP is stateless: the server maintains no information about past client requests.

**4. Summary: HTTP overview** _(none)_  
Bullets: 

A web page is a base HTML file plus referenced objects, each with its own URL. HTTP carries them between browsers and web servers over TCP, on port 80, and the server keeps no memory of past requests: HTTP is stateless.

_Predict (before scene 3):_ Does a web server remember what a client asked for in its previous HTTP request? → No: HTTP is stateless.  
_Pause and think:_ Which transport protocol and port does HTTP use? → TCP, port 80.

## Non-persistent and persistent HTTP  (persistent_http, section 2.2)

**1. Two kinds of HTTP connections** _(course_slide Chapter_2_V7 #26)_  
Bullets: Non-persistent: one object per connection · Persistent: many objects per connection

HTTP connections come in two kinds. With non-persistent HTTP, at most one object is sent over a TCP connection, and then the connection is closed, so downloading multiple objects requires multiple connections. Persistent HTTP keeps its TCP connection, and many objects travel over that one connection.

**2. Non-persistent HTTP, step by step** _(course_slide Chapter_2_V7 #27)_  
Bullets: 1: TCP connection, port 80 · 2: request with the URL · 3: response with the object

Suppose a user enters the URL of a page that contains text and references to 10 JPEG images. In step 1a, the HTTP client initiates a TCP connection to the HTTP server at www.someSchool.edu on port 80. In step 1b, the server, waiting for TCP connections on port 80, accepts the connection and notifies the client. In step 2, the client sends an HTTP request message, containing the URL, into the TCP connection socket. In step 3, the server receives the request, forms a response message containing the requested object, and sends it into its socket.

**3. Then the connection closes** _(course_slide Chapter_2_V7 #28)_  
Bullets: 4: server closes · 5: client parses the HTML · 6: repeat for each of 10 images

In step 4, the HTTP server closes the TCP connection. In step 5, the client receives the response containing the HTML file and displays it. Parsing the HTML file, it finds the 10 referenced JPEG objects. In step 6, steps 1 to 5 are repeated for each of the 10 JPEG objects: a new TCP connection for every image.

**4. Response time: 2 RTT plus transmission** _(course_slide Chapter_2_V7 #29)_  
Bullets: RTT: to the server and back · 1 RTT: TCP connection · 1 RTT: request and first bytes · 2RTT + transmission time

RTT, the round trip time, is the time for a small packet to travel from the client to the server and back. Non-persistent HTTP needs one RTT to initiate the TCP connection, and one RTT for the HTTP request and the first few bytes of the response to return. Then the file takes its transmission time. So the non-persistent HTTP response time is 2 RTT plus the file transmission time, for every object.

**5. Persistent HTTP** _(course_slide Chapter_2_V7 #31)_  
Bullets: Non-persistent: 2 RTT per object, OS overhead · Persistent: connection left open · Pipelined: as little as 1 RTT for all objects

Non-persistent HTTP has issues: it requires 2 RTTs per object, and the operating system has overhead for each TCP connection, so browsers often open parallel TCP connections to fetch the referenced objects. With persistent HTTP, the server leaves the connection open after sending a response, and the later HTTP messages between the same client and server are sent over the open connection. With pipelining, the client sends requests as soon as it meets a referenced object, so all the referenced objects can take as little as one RTT.

**6. Comparing the four cases** _(explainer:http_response_time ['100', '10', '0', '5'])_  
Bullets: Non-persistent: 2200 ms · 5 parallel: 600 ms · Persistent: 1200 ms · Pipelined: 300 ms

The figure compares the response times with an RTT of 100 milliseconds, a base file and 10 objects, and a transmission time of 0 milliseconds per object. Non-persistent, one at a time, takes 1 plus 10 times 2 RTT plus t, which is 2200 milliseconds. With 5 parallel connections, the objects come in 2 rounds, for 600 milliseconds. Persistent without pipelining needs one RTT plus t per object after the base file: 1200 milliseconds. Persistent with pipelining needs a single RTT for all the objects: 300 milliseconds.

**7. Pros and cons of persistent connections** _(course_slide Chapter_2_V7 #34)_  
Bullets: Less CPU and memory · Pipelining · Less congestion and latency · But: resources stay occupied

Persistent connections have five advantages: lower CPU and memory usage because there are fewer connections; HTTP pipelining of requests and responses; reduced network congestion, with fewer TCP connections; reduced latency in later requests, with no handshaking; and errors can be reported without closing the TCP connection. The disadvantage is that resources may be kept occupied even when they are not needed. Most modern browsers, such as Chrome and Firefox, use persistent connections.

**8. Summary: persistent vs non-persistent HTTP** _(none)_  
Bullets: 

Non-persistent HTTP opens a new TCP connection for every object and pays 2 RTT plus the transmission time each time. Persistent HTTP keeps one connection open, and with pipelining all the referenced objects can arrive in about one RTT.

_Predict (before scene 6):_ With an RTT of 100 ms and 10 objects, how long does non-persistent HTTP take, one object at a time? → (1 + 10) x 2 RTT = 2200 ms.  
_Pause and think:_ With persistent, pipelined HTTP, an RTT of 100 ms and 10 objects, what is the response time? → 2 RTT for the base file plus 1 RTT for all the objects: 300 ms.

## HTTP request and response messages  (http_messages, section 2.2)

**1. The HTTP request message** _(course_slide Chapter_2_V7 #38)_  
Bullets: ASCII: human-readable · Request line: GET /index.html HTTP/1.1 · Header lines · Blank line ends headers

There are two types of HTTP messages: request and response. The HTTP request message is in ASCII, a human-readable format. Its first line is the request line, such as GET /index.html HTTP/1.1, with the method, the URL and the version. Then come header lines, such as Host: www-net.cs.umass.edu, the User-Agent, the accepted languages, and Connection: keep-alive. A carriage return and a line feed character end each header, and one more pair of them marks the end of the header lines.

**2. The general format** _(course_slide Chapter_2_V7 #39)_  
Bullets: method, URL, version · Header: name, value · Entity body

In general, a request message has a request line with three fields separated by spaces: the method, the URL and the version. Then come the header lines, each with a header field name and its value. After the blank line comes the entity body, which carries data sent to the server.

**3. Uploading form input** _(course_slide Chapter_2_V7 #40)_  
Bullets: POST: input in the entity body · GET: input in the URL

A web page often includes form input. With the POST method, the input is uploaded to the server in the entity body. With the URL method, which uses GET, the input is uploaded in the URL field of the request line, as in www.somesite.com/animalsearch?monkeys&banana.

**4. Method types** _(course_slide Chapter_2_V7 #41)_  
Bullets: 1.0: GET, POST, HEAD · 1.1: + PUT, DELETE · PUT: client picks the URI

HTTP/1.0 has the methods GET, POST and HEAD. HEAD asks the server to leave the requested object out of the response. HTTP/1.1 adds PUT, which uploads a file in the entity body to the path given in the URL field, and DELETE, which deletes the file given in the URL field. PUT updates a resource on the server: it replaces whatever exists at the target URL. With PUT, the client decides which URI the resource gets; with POST, the server decides.

**5. The HTTP response message** _(course_slide Chapter_2_V7 #42)_  
Bullets: Status line: HTTP/1.1 200 OK · Header lines · Data: the requested file

The HTTP response message starts with a status line: the protocol, a status code and a status phrase, such as HTTP/1.1 200 OK. Header lines follow: the Date, the Server, Last-Modified, Content-Length: 2652, Keep-Alive, Connection: Keep-Alive, and the Content-Type, text/html. After the blank line comes the data, such as the requested HTML file. Connection: Keep-Alive is the instruction that keeps a single TCP connection open for multiple requests and responses.

**6. Status codes** _(course_slide Chapter_2_V7 #44)_  
Bullets: 200 OK · 301 Moved Permanently · 400 Bad Request · 404 Not Found · 505 Version Not Supported

The server's response begins with the status code. 200 OK means the request succeeded and the requested object is later in the message. 301 Moved Permanently means the object moved, and the new location is given by the Location header. 400 Bad Request means the server did not understand the request. 404 Not Found means the requested document is not on this server. 505 means the HTTP version is not supported.

**7. Summary: HTTP messages** _(none)_  
Bullets: 

HTTP messages are human-readable ASCII. A request has a request line with method, URL and version, header lines and an optional body. A response has a status line with a status code, header lines and the data. GET, POST, HEAD, PUT and DELETE are the methods, and codes like 200 and 404 report the outcome.

_Predict (before scene 6):_ A browser asks for a page that is not on the server. Which status code do you think comes back? → 404 Not Found.  
_Pause and think:_ Where does the POST method put the form input in the HTTP request message? → In the entity body.

## Cookies  (cookies, section 2.2)

**1. Keeping state with cookies** _(none)_  
Bullets: HTTP is stateless · Sites still want to remember users

HTTP is stateless: the server keeps no information about past requests. Yet many web sites want to remember their users, for example to keep a shopping cart. They do it with cookies.

**2. The four components** _(course_slide Chapter_2_V7 #45)_  
Bullets: 1. set-cookie in the response · 2. cookie in the next request · 3. Cookie file in the browser · 4. Back-end database

Cookies have four components: a set-cookie header line in the HTTP response, a cookie header line in the later HTTP requests, a cookie file kept on the user's host and managed by the user's browser, and a back-end database at the web site.

**3. A cookie in action** _(course_slide Chapter_2_V7 #46)_  
Bullets: Server creates ID 1678 · Response: set-cookie: 1678 · Requests: cookie: 1678 · Still known a week later

On the slide, the user's cookie file already holds ebay 8734. The user's browser sends a usual HTTP request to the Amazon server. The server creates the ID 1678 for the user, creates an entry for it in its back-end database, and answers with set-cookie: 1678. The browser adds amazon 1678 to the cookie file. From then on, each request the browser sends to Amazon carries 1678 too, and the server takes a cookie-specific action, using the database entry. One week later, the browser still sends cookie: 1678, and the server recognizes the user again.

**4. What cookies are used for** _(course_slide Chapter_2_V7 #47)_  
Bullets: Authorization, shopping carts, recommendations · HTTP messages carry state · Privacy: sites learn about you

Cookies can be used for authorization, shopping carts, recommendations, and user session state, as in web email. How is state kept? The protocol endpoints keep state at the sender and receiver over multiple transactions, and the HTTP messages carry the state in cookies. There is a privacy side too: cookies permit sites to learn a lot about you, and you may supply your name and email to the sites.

**5. Summary: cookies** _(none)_  
Bullets: 

Cookies give stateless HTTP a memory. The server sets an ID with set-cookie, the browser stores it and sends it back in every later request, and the server looks it up in its back-end database. That enables carts and logins, and also lets sites learn about you.

_Predict (before scene 3):_ After the server answers with set-cookie: 1678, what do you think the browser sends in its next request to the same site? → The header line cookie: 1678.  
_Pause and think:_ What are the four components of cookies? → A set-cookie header in the response, a cookie header in later requests, a cookie file in the browser, and a back-end database.

## Electronic mail: SMTP  (email, section 2.3)

**1. Electronic mail: three components** _(none)_  
Bullets: User agents · Mail servers with mailboxes · SMTP

Internet email has three major components: user agents, mail servers, and the Simple Mail Transfer Protocol, SMTP. A user agent, such as Outlook or Apple Mail, lets the user read, reply to, forward, save and compose messages. Each user has a mailbox on a mail server. A message travels from the sender's user agent to the sender's mail server, then to the recipient's mail server, where it is put in the recipient's mailbox.

**2. SMTP** _(none)_  
Bullets: Server to server · TCP, port 25 · Message queue, retry · 7-bit ASCII

SMTP transfers messages from the sender's mail server to the recipient's mail server. It uses TCP, on port 25, for reliable transfer. The mail server that sends acts as the SMTP client, and the receiving one acts as the SMTP server. SMTP normally sends a message directly, without intermediate mail servers. If the recipient's server is down, the message stays in the sender's message queue and is tried again later. SMTP is old: it requires message bodies in 7-bit ASCII.

**3. An SMTP dialogue** _(none)_  
Bullets: HELO · MAIL FROM and RCPT TO addresses · DATA ... . · QUIT

The textbook shows a dialogue between the SMTP client, crepes.fr, and the SMTP server, hamburger.edu. After the TCP connection is set up, the server says 220. The client says HELO, then MAIL FROM with the sender's address, then RCPT TO with the recipient's address. The server answers each with 250, OK. The client says DATA, sends the message, and ends it with a line containing only a period. Finally the client says QUIT, and the server answers 221 and closes the connection.

**4. SMTP compared with HTTP** _(none)_  
Bullets: HTTP: pull · SMTP: push · SMTP: 7-bit ASCII, one message

Both protocols transfer files over persistent TCP connections, but they differ. HTTP is mainly a pull protocol: the user pulls information from the server when convenient. SMTP is a push protocol: the sending server pushes the message to the receiving server. SMTP requires 7-bit ASCII, while HTTP has no such restriction. And HTTP puts each object in its own response message, while SMTP places all of a message's objects into one message.

**5. Mail formats and access protocols** _(none)_  
Bullets: Headers: From, To, Subject · Access: HTTP or IMAP · IMAP: folders on the server

A mail message has header lines, such as From:, To: and Subject:, then a blank line and the message body. SMTP cannot deliver mail to the recipient's user agent, because the agent is not always on; that last step is a pull. Mail access uses HTTP for web-based email and smartphone apps, or IMAP, the Internet Mail Access Protocol, for clients such as Outlook. IMAP lets the user keep messages in folders on the server.

**6. Summary: electronic mail** _(none)_  
Bullets: 

Email moves from the sender's user agent to its mail server, then over SMTP, a push protocol on TCP port 25, to the recipient's mail server. The recipient then pulls it with HTTP or IMAP. An SMTP session is a short dialogue of HELO, MAIL FROM, RCPT TO, DATA and QUIT.

_Predict (before scene 4):_ When you read your email in a browser, which protocol do you think brings the messages to you: SMTP or HTTP? → HTTP: SMTP only pushes mail between servers.  
_Pause and think:_ Is SMTP a push or a pull protocol? → A push protocol: the sending mail server pushes the message to the receiving one.

## Peer-to-peer file distribution  (p2p_file_distribution, section 2.5)

**1. Distributing a file** _(none)_  
Bullets: File of F bits, N peers · Server upload us, peer upload u · Slowest download dmin

How long does it take to distribute a large file of F bits from one server to N peers? The textbook compares the client-server architecture with the P2P architecture. The server uploads at rate us, peer i uploads at rate ui, and the slowest peer downloads at rate dmin. The distribution time is the time until all N peers have a copy.

**2. Client-server distribution time** _(none)_  
Bullets: Server sends N copies: NF/us · Slowest download: F/dmin · Grows linearly in N

In the client-server architecture, the server must send N copies of the file, which takes at least N F over us. And the slowest peer needs at least F over dmin to download it. So the distribution time is the larger of N F over us and F over dmin. It grows linearly with N: ten times as many peers take ten times as long.

**3. P2P distribution time** _(none)_  
Bullets: One copy from the server: F/us · Total upload: us + sum of ui · Peers add capacity

In P2P, the server still uploads the file once: F over us. The slowest peer still needs F over dmin. But now every peer uploads too: the total upload rate is us plus the sum of the peers' upload rates, and N F bits must be uploaded in total. So the distribution time is the largest of F over us, F over dmin, and N F over us plus the sum of the ui. Each new peer brings new demand, and also new upload capacity.

**4. Worked example: 100 peers** _(none)_  
Bullets: Client-server: 50000 s · P2P: 11538.5 s

Take a file of 15 gigabits, that is 15000 megabits, a server upload rate of 30 Mbps, a peer upload rate of 1 Mbps, and a download rate of 2 Mbps, with 100 peers. Client-server: N F over us is 50000 seconds, and F over dmin is 7500 seconds, so the distribution time is 50000 seconds. P2P: N F divided by us plus N u is 11538.5 seconds, F over us is 500, and F over dmin is 7500, so the distribution time is 11538.5 seconds.

**5. BitTorrent** _(none)_  
Bullets: Torrent, tracker, 256 KB chunks · Rarest first · Tit-for-tat: top 4, optimistic unchoke

BitTorrent is a popular P2P protocol for file distribution. The peers sharing a file form a torrent, and they trade the file in chunks of 256 kilobytes. A tracker keeps the list of peers in the torrent. A new peer asks for the rarest chunks first, so rare chunks spread quickly. It sends chunks to the 4 peers currently sending to it at the highest rate, and every 10 seconds it optimistically unchokes one more peer at random. This tit-for-tat rewards peers that upload.

**6. Summary: P2P file distribution** _(none)_  
Bullets: 

Client-server distribution time grows linearly with the number of peers, because the server must upload every copy. In P2P, each peer also uploads, so capacity grows with demand. BitTorrent makes this work with chunks, a tracker, rarest first and tit-for-tat.

_Predict (before scene 4):_ With 100 peers, which do you expect to distribute the file faster: client-server or P2P? → P2P: 11538.5 s against 50000 s.  
_Pause and think:_ In BitTorrent, which chunks does a peer ask for first? → The rarest chunks among its neighbours.

## Video streaming and CDNs  (video_streaming_cdn, section 2.6)

**1. Video traffic** _(none)_  
Bullets: Images at a constant rate · Compressed: several bit rates · Throughput >= bit rate

Streaming video is the largest share of Internet traffic. A video is a sequence of images, displayed at a constant rate, such as 24 or 30 images per second. Video can be compressed, trading quality for bit rate, so the same video comes in several versions, from about 100 kbps to over 3 Mbps for high definition. The most important performance measure is the average end to end throughput: it must be at least the video's bit rate.

**2. HTTP streaming and DASH** _(none)_  
Bullets: HTTP streaming: one encoding · DASH: several versions, chunks · Manifest file; client picks the rate

In HTTP streaming, the video is a file on an HTTP server, fetched with a GET request; the client buffers the bytes and plays them once the buffer has enough. But every client gets the same encoding, whatever its bandwidth. DASH, Dynamic Adaptive Streaming over HTTP, fixes this. The video is encoded into several versions, cut into chunks of a few seconds. A manifest file gives the URL of each version. The client measures its bandwidth and asks for each chunk at the highest rate it can sustain.

**3. Content distribution networks** _(none)_  
Bullets: One data center: single point of failure · CDN: copies in many places · Enter deep vs bring home

One giant data center for all the videos would be a single point of failure, far from many clients, and would send the same popular video over the same links again and again. So companies use content distribution networks, CDNs, that copy the content to servers in many places. Enter deep puts servers inside access ISPs, close to users, as Akamai does. Bring home puts larger clusters at a smaller number of Internet exchange points.

**4. How a CDN redirects a request** _(none)_  
Bullets: DNS redirects to the CDN · CDN's DNS picks a server · Closest or measured cluster

How does a request reach a nearby CDN server? With DNS. The user clicks a video link, and the local DNS server asks the video site's authoritative DNS server. That server answers with a host name in the CDN's domain, so the query goes on to the CDN's own authoritative DNS server, which returns the IP address of a suitable CDN server. Choosing the cluster is the CDN's strategy: the geographically closest cluster, or one chosen from real-time measurements of delay and loss.

**5. Summary: video streaming and CDNs** _(none)_  
Bullets: 

Streaming needs a throughput at least as high as the video's bit rate. DASH lets the client pick the rate chunk by chunk from a manifest, and CDNs bring copies close to the users, with DNS sending each request to a good cluster.

_Predict (before scene 3):_ Why not serve all the videos from one giant data center? → It would be a single point of failure, far from many clients, and would send the same video over the same links again and again.  
_Pause and think:_ In DASH, who decides which bit rate each chunk of the video is fetched at? → The client, from its measured bandwidth.

## Socket programming  (socket_programming, section 2.7)

**1. Socket programming** _(none)_  
Bullets: Client and server programs · UDP: independent packets · TCP: reliable byte stream

A network application is a pair of programs, a client and a server, that talk through sockets. The developer chooses the transport protocol: UDP, which sends independent packets, or TCP, which gives a reliable byte stream over a connection. The textbook writes the same app both ways: the client sends a line of text, and the server answers.

**2. UDP sockets** _(none)_  
Bullets: No connection · Address on every packet · sendto / recvfrom

With UDP there is no connection. The sender attaches the destination's IP address and port number to each packet, and the receiver reads them from each packet it receives. The UDP client creates a socket with SOCK DGRAM, and calls sendto with the message and the server's address. The UDP server binds its socket to its port, then waits in recvfrom; each message comes with the client's address, which the server uses to send the answer back.

**3. A TCP server and client** _(course_slide Chapter_2_V7 #70)_  
Bullets: bind, listen, accept · connect · recv / sendall

With TCP, the client and server first set up a connection. The slide's server, written in Python, creates a socket with AF INET and SOCK STREAM, binds it to host 127.0.0.1 and port 65432, and calls listen. Then accept waits for a client and returns a new connection socket for it. The client creates its own socket and calls connect with the same host and port. After that, the server receives data with recv, up to 1024 bytes at a time, and sends it back with sendall, until the client closes the connection.

**4. Welcoming socket and connection socket** _(none)_  
Bullets: Welcoming socket: listens · accept: one connection socket per client

A TCP server has two kinds of sockets. The welcoming socket is the one it listens on: every client first knocks on it. For each client that connects, accept creates a new connection socket, dedicated to that client. So a server can serve many clients at the same time, each over its own connection socket, while the welcoming socket keeps waiting for new ones.

**5. Summary: socket programming** _(none)_  
Bullets: 

UDP apps send each packet with its destination address, using sendto and recvfrom, with no connection. TCP apps connect first: the server binds, listens and accepts on a welcoming socket, gets one connection socket per client, and both sides then send and receive a reliable byte stream.

_Predict (before scene 3):_ In the TCP echo server, what does accept return when a client connects? → A new connection socket dedicated to that client.  
_Pause and think:_ Which socket calls does a UDP client use to send and receive? → sendto and recvfrom, with no connection.
