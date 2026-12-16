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

**5. Gnutella: a P2P example** _(course_slide Chapter_2_V7 #9)_  
Bullets: Napster: one client, central servers · Gnutella: many clients, no server · Ping / Pong: discover hosts · Query / Query Hit: search · Push / Get: file data

Gnutella is a P2P example. The original Napster had one piece of client software, used to reach the Napster servers. Gnutella has no such server, and dozens of clients exist, such as BearShare, Gnucleus, LimeWire, Morpheus, WinMX and XoloX. Peers talk with five kinds of descriptors. Ping is used to actively discover hosts on the network, and Pong is the response to a Ping. Query is the primary mechanism for searching the distributed network, and Query Hit is the response to a Query. Push and Get let a servent, a peer that is both server and client, contribute or receive file data.

**6. Summary: application architectures** _(none)_  
Bullets: 

Network apps run only on end systems. In the client-server architecture, clients talk to an always-on server with a permanent address. In the P2P architecture, peers serve each other directly, which scales by itself but is complex to manage. Gnutella peers find each other with Ping and Pong, and search with Query and Query Hit.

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

**5. Well-known port numbers** _(course_slide Chapter_2_V7 #14)_  
Bullets: FTP 20, 21 · SSH 22 · SMTP 25 · DNS 53 (UDP) · HTTP 80 · HTTPS 443 · Header: source and destination ports · netstat: ports in use

Servers of common protocols wait on well-known port numbers. In the slide's table, FTP uses ports 20 and 21, SSH 22, Telnet 23 and SMTP 25, all over TCP. DNS uses port 53 and TFTP port 69, over UDP. HTTP uses 80, POP3 110, IMAP4 143 and HTTPS 443, over TCP. The port numbers travel in every segment: the TCP header and the UDP header both start with a 16-bit source port and a 16-bit destination port. The command netstat lists the ports in use on a computer, with each connection's local and foreign address and its state, such as LISTENING or ESTABLISHED.

**6. Summary: processes and sockets** _(none)_  
Bullets: 

Processes on different hosts communicate through sockets, the doors between the application and the transport layer. A process is identified by its host's IP address plus a port number, and common servers wait on well-known ports, such as 80 for HTTP. The application-layer protocol fixes the message types, their syntax and meaning, and the rules for sending them.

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

**6. The TLS handshake** _(anim_message_exchange:tls)_  
Bullets: TCP: SYN, SYN ACK, ACK · Client Hello · Server Hello, Certificate · Key exchange, then Finished

The slide's timeline shows TLS starting only after TCP. The client sends SYN. The server answers with SYN ACK. The client's ACK opens the TCP connection. Then the TLS handshake begins: the client sends Client Hello. The server answers with Server Hello, its Certificate, and Server Hello Done. The client sends Client Key Exchange, and both sides generate the keys. Next come the client's Cipher Exchange and Finished messages. Last, the server's own Finished message confirms the keys, and from then on the data travels encrypted.

**7. Zoom's transport choices** _(course_slide Chapter_2_V7 #17)_  
Bullets: Audio and video: UDP, port 8801 · Data and control: TCP, port 443 · SIP and H.323 for rooms

The slide gives a real app's choices, from a student's note. Zoom mainly uses UDP to carry real-time audio and video, on port 8801, for speed. It relies on TCP, on port 443, for reliable data and for control. It also supports SIP and H.323 to connect meeting rooms, and it encrypts everything to keep meetings private.

**8. Summary: transport for apps** _(none)_  
Bullets: 

Apps differ in what they need: data integrity, timing, throughput and security. TCP gives reliability, flow and congestion control over a connection; UDP gives a bare, unreliable service. Neither guarantees timing or throughput, and TLS adds encryption on top of TCP, after its own handshake. Zoom shows both at work: UDP for its media, TCP for its control.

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

**5. Non-persistent with parallel connections** _(course_slide Chapter_2_V7 #30)_  
Bullets: Two types: without and with parallel · Each object: 2 RTT · Base file first, then objects together

Non-persistent HTTP comes in two types: without parallel connections, as so far, and with parallel connections. With parallel connections, each object still takes two RTT, assuming no window limit: one for the TCP connection and one for the HTTP request and the file. The figure shows the base file first, after its two RTT. Then the browser opens several TCP connections at once and requests the referenced objects over them together, so they all arrive after two more RTT.

**6. Persistent HTTP** _(course_slide Chapter_2_V7 #31)_  
Bullets: Non-persistent: 2 RTT per object, OS overhead · Persistent: connection left open · Later messages use the open connection

Non-persistent HTTP has issues: it requires 2 RTTs per object, and the operating system has overhead for each TCP connection, so browsers often open parallel TCP connections to fetch the referenced objects. With persistent HTTP, the server leaves the connection open after sending a response, and the later HTTP messages between the same client and server are sent over the open connection. The client sends requests as soon as it meets a referenced object.

**7. Without and with pipelining** _(course_slide Chapter_2_V7 #32)_  
Bullets: Both: 2 RTT for connection and base file · Non-pipelined: 1 RTT per object · Pipelined: 1 RTT for all objects

Persistent HTTP also comes in two types. In a non-pipelined connection, we first establish the connection and get the base file, which takes two RTT. Then we send the objects one by one, and each takes 1 RTT: no new TCP connection is required for each object. In a pipelined connection, after the same two RTT, the client sends all its requests back to back, so all the objects take 1 RTT together, assuming no window limit.

**8. The formulas: non-persistent** _(course_slide Chapter_2_V7 #35)_  
Bullets: Serial: 2RTT + Tbase + N(2RTT + Tobj) · n parallel: rounds = ceil(N/n) · 2RTT + Tbase + ceil(N/n)(2RTT + Tobj)

The handwritten notes turn this into formulas, with N objects, Tbase the transmission time of the base file, and Tobj that of one object. Non-persistent, one object at a time: T equals 2 RTT plus Tbase, plus N times 2 RTT plus Tobj. With n parallel connections, the objects come in N over n rounds, rounded up: T equals 2 RTT plus Tbase, plus the rounded-up N over n times 2 RTT plus Tobj. The notes assume that each parallel connection gets the full transmission rate.

**9. The formulas: persistent** _(course_slide Chapter_2_V7 #37)_  
Bullets: No pipelining: 2RTT + Tbase + N(RTT + Tobj) · Pipelined: 2RTT + Tbase + RTT + N Tobj

For persistent HTTP, the first part is the same: 2 RTT plus Tbase for the connection and the base file. Without pipelining, each object then takes one RTT plus Tobj, so T equals 2 RTT plus Tbase, plus N times RTT plus Tobj. Pipelined, the total is the base file's share, one more RTT for all the requests together, and N times Tobj.

**10. Comparing the four cases** _(explainer:http_response_time ['100', '10', '0', '5'])_  
Bullets: Non-persistent: 2200 ms · 5 parallel: 600 ms · Persistent: 1200 ms · Pipelined: 300 ms

The figure compares the response times with an RTT of 100 milliseconds, a base file and 10 objects, and a transmission time of 0 milliseconds per object. Non-persistent, one at a time, takes 1 plus 10 times 2 RTT plus t, which is 2200 milliseconds. 5 parallel connections need 2 rounds: 600 milliseconds. Persistent without pipelining needs one RTT plus t per object after the base file: 1200 milliseconds. Persistent with pipelining needs a single RTT for all the objects: 300 milliseconds.

**11. Pipelining measured** _(course_slide Chapter_2_V7 #33)_  
Bullets: Old protocol: slowest · Long-lived connections: faster · Pipelining: up to 2x faster with 10 images

The slide's measurements, from a study of P-HTTP, show the gain. The latency grows with the number of inlined images for all three versions: the old protocol, long-lived connections, and the new protocol with pipelining. With an RTT of about 70 milliseconds, a bottleneck bandwidth of 1.5 megabits per second and images of 2544 bytes, pipelining is up to twice as fast as the old protocol, with 10 images.

**12. KeepAlive off and on** _(course_slide Chapter_2_V7 #43)_  
Bullets: Off: a new hello for every request · On: one hello, then index.php and style.css · Saves the connection setup

The slide shows the same two requests with KeepAlive off and on. With KeepAlive off, the browser and the server say hello first, the TCP connection setup, then the browser asks for index.php and gets it. For style.css, the browser must say hello again: a new connection. With KeepAlive on, after the one hello, the first request gets index.php and the second request gets style.css over the same connection, without a new handshake.

**13. Pros and cons of persistent connections** _(course_slide Chapter_2_V7 #34)_  
Bullets: Less CPU and memory · Pipelining · Less congestion and latency · But: resources stay occupied

Persistent connections have five advantages: lower CPU and memory usage because there are fewer connections; HTTP pipelining of requests and responses; reduced network congestion, with fewer TCP connections; reduced latency in later requests, with no handshaking; and errors can be reported without closing the TCP connection. The disadvantage is that resources may be kept occupied even when they are not needed. Most modern browsers, such as Chrome and Firefox, use persistent connections.

**14. Summary: persistent vs non-persistent HTTP** _(none)_  
Bullets: 

Non-persistent HTTP opens a new TCP connection for every object and pays 2 RTT plus the transmission time each time; parallel connections fetch several objects in the same 2 RTT. Persistent HTTP keeps one connection open: one RTT per object without pipelining, and with pipelining all the referenced objects can arrive in about one RTT.

_Predict (before scene 10):_ With an RTT of 100 ms and 10 objects, how long does non-persistent HTTP take, one object at a time? → (1 + 10) x 2 RTT = 2200 ms.  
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

**7. HEAD, then GET, on one connection** _(course_slide Chapter_2_V7 #58)_  
Bullets: HEAD: header lines only · GET: header lines and the HTML · Keep-Alive: timeout=5, max=100, then max=99

The slide shows two real requests on one connection to host.test, both with Connection: keep-alive. The first is HEAD / HTTP/1.1. Its response, HTTP/1.1 200 OK, has only header lines, such as the Date, the Server and Keep-Alive: timeout=5, max=100, and no body. The second request is GET / HTTP/1.1. Its response carries Content-Length: 271 and the HTML itself. Its Keep-Alive line now says max=99: the server counts down the requests still allowed on this connection, and closes it after 5 idle seconds.

**8. A 401 Unauthorized response** _(course_slide Chapter_2_V7 #59)_  
Bullets: 401 Unauthorized · WWW-Authenticate: NTLM · Keep-Alive: timeout=300, max=99

Not every response carries the object. The slide's response starts with HTTP/1.1 401 Unauthorized: the server needs the client to authenticate first. The header line WWW-Authenticate: NTLM names the authentication method. The connection still stays open, with Keep-Alive: timeout=300, max=99, and the marked line, Proxy-Support: Session-Based-Authentication, says the authentication holds for the whole connection.

**9. Summary: HTTP messages** _(none)_  
Bullets: 

HTTP messages are human-readable ASCII. A request has a request line with method, URL and version, header lines and an optional body. A response has a status line with a status code, header lines and the data. GET, POST, HEAD, PUT and DELETE are the methods, codes like 200, 401 and 404 report the outcome, and the Keep-Alive header says how long and for how many requests the connection stays open.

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

**5. A simple cookie example** _(course_slide Chapter_2_V7 #48)_  
Bullets: Form: uname and pass fields · POST to CookieController · Answer: set-cookie · Later requests: cookie

The slide's simple cookie example starts from a login page. Its HTML form has a text field named uname for the username and a password field named pass, and its action sends them to CookieController with the POST method. In the browser, at localhost:8080/servlet-cookie, the user types the username candid and a password, then clicks Login. The controller on the server checks them and answers with a set-cookie header line, so every later request from this browser carries the cookie, and the site remembers that the user has logged in.

**6. Summary: cookies** _(none)_  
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

**3. An SMTP dialogue: greeting and addresses** _(anim_message_exchange:smtp)_  
Bullets: 220, then HELO · MAIL FROM: the sender · RCPT TO: the recipient · Each answered with 250

The textbook's dialogue runs between the SMTP client crepes.fr and the SMTP server hamburger.edu, once the TCP connection is set up. The server opens with 220 hamburger.edu. The client says HELO crepes.fr. The server answers 250 Hello crepes.fr, pleased to meet you. The client gives the sender with MAIL FROM alice at crepes.fr. The server answers 250, Sender ok. The client gives the recipient with RCPT TO bob at hamburger.edu. The server answers 250, Recipient ok.

**4. An SMTP dialogue: the message** _(anim_message_exchange:smtp_data)_  
Bullets: DATA, then 354 · The message · A line with only a period · QUIT, then 221

Then comes the message itself. The client says DATA. The server answers 354: enter the mail, and end it with a period on a line by itself. The client sends the message, Do you like ketchup? How about pickles? Then it sends a line with only a period. The server answers 250, message accepted for delivery. The client says QUIT. The server answers 221 and closes the connection.

**5. SMTP compared with HTTP** _(none)_  
Bullets: HTTP: pull · SMTP: push · SMTP: 7-bit ASCII, one message

Both protocols transfer files over persistent TCP connections, but they differ. HTTP is mainly a pull protocol: the user pulls information from the server when convenient. SMTP is a push protocol: the sending server pushes the message to the receiving server. SMTP requires 7-bit ASCII, while HTTP has no such restriction. And HTTP puts each object in its own response message, while SMTP places all of a message's objects into one message.

**6. Mail formats and access protocols** _(none)_  
Bullets: Headers: From, To, Subject · Access: HTTP or IMAP · IMAP: folders on the server

A mail message has header lines, such as From:, To: and Subject:, then a blank line and the message body. SMTP cannot deliver mail to the recipient's user agent, because the agent is not always on; that last step is a pull. Mail access uses HTTP for web-based email and smartphone apps, or IMAP, the Internet Mail Access Protocol, for clients such as Outlook. IMAP lets the user keep messages in folders on the server.

**7. Summary: electronic mail** _(none)_  
Bullets: 

Email moves from the sender's user agent to its mail server, then over SMTP, a push protocol on TCP port 25, to the recipient's mail server. The recipient then pulls it with HTTP or IMAP. An SMTP session is a short dialogue of HELO, MAIL FROM, RCPT TO, DATA and QUIT.

_Predict (before scene 6):_ When you read your email in a browser, which protocol do you think brings the messages to you: SMTP or HTTP? → HTTP: SMTP only pushes mail between servers.  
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

**4. Worked example: 100 peers** _(explainer:file_distribution ['15', '30', '2', '1', '100'])_  
Bullets: Client-server: 50000 s · P2P: 11538.5 s · Client-server grows linearly in N · P2P levels off

Take a file of 15 gigabits, that is 15000 megabits, a server upload rate of 30 Mbps, a peer upload rate of 1 Mbps, and a download rate of 2 Mbps, with 100 peers. Client-server: N F over us is 50000 seconds, and F over dmin is 7500 seconds, so the distribution time is 50000 seconds. P2P: N F divided by us plus N u is 11538.5 seconds, F over us is 500, and F over dmin is 7500, so the distribution time is 11538.5 seconds. The figure draws both against N, the number of peers: the client-server line keeps climbing linearly, while the P2P curve levels off, because every new peer brings upload capacity.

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

**4. How a CDN redirects a request** _(anim_message_exchange:cdn)_  
Bullets: NetCinema DNS hands over to KingCDN · KingCDN DNS picks a server · GET, then manifest and chunks

How does a request reach a nearby CDN server? With DNS, in the textbook's example: NetCinema's videos are served by the CDN company KingCDN. The user clicks a link to video.netcinema.com, and the user's host asks its local DNS server where video.netcinema.com is. That query is relayed to NetCinema's authoritative server. Instead of an address, that server answers with a host name in KingCDN's domain, a1105.kingcdn.com. So a second query enters KingCDN's private name system. KingCDN's DNS answers with the IP address of one of its content servers. That address is forwarded back to the requesting machine. The host sends an HTTP GET for the video to the KingCDN server. The server sends the manifest file, then the video in chunks.

**5. Choosing a cluster** _(none)_  
Bullets: Geographically closest · Or real-time delay and loss measurements

Choosing the cluster is the CDN's own strategy. The simplest assigns the client to the geographically closest cluster, but closest in distance is not always closest in the network. So CDNs also take real-time measurements of delay and loss between their clusters and the local DNS servers, and send each client to the cluster that performs best.

**6. Summary: video streaming and CDNs** _(none)_  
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
Bullets: Server: bind, listen, accept · Loop: recv, then sendall · Client: connect, sendall, recv

With TCP, the client and server first set up a connection. The slide's server, written in Python, creates a socket with AF INET and SOCK STREAM, binds it to host 127.0.0.1 and port 65432, and calls listen. Then accept waits for a client. In its loop, the server receives data with recv, up to 1024 bytes at a time, and sends it back with sendall; when recv returns no data, the loop ends. The client creates its own socket, calls connect with the same host and port, reads a message typed by the user, sends it with sendall, and prints what recv brings back.

**4. The echo on the network** _(anim_message_exchange:tcp_echo)_  
Bullets: connect: SYN, SYNACK, ACK · Message to the server · Same bytes back · close

On the network, the client's connect call starts the TCP handshake with a SYN to port 65432. The server's TCP answers with SYNACK, and accept hands the program a socket for this client. The client's ACK completes the connection. The client's sendall carries the typed message to the server. The server's sendall carries the same bytes back. Finally the client closes the connection, so the server's next recv returns nothing.

**5. Welcoming socket and connection socket** _(none)_  
Bullets: Welcoming socket: listens · accept: one connection socket per client

A TCP server has two kinds of sockets. The welcoming socket is the one it listens on: every client first knocks on it. For each client that connects, accept creates a new connection socket, dedicated to that client. So a server can serve many clients at the same time, each over its own connection socket, while the welcoming socket keeps waiting for new ones.

**6. Summary: socket programming** _(none)_  
Bullets: 

UDP apps send each packet with its destination address, using sendto and recvfrom, with no connection. TCP apps connect first: the server binds, listens and accepts on a welcoming socket, gets one connection socket per client, and both sides then send and receive a reliable byte stream.

_Predict (before scene 3):_ In the TCP echo server, what does accept return when a client connects? → A new connection socket dedicated to that client.  
_Pause and think:_ Which socket calls does a UDP client use to send and receive? → sendto and recvfrom, with no connection.

## Web caching delay problem (P9)  (web_caching_problem, section 2.2)

**1. The problem: P9** _(course_slide Chapter_2_V7 #61)_  
Bullets: L = 850,000 bits, R = 15 Mbps · beta = 16 requests/s · Internet delay: 3 s · Access delay = delta/(1 - delta beta)

Problem P9 uses the institutional network of Figure 2.12. The average object size is L equal to 850,000 bits, and the access link rate is R equal to 15 Mbps. The institution's browsers send beta equal to 16 requests per second to the origin servers, and the Internet delay, from the router on the Internet side until the response returns, is 3 seconds on average. The total response time is the average access delay plus the Internet delay, and the access delay is delta over 1 minus delta beta, where delta is the average time to send one object over the access link.

**2. (a) Without a cache** _(course_slide Chapter_2_V7 #62)_  
Bullets: delta = L/R = 0.0567 s · delta beta = 0.907 · Access delay = about 0.6 s · Total = about 3.6 s

First, delta, the time to send one object of 850000 bits at 15 Mbps: L over R is 0.0567 seconds. The traffic intensity on the link is delta beta: 16 requests per second times 0.0567 seconds is 0.907. So the average access delay is 0.0567 over 1 minus 0.907, about 0.6 seconds. The total average response time is the access delay plus the 3 seconds of Internet delay: about 3.6 seconds.

**3. (b) With a cache** _(course_slide Chapter_2_V7 #63)_  
Bullets: Intensity: 0.4 x 0.907 · Miss: 0.089 + 3 = 3.089 s · Average: 0.4 x 3.089 = 1.24 s

Now a cache in the institutional LAN has a miss rate of 0.4. The 60 percent of requests that hit are answered inside the institution, in about 0 seconds, so the traffic intensity on the access link drops by 60 percent, to 0.4 times 0.907. A miss now waits 0.0567 over 1 minus 0.4 times 0.907, that is 0.089 seconds, at the access link, so a miss takes 0.089 plus 3, 3.089 seconds. On average: 0.6 times 0, plus 0.4 times 3.089, is 1.24 seconds.

**4. Both cases compared** _(explainer:access_delay ['850000', '15M', '16', '3', '0.4'])_  
Bullets: No cache: 3.61 s · A miss: 3.089 s · Average with the cache: 1.24 s

The figure puts the cases side by side. Without a cache, every request crosses an access link that is 0.907 busy, and the response takes 3.61 seconds. With the cache, a miss takes 3.089 seconds, a bit more than the Internet delay alone, because the access link is now only 0.363 busy. Averaged with the hits, the response time falls to 1.24 seconds.

**5. Summary: the web caching delay problem** _(none)_  
Bullets: 

The access delay is delta over 1 minus delta beta, and it explodes as the traffic intensity delta beta nears 1. At 0.907, the link adds about 0.61 seconds. A cache that answers 60 percent of the requests cuts the intensity to 0.363, so even the misses are faster, and the average response time drops from about 3.61 to 1.24 seconds.

_Predict (before scene 3):_ With the cache, do the requests that miss also get faster? → Yes: fewer requests cross the access link, so its intensity drops from 0.907 to 0.363 and a miss waits only 0.089 s there.  
_Pause and think:_ What is the traffic intensity on the access link without the cache? → delta beta = 16 x 0.0567 = 0.907.

## Web page download time problem (P10)  (http_timing_problem, section 2.2)

**1. The problem: P10** _(course_slide Chapter_2_V7 #65)_  
Bullets: 1 document: 1 KB · 5 images: 50 KB each · R = 1 Mbps, RTT = 100 ms · Cases (a) to (d)

Problem P10 asks how long a web page takes. The page is one document of 1 kilobyte, which is 8 times 10 to the 3 bits, and five images of 50 kilobytes each, 4 times 10 to the 5 bits. The download rate R is 1 Mbps and the RTT is 100 milliseconds. No DNS query is needed, and the request line and headers are negligible. There are four cases: non-persistent HTTP with serial connections, non-persistent with two parallel connections, non-persistent with six parallel connections, and persistent HTTP with one connection.

**2. The transmission times** _(none)_  
Bullets: Tbase = 8 ms · Tobj = 400 ms · RTT = 100 ms

Every case uses two transmission times. The base document takes Tbase, 8 times 10 to the 3 bits over 10 to the 6 bits per second: 8 milliseconds. Each image takes Tobj, 4 times 10 to the 5 bits over 10 to the 6 bits per second: 400 milliseconds. One RTT is 100 milliseconds, so a new TCP connection plus a request costs 2 RTT, 600 minus 400, that is 200 milliseconds.

**3. (a) Non-persistent, serial** _(course_slide Chapter_2_V7 #66)_  
Bullets: Base: 2RTT + Tbase · Each image: 2RTT + Tobj · T = 3.208 s

Non-persistent HTTP, one connection at a time: the base file costs 2 RTT plus Tbase. Then each of the five images needs its own connection, 2 RTT plus Tobj. With the slide's numbers: 2 times 100 milliseconds plus Tbase, then 5 times the sum of 2 times 100 milliseconds and Tobj, which is 3.208 seconds.

**4. (b) Two parallel connections** _(none)_  
Bullets: Rounds: ceil(5/2) = 3 · T = 208 + 3 x 600 · T = 2.008 s

With two parallel connections, the five images come in rounds of two: 5 over 2, rounded up, is 3 rounds. Each round costs 2 RTT plus Tobj, 600 milliseconds, as the notes assume that each connection gets the full rate. So T is 208 plus 3 times 600: 2008 milliseconds, or 2.008 seconds.

**5. (c) Six parallel connections** _(none)_  
Bullets: One round: 6 >= 5 images · T = 208 + 600 · T = 0.808 s

With six parallel connections, all five images fit in one round. So T is 208 for the base file plus one round of 600: 808 milliseconds, or 0.808 seconds. More connections than images gain nothing more: one round is the minimum.

**6. (d) Persistent, no pipelining** _(none)_  
Bullets: Each image: RTT + Tobj = 500 ms · T = 208 + 5 x 500 · T = 2.708 s

Persistent HTTP keeps one connection. Without pipelining, after the base file, each image needs one RTT for its request plus Tobj, 500 milliseconds, with no new connection. So T is 208 plus 5 times 500: 2708 milliseconds, or 2.708 seconds. The handwritten notes charge 2 RTT per image here; the suggested solution and slide 32 use one RTT, and so does this video.

**7. (d) Persistent, with pipelining** _(explainer:http_response_time ['100', '5', '400', '2', '8'])_  
Bullets: Images: RTT + 5 Tobj · T = 2.308 s · Serial 3208 · parallel 2008 ms · Persistent 2708 · pipelined 2308 ms

With pipelining, the browser sends all five requests at once, so the images cost one RTT plus 5 times Tobj: 100 plus 2000 milliseconds. T is 208 plus that: 2308 milliseconds, or 2.308 seconds. The figure lines up four of the cases: 3208 milliseconds non-persistent and serial, 2008 with two parallel connections, 2708 persistent without pipelining, and 2308 with pipelining.

**8. Summary: the web page download problem** _(none)_  
Bullets: 

Each new TCP connection costs an RTT, and each request another. Non-persistent and serial, the page takes 3.208 seconds; two parallel connections cut it to 2.008, and six to 0.808. Persistent without pipelining takes 2.708 seconds, and with pipelining 2.308. Here the 400 millisecond images dominate, so the RTTs saved matter less than the transmissions.

_Predict (before scene 4):_ Two parallel connections or one persistent connection without pipelining: which gets this page faster? → Two parallel connections, in the course's model: 2.008 s against 2.708 s, because each round fetches two images at once.  
_Pause and think:_ How long does one image take over a persistent connection without pipelining? → RTT + Tobj = 500 ms.

## Chapter 2 suggested questions  (ch2_suggested_questions, section 2.2)

**1. Question 1: what a web cache saves** _(none)_  
Bullets: Content closer to the user · Cached objects: no access link · All objects: less traffic on links

The first suggested question asks how web caching reduces the delay of a requested object, and whether it helps all objects or only some. A web cache brings the content closer to the user, possibly onto the same LAN as the user's host, so a cached object arrives without crossing the access link. And caching reduces the delay for all objects, even the objects that are not cached, because it reduces the traffic on the links they share.

**2. Question 2: true or false** _(none)_  
Bullets: a) One request, four responses: false · b) Two pages, one persistent connection: true · c) Two requests in one segment: false · d) Date: = last modified: false · e) Never an empty body: false

The second question has five statements, and all but one are false. A page of text and three images takes four requests and four responses, not one request: false. Two distinct web pages from the same server can be sent over the same persistent connection: true. With non-persistent connections, one TCP segment cannot carry two distinct HTTP requests, since each connection carries only one request: false. The Date: header gives when the response was created, not when the object was last modified; that is the Last-Modified: header: false. And a response can have an empty body, as the response to a HEAD request does: false.

**3. Question 3: reading a response, (a) to (c)** _(none)_  
Bullets: 200 OK: found · Date: Tue, 07 Mar 2008 12:39:45 GMT · Last-Modified: Sat, 10 Dec 2005 · Content-Length: 3874 bytes

The third question gives a server's reply and asks what it tells. The status line, HTTP/1.1 200 OK, says that the server found the document. The Date: line says the reply was provided on Tuesday, 7 March 2008, at 12:39:45 GMT. The Last-Modified: line says the document was last modified on Saturday, 10 December 2005, at 18:27:46 GMT. And the Content-Length: line says the document returned is 3874 bytes long.

**4. Question 3: reading a response, (d) to (f)** _(none)_  
Bullets: First 5 bytes: <!doc · Connection: Keep-Alive: persistent · max = 100 objects · timeout: 100 s idle

The document starts right after the blank line that ends the header lines, so its first 5 bytes are the characters less-than, exclamation mark, d, o, c: the start of <!doctype. The server agreed to a persistent connection, as its Connection: Keep-Alive line shows. Its Keep-Alive line sets max=100: the client can obtain at most 100 objects over this connection. And the timeout, also 100 here, is how many seconds the client can stay idle before the server closes the connection.

**5. Summary: the chapter 2 suggested questions** _(none)_  
Bullets: 

A cache speeds up every object, cached or not, by taking traffic off the shared links. Each object of a page needs its own request and response, persistent connections can carry many pages, and Date: is not Last-Modified:. A response's status line, header lines and Keep-Alive parameters tell whether the object was found, how long it is, and how long the connection stays open. Questions 4 and 5 are the problems P9 and P10.

_Predict (before scene 2):_ A page has some text and three images. How many HTTP requests does the browser send? → Four: one for the base file and one for each image.  
_Pause and think:_ Which header line tells when the object was last modified? → Last-Modified:, not Date:.
