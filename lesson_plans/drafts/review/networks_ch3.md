# Computer Networks, chapter 3: Transport Layer

## Transport-layer services  (transport_services, section 3.1)

**1. Transport services and protocols** _(course_slide Chapter_3_V7 #4)_  
Bullets: Logical communication between processes · Send: messages into segments · Receive: segments into messages · Internet: TCP and UDP

Transport protocols provide logical communication between app processes running on different hosts. Logical means that, from the app's point of view, the processes seem directly connected, although many routers and links lie between them. Transport protocols run in end systems. On the send side, the transport layer breaks app messages into segments and passes them to the network layer. On the receive side, it reassembles the segments into messages and passes them to the app layer. More than one transport protocol is available to apps: in the Internet, TCP and UDP.

**2. Transport layer versus network layer** _(course_slide Chapter_3_V7 #5)_  
Bullets: Network layer: between hosts · Transport layer: between processes · Houses, kids, letters

The network layer gives logical communication between hosts, and the transport layer gives logical communication between processes. The slide's household analogy makes this concrete. 12 kids in Ann's house send letters to 12 kids in Bill's house. The hosts are the houses, the processes are the kids, and the app messages are the letters in envelopes. Ann and Bill, who collect and hand out the letters to their in-house siblings, are the transport protocol. The postal service is the network-layer protocol. So the transport layer relies on, and enhances, the network layer's services.

**3. TCP and UDP** _(course_slide Chapter_3_V7 #6)_  
Bullets: TCP: reliable, in order · UDP: unreliable, unordered · Neither: delay or bandwidth guarantees

The Internet has two transport protocols. TCP gives reliable, in-order delivery, with congestion control, flow control and connection setup. UDP gives unreliable, unordered delivery: a no-frills extension of best-effort IP. Services not available from either are delay guarantees and bandwidth guarantees.

**4. Summary: transport-layer services** _(none)_  
Bullets: 

The transport layer gives processes on different hosts a logical connection, built on the network layer's host to host delivery. It turns messages into segments at the sender and back at the receiver. TCP adds reliability, order, flow and congestion control; UDP adds almost nothing to IP.

_Predict (before scene 2):_ In the household analogy for the transport layer, who plays the role of the transport protocol? → Ann and Bill, who hand the letters to and from their siblings.  
_Pause and think:_ Does the transport layer give logical communication between hosts or between processes? → Between processes.

## Multiplexing and demultiplexing  (multiplexing, section 3.2)

**1. Multiplexing and demultiplexing** _(course_slide Chapter_3_V7 #10)_  
Bullets: Multiplexing: from many sockets, add header · Demultiplexing: header picks the socket

Many processes on one host use the network at the same time. Multiplexing at the sender means handling data from multiple sockets and adding a transport header, which is later used for demultiplexing. Demultiplexing at the receiver means using the header information to deliver each received segment to the correct socket.

**2. How demultiplexing works** _(course_slide Chapter_3_V7 #11)_  
Bullets: Datagram: source and destination IP · Segment: source and destination port · Addresses + ports pick the socket

The host receives IP datagrams. Each datagram has a source IP address and a destination IP address, and carries one transport-layer segment. Each segment has a source port number and a destination port number. The host uses the IP addresses and port numbers to direct the segment to the appropriate socket.

**3. Connectionless demultiplexing: UDP** _(course_slide Chapter_3_V7 #12)_  
Bullets: Socket has a port number · Receiver checks only the destination port · Different sources, same socket

A UDP socket has a host-local port number, such as 12534 on the slide. When a host sends a datagram into a UDP socket, it must give the destination IP address and the destination port number. When a host receives a UDP segment, it checks the destination port number in the segment and directs the segment to the socket with that port number. So IP datagrams with the same destination port but different source IP addresses or source port numbers are directed to the same socket at the destination.

**4. The UDP example** _(course_slide Chapter_3_V7 #14)_  
Bullets: Server socket: 6428 · Client: 9157 to 6428 · Reply: 6428 to 9157

On the slide, the server's socket uses port 6428, and two clients use ports 9157 and 5775. A segment from the client on port 9157 to the server carries source port 9157 and destination port 6428. The server's answer swaps them: source port 6428, destination port 9157. The source port is the return address the server uses to reply.

**5. Connection-oriented demultiplexing: TCP** _(course_slide Chapter_3_V7 #15)_  
Bullets: 4-tuple: source IP, source port, dest IP, dest port · One socket per client

A TCP socket is identified by a 4-tuple: the source IP address, the source port number, the destination IP address and the destination port number. The receiver uses all four values to direct the segment to the right socket. A server host may support many simultaneous TCP sockets, each identified by its own 4-tuple. Web servers have a different socket for each connecting client, and non-persistent HTTP even has a different socket for each request.

**6. The TCP example** _(course_slide Chapter_3_V7 #16)_  
Bullets: All to B, port 80 · A,9157 / C,9157 / C,5775 · Three different sockets

On the slide, three segments all go to IP address B, destination port 80. One comes from host A, port 9157. Two come from host C, from ports 9157 and 5775. Although they share the destination address and port, the segments are demultiplexed to different sockets, because their source addresses or source ports differ. Even the two segments with source port 9157 are told apart by their source IP addresses, A and C.

**7. Summary: multiplexing** _(none)_  
Bullets: 

The sender multiplexes data from many sockets by adding port numbers; the receiver demultiplexes by reading them. UDP uses only the destination port, so many senders share one socket. TCP uses the full 4-tuple, so every connection gets its own socket.

_Predict (before scene 6):_ Three TCP segments reach B on port 80, from A port 9157, C port 9157 and C port 5775. How many sockets receive them? → Three: TCP demultiplexes with the whole 4-tuple.  
_Pause and think:_ Which values does UDP demultiplexing use to choose the socket? → Only the destination port number (and the destination IP address).

## UDP  (udp, section 3.3)

**1. UDP: User Datagram Protocol** _(course_slide Chapter_3_V7 #19)_  
Bullets: Best effort: loss, out of order · Connectionless: no handshaking · Uses: streaming, DNS, SNMP · Reliability: in the app

UDP, the User Datagram Protocol, defined in RFC 768, is the basic Internet transport protocol. It gives a best-effort service: UDP segments may be lost or delivered out of order to the app. It is connectionless: there is no handshaking between the UDP sender and receiver, and each UDP segment is handled independently of the others. UDP is used by streaming multimedia apps, which are loss tolerant and rate sensitive, by DNS and by SNMP. Reliable transfer over UDP must be added at the application layer, with application-specific error recovery.

**2. The UDP segment header** _(course_slide Chapter_3_V7 #20)_  
Bullets: Source port, dest port, length, checksum · Length includes the header · No setup delay, no state, small header

The UDP header is 32 bits wide and has four fields: source port, destination port, length, and checksum. The length is the length of the UDP segment in bytes, including the header. After the header comes the application data, the payload. Why is there a UDP? There is no connection establishment, which can add delay. It is simple: no connection state at the sender or the receiver. The header is small. And there is no congestion control, so UDP can blast away as fast as desired.

**3. The UDP checksum** _(anim_explainer:internet_checksum ['0110011001100000', '0101010101010101'])_  
Bullets: 16-bit words, one's complement sum · Carry wraps around · Checksum = flipped sum

The checksum detects errors, flipped bits, in the transmitted segment. The sender treats the segment as a sequence of 16-bit words and adds them with one's complement addition: a carry out of the top bit wraps around and is added back. Here the words are 0110011001100000 and 0101010101010101, and their sum is 1011101110110101. The checksum is the sum with every bit flipped: 0100010001001010. The receiver adds all the words, including the checksum. If the result is all ones, no error was detected; if any bit is 0, an error is detected.

**4. UDP inside IP** _(course_slide Chapter_3_V7 #21)_  
Bullets: UDP segment inside an IP datagram · IP: addresses; UDP: ports

A UDP segment travels inside an IP datagram. The IP header carries the source and destination IP addresses, and the UDP header inside it carries the port numbers. Together they get the data from one process to another.

**5. Summary: UDP** _(none)_  
Bullets: 

UDP is a connectionless, best-effort transport: no handshaking, no state, no congestion control, and a 4-field header of ports, length and checksum. Its checksum is the flipped one's complement sum of 16-bit words. Apps that need reliability on UDP must add it themselves.

_Predict (before scene 3):_ What do you think the UDP receiver gets when it adds all the 16-bit words, including the checksum, with no errors? → All ones: 1111111111111111.  
_Pause and think:_ Which four fields are in the UDP header? → Source port, destination port, length and checksum.

## Reliable data transfer: rdt1.0 to rdt2.2  (rdt_basics, section 3.4)

**1. Principles of reliable data transfer** _(course_slide Chapter_3_V7 #24)_  
Bullets: Reliable service over an unreliable channel · The channel decides the complexity

Reliable data transfer matters in the application, transport and link layers; it is on the top-10 list of important networking topics. The service offered is a reliable channel, but it is built on an unreliable channel below. The characteristics of the unreliable channel determine how complex the reliable data transfer protocol, rdt, must be.

**2. The rdt interfaces** _(course_slide Chapter_3_V7 #27)_  
Bullets: rdt_send, udt_send · rdt_rcv, deliver_data · Finite state machines

The protocol has four interfaces. rdt send is called from above, by the app, with the data to send. udt send is called by rdt to transfer a packet over the unreliable channel to the receiver. rdt rcv is called when a packet arrives on the receive side of the channel. deliver data is called by rdt to deliver data to the upper layer. We develop the sender and receiver step by step, for one-way data transfer, and describe each with a finite state machine, FSM: in each state, the next state is uniquely set by the next event.

**3. rdt1.0 and rdt2.0** _(course_slide Chapter_3_V7 #31)_  
Bullets: rdt1.0: perfect channel · rdt2.0: bit errors · Checksum + ACK/NAK · Retransmit on NAK

In rdt1.0, the channel is perfectly reliable: no bit errors and no loss. The sender just sends data into the channel, and the receiver reads it. In rdt2.0, the channel may flip bits in a packet, and a checksum detects the bit errors. How do we recover from errors? Acknowledgements, ACKs: the receiver explicitly tells the sender that a packet was received OK. Negative acknowledgements, NAKs: the receiver explicitly tells the sender that a packet had errors, and the sender retransmits it. So rdt2.0 adds error detection and feedback.

**4. rdt2.0's fatal flaw** _(course_slide Chapter_3_V7 #35)_  
Bullets: Garbled ACK/NAK: what now? · Add a sequence number · Receiver discards duplicates · Stop and wait

rdt2.0 has a fatal flaw: what happens if the ACK or NAK itself is corrupted? The sender doesn't know what happened at the receiver, and it can't just retransmit: the packet may be a duplicate. The fix is a sequence number. The sender retransmits the current packet if the ACK or NAK is garbled, it adds a sequence number to each packet, and the receiver discards, which means doesn't deliver up, a duplicate packet. This is a stop and wait protocol: the sender sends one packet, then waits for the receiver's response.

**5. rdt2.1 and rdt2.2** _(course_slide Chapter_3_V7 #39)_  
Bullets: rdt2.1: seq # 0 and 1 · rdt2.2: NAK-free · Duplicate ACK = NAK

rdt2.1 uses two sequence numbers, 0 and 1, which are enough for stop and wait, because only one packet is outstanding at a time. rdt2.2 has the same function using ACKs only. Instead of a NAK, the receiver sends an ACK for the last packet received OK, and it must include the sequence number of the packet being ACKed. A duplicate ACK at the sender then has the same effect as a NAK: the sender retransmits the current packet.

**6. Summary: reliable data transfer** _(none)_  
Bullets: 

Reliable data transfer is built step by step. With bit errors, checksums and ACKs or NAKs let the receiver ask for a retransmission. Sequence numbers 0 and 1 catch duplicates when an ACK is garbled, and rdt2.2 replaces NAKs with duplicate ACKs. Loss comes next, in rdt3.0.

_Predict (before scene 4):_ In rdt2.0, what goes wrong if the receiver's ACK or NAK is itself corrupted? → The sender cannot tell what happened, and a retransmission may be a duplicate.  
_Pause and think:_ In rdt2.2, which receiver message replaces the NAK? → A duplicate ACK for the last packet received OK.

## rdt3.0 and stop-and-wait performance  (rdt3_stop_and_wait, section 3.4)

**1. rdt3.0: channels with errors and loss** _(course_slide Chapter_3_V7 #41)_  
Bullets: Channel may lose packets · Wait a reasonable time · Countdown timer, retransmit

In rdt3.0 the underlying channel can also lose packets, both data and ACKs. Checksums, sequence numbers, ACKs and retransmissions help, but they are not enough. The approach: the sender waits a reasonable amount of time for an ACK, and retransmits if no ACK is received in that time. This needs a countdown timer. If a packet or ACK was just delayed, not lost, the retransmission is a duplicate, but sequence numbers already handle that. The receiver must give the sequence number of the packet being ACKed.

**2. rdt3.0 in action: loss** _(course_slide Chapter_3_V7 #43)_  
Bullets: No loss: pkt0, ack0, pkt1, ack1 · pkt1 lost: timeout, resend pkt1

With no loss, the sender sends pkt0, gets ack0, sends pkt1, gets ack1, and so on, alternating 0 and 1. When pkt1 is lost, no ack1 comes back. The sender's timer expires, a timeout, and it resends pkt1. The receiver now receives pkt1 and sends ack1, and the transfer continues with pkt0.

**3. Lost ACKs and premature timeouts** _(course_slide Chapter_3_V7 #44)_  
Bullets: ACK lost: resend, detect duplicate · Premature timeout: duplicate ignored

When ack1 is lost, the sender again times out and resends pkt1. The receiver gets pkt1 a second time, detects the duplicate, and sends ack1 again. A premature timeout, from an ACK that is only delayed, also makes the sender resend; the receiver detects the duplicate packet, and the sender ignores the duplicate ACK. In every case the sequence numbers keep the data correct.

**4. Performance of rdt3.0** _(course_slide Chapter_3_V7 #45)_  
Bullets: L/R = 8000 / 10^9 = 8 microsec · U = 0.008 / 30.008 = 0.00027 · 33 kB/sec over 1 Gbps

rdt3.0 is correct, but its performance stinks. The slide's example has a 1 Gbps link, 15 milliseconds of propagation delay, and an 8000-bit packet. The transmission delay is L over R, 8000 bits divided by 10 to the 9 bits per second, which is 8 microseconds. The utilization, the fraction of time the sender is busy sending, is L over R divided by RTT plus L over R, with an RTT of 30 milliseconds: 0.00027. The sender sends one 1 kilobyte packet every 30 milliseconds, a throughput of 33 kilobytes per second over a 1 Gbps link. The protocol limits the use of the physical resources.

**5. Stop and wait versus pipelining** _(anim_explainer:stop_and_wait ['8000', '1000000000', '30', '3'])_  
Bullets: Stop and wait: U = 0.000267 · 3 pipelined: U = 0.0008

The figure puts stop and wait beside pipelining. With stop and wait, the first packet bit leaves at t = 0 and the last at t = L over R, 0.008 milliseconds for 8000 bits at 1 Gbps. The ACK comes back one RTT, 30 milliseconds, later, and only then can the next packet leave, at t = RTT plus L over R. So the utilization is 0.000267. Pipelining 3 packets sends 3 times as much in the same cycle, and the utilization rises to 0.0008.

**6. Summary: rdt3.0** _(none)_  
Bullets: 

rdt3.0 survives errors and loss with checksums, sequence numbers, ACKs and a retransmission timer. It is correct, but as a stop and wait protocol it leaves the link idle almost all the time when the RTT is long. Pipelining several packets raises the utilization.

_Predict (before scene 5):_ If the sender pipelines 3 packets instead of one, what happens to the rdt3.0 utilization? → The utilization is 3 times larger: 0.0008.  
_Pause and think:_ Why does rdt3.0 need a countdown timer? → To retransmit when a packet or its ACK is lost and no ACK arrives.

## Pipelining and Go-Back-N  (go_back_n, section 3.4)

**1. Pipelined protocols** _(course_slide Chapter_3_V7 #47)_  
Bullets: Many in-flight packets · More sequence numbers, buffering · Go-Back-N, selective repeat

Pipelining lets the sender have multiple in-flight, yet-to-be-acknowledged packets. So the range of sequence numbers must be increased, and the sender, the receiver, or both, need buffering. There are two generic forms of pipelined protocols: Go-Back-N and selective repeat.

**2. Go-Back-N compared with selective repeat** _(course_slide Chapter_3_V7 #49)_  
Bullets: GBN: cumulative ACKs · GBN: one timer, resend all · SR: individual ACKs, resend one

In Go-Back-N, the sender can have up to N unacked packets in the pipeline. The receiver only sends cumulative ACKs: it doesn't ACK a packet if there is a gap before it. The sender has a timer for the oldest unacked packet, and when the timer expires, it retransmits all unacked packets. In selective repeat, the receiver sends an individual ACK for each packet, the sender keeps a timer for each unacked packet, and when one expires it retransmits only that packet.

**3. The Go-Back-N sender** _(course_slide Chapter_3_V7 #50)_  
Bullets: k-bit sequence number · Window of N · ACK(n) is a cumulative ACK · timeout(n): resend n and higher

The Go-Back-N sender puts a k-bit sequence number in the packet header. It allows a window of up to N consecutive unacked packets. ACK n acknowledges all packets up to and including sequence number n: a cumulative ACK. The sender may receive duplicate ACKs. It keeps a timer for the oldest in-flight packet, and on timeout n it retransmits packet n and all higher sequence number packets in the window.

**4. Go-Back-N in action** _(anim_explainer:go_back_n ['4', '9', '2'])_  
Bullets: Packet 2 lost · Receiver discards, re-ACKs 1 · Timeout: resend 2, 3, 4, 5

In the figure, the window is 4, and packets 0 to 8 are sent; packet 2 is lost. The receiver gets packets after it out of order. Go-Back-N's receiver discards them and sends again the ACK of the last in-order packet, ACK 1, a duplicate. The sender ignores the duplicate ACKs. When the timer of packet 2 expires, the sender goes back and resends packets 2, 3, 4, 5, the whole window.

**5. The maximum window size** _(course_slide Chapter_3_V7 #58)_  
Bullets: GBN: 2^m - 1 = 255 · SR: 2^m / 2 = 128

How big can the Go-Back-N window be? With m-bit sequence numbers, the window can be up to 2 to the m minus 1. The slide's example uses 8 bits, so the window can be 255. Selective repeat is limited to half the sequence numbers, 2 to the m divided by 2, which is 128, because its receiver cannot otherwise tell a retransmitted packet from a new one with the same number.

**6. Summary: Go-Back-N** _(none)_  
Bullets: 

Go-Back-N keeps up to N packets in flight. The receiver accepts only in-order packets and sends cumulative ACKs. On a timeout the sender goes back and resends every unacked packet in the window, which is simple but can resend many packets that arrived fine.

_Predict (before scene 4):_ Go-Back-N with a window of 4: packet 2 is lost. Which packets do you think the sender resends after the timeout? → Packets 2, 3, 4, 5: the whole window.  
_Pause and think:_ What does a cumulative ACK n mean in Go-Back-N? → All packets up to and including sequence number n arrived.

## Selective repeat  (selective_repeat, section 3.4)

**1. Selective repeat** _(course_slide Chapter_3_V7 #53)_  
Bullets: Individual ACKs · Receiver buffers out-of-order packets · Timer per packet; resend only those

In selective repeat, the receiver individually acknowledges all correctly received packets. It buffers packets as needed, for their eventual in-order delivery to the upper layer. The sender only resends packets for which no ACK was received, and it keeps a timer for each unacked packet. The sender window is N consecutive sequence numbers, and it limits the sequence numbers of sent, unacked packets.

**2. Sender and receiver rules** _(course_slide Chapter_3_V7 #55)_  
Bullets: Sender: timeout(n) resends n · Receiver: buffer out of order · Re-ACK old packets

The sender: when data comes from above, if the next sequence number is in the window, it sends the packet. On timeout n, it resends packet n and restarts its timer. On ACK n, it marks packet n as received, and if n is the smallest unacked packet, it advances the window. The receiver: a packet n in its window is ACKed; if it is out of order it is buffered; if it is in order it is delivered, with any buffered in-order packets, and the window advances. A packet n from the previous window is ACKed again, because it was ACKed before.

**3. Selective repeat in action** _(anim_explainer:selective_repeat ['4', '9', '2'])_  
Bullets: Packets after 2 buffered · Only 2 resent · Then all delivered in order

The figure uses the same case: a window of 4, packets 0 to 8, and packet 2 lost. Now the receiver buffers the packets after 2 and ACKs each one. When packet 2's timer expires, the sender resends only packet 2. The receiver then delivers packet 2 together with the buffered packets, in order, and its window moves forward.

**4. The selective repeat dilemma** _(course_slide Chapter_3_V7 #57)_  
Bullets: Seq # 0-3, window 3 · Old packet 0 looks new · Window <= half the seq # space

The window size has a limit. The slide's example uses sequence numbers 0, 1, 2 and 3, with a window size of 3. In one scenario all the ACKs are lost and the sender retransmits the old packet 0. In the other, everything arrives and the sender sends a new packet 0. The receiver can't see the sender's side: its behavior is identical in both cases, and it accepts the old duplicate as new data. That is why the selective repeat window must be at most half of the sequence number space.

**5. Summary: selective repeat** _(none)_  
Bullets: 

Selective repeat ACKs every packet on its own, buffers out-of-order packets at the receiver, and retransmits only the packets whose own timer expires. It wastes less than Go-Back-N, but its window can be at most half of the sequence number space.

_Predict (before scene 3):_ With selective repeat, packet 2 is lost in a window of 4. Which packets does the sender resend? → Only packet 2.  
_Pause and think:_ Why must the selective repeat window be at most half of the sequence number space? → Otherwise the receiver cannot tell a retransmitted old packet from a new one with the same number.

## TCP segment structure, sequence numbers and ACKs  (tcp_segments, section 3.5)

**1. TCP overview** _(course_slide Chapter_3_V7 #60)_  
Bullets: Point-to-point · Reliable, in-order byte stream · Full duplex, MSS · Connection-oriented, flow controlled

TCP is point-to-point: one sender, one receiver. It gives a reliable, in-order byte stream, with no message boundaries. It is pipelined: TCP's congestion and flow control set the window size. It gives full duplex data: a bi-directional data flow in the same connection, with an MSS, a maximum segment size. It is connection-oriented: handshaking, an exchange of control messages, initializes the sender and receiver state before data exchange. And it is flow controlled: the sender will not overwhelm the receiver.

**2. The TCP segment structure** _(course_slide Chapter_3_V7 #62)_  
Bullets: Ports, seq #, ACK # · Header length, flags, receive window · Checksum, options, data

The TCP header is 32 bits wide. It starts with the source port and the destination port. Then come the sequence number and the acknowledgement number, which count bytes of data, not segments. Next, the header length, in 4-byte words, the flag bits, and the receive window: the number of bytes the receiver is willing to accept. Then the Internet checksum and the urgent data pointer, then options of variable length, and the data. The flags are URG, urgent data, ACK, meaning the ACK number is valid, PSH, push data now, and RST, SYN and FIN, which set up and tear down connections.

**3. Sequence numbers and ACKs** _(course_slide Chapter_3_V7 #65)_  
Bullets: Seq # = first byte's number · ACK # = next byte expected · Cumulative ACK

A segment's sequence number is the byte stream number of the first byte in the segment's data. The acknowledgement number is the sequence number of the next byte expected from the other side, and the ACK is cumulative. How the receiver handles out-of-order segments is not specified by TCP: it is up to the implementer.

**4. The telnet example** _(course_slide Chapter_3_V7 #66)_  
Bullets: A: Seq=42, ACK=79, 'C' · B: Seq=79, ACK=43, 'C' · A: Seq=43, ACK=80

In the slide's simple telnet scenario, the user types the letter C. Host A sends a segment with Seq = 42, ACK = 79 and the data C. Host B acknowledges its receipt and echoes the C back: Seq = 79, ACK = 43. Then host A acknowledges the echo with Seq = 43, ACK = 80. Each ACK is one more than the sequence number of the byte it acknowledges.

**5. Summary: TCP segments** _(none)_  
Bullets: 

TCP is a point-to-point, full duplex, reliable byte stream over a connection. Its header carries ports, byte-based sequence and acknowledgement numbers, the receive window, flags and a checksum. The ACK number names the next byte expected, so acknowledgements are cumulative.

_Predict (before scene 4):_ Host A sends Seq=42 with one byte of data, the letter C. Which TCP ACK number should host B send back? → ACK = 43: the next byte it expects.  
_Pause and think:_ What does the TCP acknowledgement number tell the other side? → The sequence number of the next byte expected (a cumulative ACK).

## TCP round-trip time and timeout  (tcp_rtt_timeout, section 3.5)

**1. Setting the TCP timeout** _(course_slide Chapter_3_V7 #70)_  
Bullets: Longer than RTT · Too short: needless retransmissions · Too long: slow reaction · SampleRTT, averaged

How should TCP set its timeout value? It must be longer than the RTT, but the RTT varies. If it is too short, the timeout is premature, which causes unnecessary retransmissions. If it is too long, TCP reacts slowly to segment loss. To estimate the RTT, TCP measures a SampleRTT: the time from a segment's transmission until its ACK is received, ignoring retransmissions. SampleRTT will vary, so TCP averages several recent measurements, not just the current one.

**2. EstimatedRTT** _(course_slide Chapter_3_V7 #71)_  
Bullets: EWMA of SampleRTT · alpha = 0.125 · Smoother than the samples

TCP keeps EstimatedRTT, an exponential weighted moving average: EstimatedRTT = 1 minus alpha, times EstimatedRTT, plus alpha times SampleRTT. The influence of a past sample decreases exponentially fast. A typical value of alpha is 0.125. The slide's graph shows RTTs from gaia.cs.umass.edu to fantasia.eurecom.fr: the samples jump around, and EstimatedRTT follows them as a smoother curve.

**3. DevRTT and the timeout interval** _(course_slide Chapter_3_V7 #72)_  
Bullets: DevRTT: deviation, beta = 0.25 · Timeout = EstimatedRTT + 4 DevRTT

The timeout interval is EstimatedRTT plus a safety margin, and a large variation in the samples needs a larger margin. So TCP also estimates how far SampleRTT deviates from EstimatedRTT: DevRTT = 1 minus beta, times DevRTT, plus beta times the absolute value of SampleRTT minus EstimatedRTT, with beta typically 0.25. Then TimeoutInterval = EstimatedRTT plus 4 times DevRTT.

**4. Worked example** _(explainer:tcp_rtt ['106, 120, 140, 90, 115', '100', '5', '0.125', '0.25'])_  
Bullets: Dev = 5.25, Est = 100.75 · Timeout = 121.75 ms · After 5 samples: 164.99 ms

The table starts with EstimatedRTT = 100 and DevRTT = 5 milliseconds, and the samples 106, 120, 140, 90, 115. The first sample is 106, which is 6 away from the estimate. So DevRTT becomes 0.75 times 5 plus 0.25 times 6, which is 5.25. EstimatedRTT becomes 0.875 times 100 plus 0.125 times 106, which is 100.75. The timeout is 100.75 plus 4 times 5.25: 121.75 milliseconds. After all 5 samples, the timeout is 164.99 milliseconds.

**5. Summary: TCP RTT and timeout** _(none)_  
Bullets: 

TCP times its segments to get SampleRTTs, smooths them into EstimatedRTT with alpha = 0.125, and tracks their spread in DevRTT with beta = 0.25. The timeout is EstimatedRTT plus 4 DevRTT: long enough to avoid needless retransmissions, short enough to react to loss.

_Predict (before scene 4):_ EstimatedRTT is 100 ms and the next SampleRTT is 106 ms. Will the new EstimatedRTT be closer to 100 or to 106? → Closer to 100: it becomes 100.75, because alpha is only 0.125.  
_Pause and think:_ How does TCP compute TimeoutInterval? → TimeoutInterval = EstimatedRTT + 4 x DevRTT.

## TCP reliable data transfer and fast retransmit  (tcp_reliable_transfer, section 3.5)

**1. TCP reliable data transfer** _(course_slide Chapter_3_V7 #74)_  
Bullets: Pipelined segments, cumulative ACKs · Single retransmission timer · Timeouts and duplicate ACKs

TCP creates a reliable data transfer service on top of IP's unreliable service. It uses pipelined segments, cumulative ACKs and a single retransmission timer. Retransmissions are triggered by two events: timeouts and duplicate ACKs. To keep things simple at first, we consider a TCP sender that ignores duplicate ACKs, flow control and congestion control.

**2. TCP sender events** _(course_slide Chapter_3_V7 #75)_  
Bullets: Data from app: segment, start timer · Timeout: retransmit, restart · ACK: update, restart if needed

The sender reacts to three events. When data comes from the app, it creates a segment whose sequence number is the byte-stream number of the first data byte, and starts the timer if it is not already running; think of the timer as belonging to the oldest unacked segment, with an expiration interval of TimeOutInterval. On a timeout, it retransmits the segment that caused the timeout and restarts the timer. When an ACK acknowledges previously unacked segments, it updates what is known to be ACKed, and starts the timer if there are still unacked segments.

**3. Retransmission scenarios** _(course_slide Chapter_3_V7 #76)_  
Bullets: Lost ACK: resend Seq=92 · Premature timeout: ACK=120 covers both

In the lost ACK scenario, host A sends Seq = 92 with 8 bytes of data. B's ACK = 100 is lost, so A times out and resends Seq = 92; B answers ACK = 100 again. In the premature timeout scenario, A sends Seq = 92 and Seq = 100 with 20 bytes. Both ACKs are delayed, so A's timer expires and it resends Seq = 92. Then ACK = 120 arrives, a cumulative ACK covering both segments, so SendBase moves to 120 and A does not resend the second segment.

**4. Cumulative ACK** _(course_slide Chapter_3_V7 #77)_  
Bullets: ACK=100 lost · ACK=120 arrives in time · Go on with Seq=120

Cumulative ACKs can also save a retransmission. A sends Seq = 92 with 8 bytes and Seq = 100 with 20 bytes. The ACK = 100 is lost, but ACK = 120 arrives before the timeout. Because ACK 120 says every byte before 120 was received, A knows both segments arrived and simply goes on with Seq = 120 and 15 bytes of data.

**5. TCP ACK generation and fast retransmit** _(course_slide Chapter_3_V7 #79)_  
Bullets: Out of order: duplicate ACK · 3 duplicate ACKs: resend now

The receiver delays an ACK when it can, and it sends a duplicate ACK immediately when a segment arrives out of order, naming the next byte it expects. The time-out period is often relatively long, which delays resending a lost packet. But the sender often sends many segments back to back, so a lost segment usually causes many duplicate ACKs. TCP fast retransmit: if the sender receives 3 ACKs for the same data, a triple duplicate ACK, it resends the unacked segment with the smallest sequence number, without waiting for the timeout.

**6. Summary: TCP reliable data transfer** _(none)_  
Bullets: 

TCP builds reliability with pipelined segments, cumulative ACKs and one timer for the oldest unacked segment. A timeout resends that one segment, cumulative ACKs avoid needless resends, and three duplicate ACKs trigger a fast retransmit before the timer expires.

_Predict (before scene 5):_ The TCP sender gets three duplicate ACKs for the same data. Does it wait for the timeout? → No: fast retransmit resends the unacked segment with the smallest sequence number at once.  
_Pause and think:_ In TCP's premature timeout scenario, why does the sender not resend the Seq=100 segment? → The cumulative ACK=120 shows both segments arrived.

## TCP flow control  (tcp_flow_control, section 3.5)

**1. Why TCP needs flow control** _(none)_  
Bullets: Receive buffer · Slow reader, fast sender: overflow · Flow control: speed matching

TCP's receiver puts arriving bytes in a receive buffer, and the application reads them from it, maybe much later. If the app reads slowly and the sender sends fast, the buffer overflows. Flow control is a speed-matching service: the sender will not overwhelm the receiver by sending too much, too fast.

**2. The receive window** _(none)_  
Bullets: rwnd in every segment · rwnd = RcvBuffer - (LastByteRcvd - LastByteRead) · Unacked data <= rwnd

The receiver advertises how much free buffer space it has in the receive window field, rwnd, of every segment it sends back. RcvBuffer is the size of the buffer, LastByteRcvd and LastByteRead mark what arrived and what was read, and rwnd = RcvBuffer minus the bytes still waiting, LastByteRcvd minus LastByteRead. The sender keeps its unacknowledged data, LastByteSent minus LastByteAcked, at most rwnd.

**3. When rwnd reaches 0** _(none)_  
Bullets: rwnd = 0: sender probes · One data byte per probe · ACK brings the new rwnd

What if rwnd reaches 0, and the receiver has nothing to send back? Then the sender would never learn that space has freed up. So when rwnd is 0, the TCP sender keeps sending segments with one data byte. The receiver acknowledges them, and once the app has read some data, the ACK carries a nonzero rwnd, and the transfer goes on.

**4. Summary: TCP flow control** _(none)_  
Bullets: 

Flow control matches the sender's speed to the receiving app. The receiver advertises its free buffer space as rwnd, the sender keeps its unacknowledged bytes within rwnd, and with a zero window it keeps probing with one-byte segments.

_Predict (before scene 3):_ The TCP receiver advertises rwnd = 0 and has no data of its own to send. What should the sender do? → Keep sending one-byte segments: their ACKs carry the receive window, so flow control can resume.  
_Pause and think:_ What does the TCP receiver put in the receive window field rwnd? → The free space in its receive buffer.

## Closing a TCP connection  (tcp_closing, section 3.5)

**1. Closing a TCP connection** _(course_slide Chapter_3_V7 #84)_  
Bullets: Either side may close · FIN bit = 1 · ACK the FIN

Either the client or the server can close its side of a TCP connection. It sends a segment with the FIN bit set to 1, and the other side responds to the received FIN with an ACK. Each side closes its own direction of the byte stream, so a full close takes a FIN and an ACK in each direction.

**2. The client closes first** _(course_slide Chapter_3_V7 #84)_  
Bullets: Client: FIN, seq=x; FIN WAIT 1 · Server: ACKnum=x+1; CLOSE WAIT · Client: FIN WAIT 2

Both sides start in ESTAB. The client calls clientSocket.close and sends FINbit = 1 with seq = x, and enters FIN WAIT 1: it can no longer send, but it can still receive data. The server answers ACKbit = 1, ACKnum = x plus 1, and enters CLOSE WAIT: it can still send data. On that ACK, the client enters FIN WAIT 2 and waits for the server to close.

**3. The server closes, and the timed wait** _(course_slide Chapter_3_V7 #84)_  
Bullets: Server: FIN, seq=y; LAST ACK · Client: ACKnum=y+1; TIMED WAIT · Wait 2 x max segment lifetime

Later the server closes its own side: its segment has the FIN bit set and sequence number y, and the server moves to LAST ACK, where it can no longer send data. The client acknowledges y plus 1 and moves to TIMED WAIT. It waits for 2 times the maximum segment lifetime, in case its last ACK is lost and the server's FIN arrives again, and then closes. The server closes as soon as it receives that last ACK.

**4. Summary: closing a TCP connection** _(none)_  
Bullets: 

Closing a TCP connection takes a FIN and an ACK in each direction. The client passes FIN WAIT 1, FIN WAIT 2 and TIMED WAIT; the server passes CLOSE WAIT and LAST ACK. The timed wait lets the client resend its last ACK if the server's FIN comes back.

_Predict (before scene 3):_ After the client's TCP FIN is acknowledged, can the server still send data to the client? → Yes: in CLOSE WAIT the server can still send data.  
_Pause and think:_ Why does the TCP client wait in TIMED WAIT before closing? → In case its last ACK is lost and the server resends its FIN: it waits 2 x the maximum segment lifetime.

## Principles of congestion control  (congestion_principles, section 3.6)

**1. What congestion is** _(none)_  
Bullets: Too much data, too fast, for the network · Not flow control · Long delays, lost packets

Informally, congestion means too many sources sending too much data too fast for the network to handle. It is different from flow control, which protects one receiver. Congestion shows up as long delays, from queueing in router buffers, and as lost packets, from buffer overflow at the routers.

**2. The costs of congestion** _(none)_  
Bullets: Delay grows near capacity · Retransmissions waste capacity · Dropped late: upstream work wasted

The textbook builds three scenarios. With two senders and an infinite buffer, the throughput per connection can never exceed R over 2, and as the sending rate approaches R over 2, the queueing delay grows without bound. With finite buffers, the sender must retransmit lost packets, and some retransmissions are of packets that were only delayed, so the link carries useless copies. With many hops, a packet dropped at a later router wastes the capacity every earlier router spent on it.

**3. Approaches to congestion control** _(none)_  
Bullets: End-to-end: infer from loss and delay · Network-assisted: routers give feedback

There are two broad approaches. In end-to-end congestion control, the network gives no explicit feedback; the end systems infer congestion from observed loss and delay. TCP takes this approach. In network-assisted congestion control, routers give direct feedback to the senders, for example a bit that marks congestion, or an explicit sending rate; ATM and the newer explicit congestion notification, ECN, in TCP/IP are examples.

**4. Summary: congestion principles** _(none)_  
Bullets: 

Congestion is too much traffic for the network: it brings long queueing delays, retransmissions of delayed packets, and wasted upstream capacity when packets are dropped late. Senders can infer it end to end, as TCP does, or routers can signal it.

_Predict (before scene 2):_ With congestion on a link of rate R shared by two senders, at what throughput per connection does the delay explode? → R/2 per connection.  
_Pause and think:_ Which congestion control approach does TCP use: end-to-end or network-assisted? → End-to-end: it infers congestion from loss and delay.

## TCP congestion control  (tcp_congestion_control, section 3.7)

**1. TCP congestion control** _(none)_  
Bullets: Congestion window cwnd · Rate ~ cwnd / RTT · Loss = congestion; ACKs = OK

TCP limits how fast each sender sends, based on the congestion it perceives. The sender keeps a congestion window, cwnd, and keeps its unacknowledged data at most the minimum of cwnd and rwnd. So the sending rate is roughly cwnd over RTT bytes per second. A loss event, a timeout or three duplicate ACKs, is taken as a sign of congestion; ACKs arriving are taken as a sign that all is well, and they clock the increase of cwnd.

**2. Slow start and congestion avoidance** _(none)_  
Bullets: Slow start: cwnd doubles per RTT · At ssthresh: congestion avoidance · Then +1 MSS per RTT

A connection starts in slow start, with cwnd = 1 MSS, and cwnd grows by 1 MSS for every ACK, so it doubles every RTT: an exponential start. When cwnd reaches the threshold ssthresh, TCP enters congestion avoidance, and cwnd grows by just 1 MSS per RTT. This is additive increase.

**3. Reacting to loss: Tahoe and Reno** _(none)_  
Bullets: Timeout: ssthresh = cwnd/2, cwnd = 1 · 3 dup ACKs, Tahoe: cwnd = 1 · Reno: cwnd = ssthresh + 3 · AIMD

On a timeout, TCP sets ssthresh to half of cwnd, sets cwnd to 1 MSS, and starts slow start again. On three duplicate ACKs, ssthresh also becomes half of cwnd. TCP Tahoe treats this like a timeout and drops cwnd to 1 MSS. TCP Reno uses fast recovery: cwnd becomes the new ssthresh plus 3 MSS, and it continues in congestion avoidance. Halving on loss is the multiplicative decrease, so TCP's behavior is called AIMD, additive increase, multiplicative decrease, which gives the saw tooth shape of cwnd.

**4. A cwnd trace** _(anim_explainer:tcp_congestion ['8', '15', '8:3dup', 'both'])_  
Bullets: Slow start: 1, 2, 4 · Loss at cwnd 12 · ssthresh = 6 · Reno: 9; Tahoe: 1

The figure plots cwnd for each transmission round, with ssthresh = 8. In slow start cwnd doubles: 1, 2, 4, until it reaches 8; then it grows by one per round. At round 8, with cwnd = 12, the sender gets three duplicate ACKs. ssthresh becomes half of 12, which is 6. TCP Reno continues from 9 and grows by one per round, while TCP Tahoe drops to 1 and slow starts again.

**5. Fairness** _(none)_  
Bullets: K connections: R/K each · AIMD converges to fairness · UDP, parallel connections: unfair

TCP congestion control aims to be fair: if K TCP connections share a bottleneck link of rate R, each should get an average rate of R over K. AIMD converges to this: two connections that increase additively and halve on loss move toward an equal share. In practice, connections with a smaller RTT grab bandwidth faster, UDP apps ignore TCP's rules, and an app that opens several parallel TCP connections gets a larger share.

**6. Summary: TCP congestion control** _(none)_  
Bullets: 

TCP limits its rate with the congestion window. Slow start doubles cwnd each RTT up to ssthresh, and congestion avoidance adds one MSS per RTT. A loss halves ssthresh; Tahoe restarts from 1 MSS, Reno continues from ssthresh plus 3. This AIMD saw tooth shares a bottleneck fairly among TCP connections.

_Predict (before scene 4):_ TCP Reno has cwnd = 12 when three duplicate ACKs arrive. What is the new ssthresh, and where does cwnd continue? → ssthresh = 6; Reno continues from 9.  
_Pause and think:_ In TCP slow start, how does cwnd grow? → It doubles every RTT (1 MSS more per ACK) until it reaches ssthresh.
