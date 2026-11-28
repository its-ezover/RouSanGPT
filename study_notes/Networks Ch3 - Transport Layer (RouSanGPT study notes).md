# Networks Chapter 3: The Transport Layer (study notes)

RouSanGPT's own study notes for Chapter 3 of the Computer Networks course (top-down
approach, Kurose & Ross). Written in our own words; follow the lecture slides for the
professor's exact notation.

## Transport services and protocols

- The transport layer provides **logical communication between application processes**
  running on different hosts. (The network layer provides logical communication
  between hosts.)
- Transport protocols run in end systems: the **sender** breaks application messages
  into **segments** and passes them to the network layer; the **receiver** reassembles
  segments into messages and passes them to the application layer.
- Two transport protocols are available to Internet applications: **TCP** and **UDP**.
- **Household analogy:** 12 kids in Ann's house sending letters to 12 kids in Bill's
  house. Hosts = houses; processes = kids; application messages = letters in envelopes;
  transport protocol = Ann and Bill, who demux to in-house siblings; network-layer
  protocol = the postal service.
- **Sender actions:** is passed an application-layer message; determines segment header
  field values; creates the segment; passes the segment to IP. **Receiver actions:**
  receives the segment from IP; checks header values; extracts the application-layer
  message; demultiplexes the message up to the application via its socket.
- **TCP:** reliable, in-order delivery; congestion control; flow control; connection
  setup. **UDP:** unreliable, unordered delivery; a no-frills extension of "best-effort"
  IP. **Services not available in either:** delay guarantees, bandwidth guarantees.

## Multiplexing and demultiplexing

- **Multiplexing at the sender:** handle data from multiple sockets, add a transport
  header (later used for demultiplexing).
- **Demultiplexing at the receiver:** use header info to deliver received segments to
  the correct socket.
- **How demultiplexing works:** the host receives IP datagrams; each datagram has a
  source IP address and a destination IP address; each datagram carries one
  transport-layer segment; each segment has a **source port number** and a **destination
  port number** (16 bits each, 0-65535; 0-1023 are "well-known" ports). The host uses IP
  addresses and port numbers to direct the segment to the appropriate socket.
- TCP/UDP segment format (32 bits wide): source port #, dest port #, other header
  fields, then the application data (payload).

## Connectionless demultiplexing (UDP)

- When creating a socket, the host specifies the host-local port #:
  `DatagramSocket mySocket1 = new DatagramSocket(12534);`
- When creating a datagram to send into a UDP socket, the sender must specify the
  destination IP address and destination port #.
- When the receiving host receives a UDP segment, it checks the destination port # in
  the segment and directs the UDP segment to the socket with that port #.
- **IP/UDP datagrams with the same destination port #, but different source IP
  addresses and/or source port numbers, will be directed to the same socket** at the
  receiving host.

## Connection-oriented demultiplexing (TCP)

- A TCP socket is identified by a **4-tuple: source IP address, source port number,
  destination IP address, destination port number**.
- Demux: the receiver uses all four values to direct the segment to the appropriate
  socket.
- A server may support many simultaneous TCP sockets, each identified by its own
  4-tuple and each associated with a different connecting client.
- Example: three segments, all destined to IP address B, destination port 80, are
  demultiplexed to **different** sockets when their source IP or source port differ.
- Summary: UDP demultiplexing uses the destination port number only; TCP
  demultiplexing uses the 4-tuple. Multiplexing and demultiplexing happen at all layers.

## UDP: User Datagram Protocol [RFC 768]

- A "no frills", "bare bones" Internet transport protocol: "best effort" service, UDP
  segments may be lost or delivered out of order to the application.
- **Connectionless:** no handshaking between UDP sender and receiver; each UDP segment
  is handled independently of others.
- **Why is there UDP?** No connection establishment (which can add RTT delay); simple:
  no connection state at sender or receiver; small header size (8 bytes); no congestion
  control: UDP can blast away as fast as desired and can function in the face of
  congestion.
- **UDP uses:** streaming multimedia apps (loss tolerant, rate sensitive), DNS, SNMP,
  HTTP/3. If reliable transfer is needed over UDP (for example HTTP/3), add the needed
  reliability and congestion control at the application layer.
- **UDP segment header (8 bytes):** source port # (16 bits), dest port # (16 bits),
  **length** (16 bits: in bytes of the UDP segment, including the header), **checksum**
  (16 bits); then the application data (payload).

## The UDP / Internet checksum

- **Goal:** detect errors (flipped bits) in the transmitted segment.
- **Sender:** treats the contents of the UDP segment (including UDP header fields and
  IP addresses) as a sequence of 16-bit integers; **checksum = the 1s complement of the
  1s-complement sum** of the segment content; puts the checksum value into the UDP
  checksum field.
- **Receiver:** computes the checksum of the received segment and checks whether the
  computed checksum equals the checksum field value (equivalently, adds everything
  including the checksum: the result must be all 1s). Not equal: error detected. Equal:
  no error detected. But maybe errors nonetheless? (More later.)
- **Worked example (two 16-bit integers):**
  - 1110 0110 0110 0110
  - 1101 0101 0101 0101
  - sum = 1 1011 1011 1011 1011: the carry out of the top bit (the 17th bit) is
    **wrapped around** and added to the result:
  - wraparound sum = 1011 1011 1011 1100
  - **checksum** = 1s complement (flip every bit) = **0100 0100 0100 0011**
- **Weak protection:** if one bit flips from 0 to 1 in one word and the same bit flips
  from 1 to 0 in another word, the sum is unchanged and the error goes undetected.

## Principles of reliable data transfer

- The sending process sends data into a **reliable channel**; the receiving process
  gets it. The complexity of the reliable data transfer (rdt) protocol depends
  (strongly) on the characteristics of the **unreliable channel** underneath (lose,
  corrupt, reorder data?).
- Sender and receiver do not know the "state" of each other: for example, was a message
  received? Unless communicated via a message.
- Interfaces: **rdt_send()** (called from above by the app, passes data to deliver to the
  receiver's upper layer); **udt_send()** (called by rdt to transfer a packet over the
  unreliable channel to the receiver); **rdt_rcv()** (called when a packet arrives on the
  receiver side of the channel); **deliver_data()** (called by rdt to deliver data to the
  upper layer).
- We incrementally develop the sender and receiver sides of rdt, consider only
  unidirectional data transfer (but control info flows in both directions), and use
  **finite state machines (FSMs)** to specify sender and receiver: an event causing a
  state transition, and the actions taken on the transition.

## rdt1.0: reliable transfer over a reliable channel

- The underlying channel is perfectly reliable: no bit errors, no loss of packets.
- Separate FSMs for sender and receiver: the sender sends data into the underlying
  channel (`rdt_send(data)` → `packet = make_pkt(data); udt_send(packet)`); the receiver
  reads data from the underlying channel (`rdt_rcv(packet)` → `extract(packet, data);
  deliver_data(data)`).

## rdt2.0: a channel with bit errors

- The underlying channel may flip bits in a packet: a checksum (for example the Internet
  checksum) detects bit errors.
- **How to recover from errors?** **Acknowledgements (ACKs):** the receiver explicitly
  tells the sender that the packet was received OK. **Negative acknowledgements
  (NAKs):** the receiver explicitly tells the sender that the packet had errors. The
  sender **retransmits** the packet on receipt of a NAK.
- **Stop and wait:** the sender sends one packet, then waits for the receiver response.
- New mechanisms in rdt2.0: error detection (checksum), receiver feedback (ACK/NAK),
  retransmission.
- Sender FSM: "Wait for call from above" → on rdt_send(data): `sndpkt =
  make_pkt(data, checksum); udt_send(sndpkt)` → "Wait for ACK or NAK": on NAK,
  `udt_send(sndpkt)` again; on ACK, back to waiting for a call from above.
- Receiver FSM: on rdt_rcv(rcvpkt) && corrupt(rcvpkt): `udt_send(NAK)`; on
  rdt_rcv(rcvpkt) && notcorrupt(rcvpkt): extract, deliver_data, `udt_send(ACK)`.

## rdt2.0's fatal flaw and rdt2.1: sequence numbers

- **What happens if the ACK/NAK is corrupted?** The sender doesn't know what happened at
  the receiver; it can't just retransmit: possible **duplicate**.
- **Handling duplicates:** the sender retransmits the current packet if the ACK/NAK is
  corrupted; the sender adds a **sequence number** to each packet; the receiver discards
  (doesn't deliver up) a duplicate packet.
- **rdt2.1 sender:** a sequence number is added to the packet; two sequence numbers (0, 1)
  suffice (stop and wait); must check whether the received ACK/NAK is corrupted; twice
  as many states (the state must "remember" whether the "expected" packet should have
  sequence number 0 or 1).
- **rdt2.1 receiver:** must check whether the received packet is a duplicate (the state
  indicates whether 0 or 1 is the expected packet sequence number). Note: the receiver
  can not know whether its last ACK/NAK was received OK at the sender.

## rdt2.2: a NAK-free protocol

- Same functionality as rdt2.1, using ACKs only.
- Instead of a NAK, the receiver sends an ACK for the **last packet received OK**: the
  receiver must explicitly include the sequence number of the packet being ACKed.
- A **duplicate ACK** at the sender results in the same action as a NAK: retransmit the
  current packet. (TCP uses this approach to be NAK-free.)

## rdt3.0: channels with errors and loss

- **New channel assumption:** the underlying channel can also **lose** packets (data,
  ACKs). Checksum, sequence numbers, ACKs and retransmissions help, but are not quite
  enough.
- **Approach:** the sender waits a "reasonable" amount of time for an ACK.
  - It retransmits if no ACK is received in this time (a **countdown timer**: start the
    timer when sending a packet, interrupt after the "reasonable" time, stop the timer
    when the ACK arrives).
  - If the packet (or ACK) is just delayed (not lost), the retransmission will be a
    duplicate, but sequence numbers already handle this. The receiver must specify the
    sequence number of the packet being ACKed.
- Sender FSM (part): `sndpkt = make_pkt(0, data, checksum); udt_send(sndpkt);
  start_timer` → wait for ACK0; on timeout: `udt_send(sndpkt); start_timer`; on a
  corrupt packet or ACK1: do nothing (Λ); on ACK0: `stop_timer`, then wait for a call
  with sequence number 1.
- Scenarios: (a) no loss; (b) packet loss: timeout, resend pkt1; (c) ACK loss: timeout,
  resend pkt1, the receiver detects the duplicate and re-sends ACK1; (d) premature
  timeout / delayed ACK: the sender resends pkt1, the receiver detects the duplicate;
  the sender gets ACK1 twice, ignores the second.
- rdt3.0 is called the **alternating-bit protocol** (sequence numbers 0 and 1).

## Performance of rdt3.0 (stop-and-wait)

- **U_sender (utilization):** the fraction of time the sender is busy sending.
- **U_sender = (L/R) / (RTT + L/R)**
- Example: 1 Gbps link, 15 ms propagation delay (RTT = 30 ms), 8000-bit packet:
  - time to transmit the packet into the channel: D_trans = L/R = 8000 bits / 10^9 bps =
    **8 µs**
  - U_sender = 0.008 ms / (30 ms + 0.008 ms) = **0.00027**
  - The sender sends one packet (8000 bits) every 30.008 ms: a throughput of only about
    267 kbps over a 1 Gbps link. **The protocol limits the performance of the underlying
    infrastructure (channel).**

## Pipelined protocols

- **Pipelining:** the sender allows multiple "in-flight", yet-to-be-acknowledged
  packets. The range of sequence numbers must be increased; buffering is needed at the
  sender and/or receiver.
- Utilization with N packets in flight: **U_sender = N·(L/R) / (RTT + L/R)**. With 3
  packets pipelined in the example above: 3 × 0.008 / 30.008 = **0.0008** (3-packet
  pipelining increases utilization by a factor of 3).
- Two generic forms: **Go-Back-N** and **Selective Repeat**.

## Go-Back-N (GBN)

- **Sender:** a "window" of up to **N** consecutive transmitted but unACKed packets;
  a k-bit sequence number in the packet header.
- **Cumulative ACK:** ACK(n) ACKs all packets up to, and including, sequence number n.
  On receiving ACK(n): move the window forward to begin at n+1.
- **A timer for the oldest in-flight packet.** timeout(n): retransmit packet n and **all
  higher sequence number packets in the window**.
- **Receiver:** ACK-only: always send an ACK for the correctly received packet so far
  with the highest **in-order** sequence number. May generate duplicate ACKs; needs only
  to remember `rcv_base`. On receipt of an out-of-order packet: it can discard it (don't
  buffer) or buffer it (an implementation decision); re-ACK the packet with the highest
  in-order sequence number.
- **GBN in action** (window size 4): the sender sends pkt0-pkt3; pkt2 is lost; the
  receiver ACKs 0, 1, then receives pkt3, discards it and re-sends ACK1; the sender gets
  ACK0, ACK1 and sends pkt4, pkt5; the receiver discards pkt4, pkt5 and re-sends ACK1;
  pkt2's timer times out: the sender re-sends pkt2, pkt3, pkt4, pkt5.

## Selective Repeat (SR)

- The receiver **individually** acknowledges all correctly received packets, buffering
  packets as needed for eventual in-order delivery to the upper layer.
- The sender keeps a **timer for each unACKed packet**; on timeout it retransmits only
  that single unACKed packet. The sender window holds N consecutive sequence numbers and
  limits the sequence numbers of sent, unACKed packets.
- **Sender:** data from above: if the next available sequence number is in the window,
  send the packet. timeout(n): resend packet n, restart its timer. ACK(n) in
  [sendbase, sendbase+N−1]: mark packet n as received; if n is the smallest unACKed
  packet, advance the window base to the next unACKed sequence number.
- **Receiver:** packet n in [rcvbase, rcvbase+N−1]: send ACK(n); out-of-order: buffer;
  in-order: deliver (also deliver buffered, in-order packets), advance the window to the
  next not-yet-received packet. Packet n in [rcvbase−N, rcvbase−1]: send ACK(n) (again).
  Otherwise: ignore.
- **SR dilemma (window size versus sequence numbers):** example with sequence numbers
  0, 1, 2, 3 (base 4 counting) and window size 3: the receiver can't see the sender side;
  receiver behaviour is identical in two cases (new pkt0 versus retransmitted old pkt0),
  so duplicate data may be accepted as new. **Rule: window size ≤ half the sequence
  number space** (for k-bit sequence numbers, N ≤ 2^(k−1)).

## TCP: overview [RFCs 793, 1122, 2018, 5681, 7323]

- **Point-to-point:** one sender, one receiver.
- **Reliable, in-order byte stream:** no "message boundaries".
- **Full duplex data:** bidirectional data flow in the same connection; **MSS:**
  maximum segment size (the maximum amount of application-layer data in a segment;
  typically 1460 bytes so that the segment plus TCP/IP headers fit in a 1500-byte
  Ethernet frame).
- **Cumulative ACKs.**
- **Pipelining:** TCP congestion and flow control set the window size.
- **Connection-oriented:** handshaking (exchange of control messages) initializes the
  sender and receiver state before data exchange.
- **Flow controlled:** the sender will not overwhelm the receiver.

## TCP segment structure

- 32 bits wide; header fields:
  - **source port #**, **dest port #** (16 bits each)
  - **sequence number** (32 bits): counting **bytes** of data (not segments)
  - **acknowledgement number** (32 bits): the sequence number of the next expected byte;
    valid when the A bit is set
  - **header length** (4 bits, in 32-bit words), unused bits, and flags: **C, E**
    (congestion notification), **U** (urgent, not commonly used), **A** (ACK valid),
    **P** (push data now, not commonly used), **R, S, F** (RST, SYN, FIN: connection
    management)
  - **receive window** (16 bits): flow control, the number of bytes the receiver is
    willing to accept
  - **Internet checksum** (as in UDP), **urgent data pointer**
  - **options** (variable length)
  - **application data** (variable length)
- The TCP header is **20 bytes** without options (UDP's is 8 bytes).

## TCP sequence numbers and ACKs

- **Sequence numbers:** the byte-stream "number" of the **first byte** in the segment's
  data.
- **Acknowledgements:** the sequence number of the **next byte expected** from the other
  side; **cumulative ACK**.
- How the receiver handles out-of-order segments: the TCP spec doesn't say; it is up to
  the implementor (in practice they are buffered).
- **Simple telnet scenario:** the user types 'C': host A sends Seq=42, ACK=79, data='C';
  host B ACKs receipt of 'C' and echoes back 'C': Seq=79, ACK=43, data='C'; host A ACKs
  receipt of the echoed 'C': Seq=43, ACK=80.

## TCP round-trip time and timeout

- How to set the TCP timeout value? Longer than the RTT, but the RTT varies. Too short:
  premature timeout, unnecessary retransmissions. Too long: slow reaction to segment
  loss.
- **SampleRTT:** the measured time from segment transmission until ACK receipt; ignore
  retransmissions. SampleRTT varies, so we want a "smoother" estimated RTT: average
  several recent measurements, not just the current SampleRTT.
- **EstimatedRTT = (1 − α) · EstimatedRTT + α · SampleRTT**
  - an exponential weighted moving average (EWMA): the influence of a past sample
    decreases exponentially fast; typical value **α = 0.125**.
- **Timeout interval = EstimatedRTT + 4 · DevRTT** ("safety margin": a large variation in
  EstimatedRTT needs a larger margin).
- **DevRTT = (1 − β) · DevRTT + β · |SampleRTT − EstimatedRTT|**, typically **β = 0.25**
  (an EWMA of the SampleRTT deviation from EstimatedRTT).
- **Worked example:** EstimatedRTT = 100 ms, DevRTT = 5 ms, then a new SampleRTT =
  120 ms. Following RFC 6298 (deviation updated first, with the old estimate):
  DevRTT = 0.75 × 5 + 0.25 × |120 − 100| = 3.75 + 5 = **8.75 ms**;
  EstimatedRTT = 0.875 × 100 + 0.125 × 120 = **102.5 ms**;
  TimeoutInterval = 102.5 + 4 × 8.75 = **137.5 ms**. (If your slides update
  EstimatedRTT first and use the new value in DevRTT, follow the slides.)
- The initial timeout value is 1 second (RFC 6298); on a timeout, the timeout interval is
  **doubled** (exponential backoff) until a new ACK resets it from the estimates.

## TCP reliable data transfer: sender events

- **Event: data received from the application:** create a segment with sequence number
  seq # (the byte-stream number of the first data byte in the segment); start the timer
  if it is not already running (think of the timer as for the oldest unACKed segment;
  expiration interval: TimeOutInterval).
- **Event: timeout:** retransmit the segment that caused the timeout; restart the timer.
- **Event: ACK received:** if the ACK acknowledges previously unACKed segments: update
  what is known to be ACKed; start the timer if there are still unACKed segments.
- **Retransmission scenarios:** (1) lost ACK: timeout, resend Seq=92; (2) premature
  timeout: resend Seq=92, then a cumulative ACK=120 covers both segments; (3) cumulative
  ACK covers for an earlier lost ACK: ACK=100 lost, ACK=120 arrives before the timeout,
  so nothing is resent.

## TCP ACK generation [RFC 5681]

| Event at the receiver | TCP receiver action |
|---|---|
| Arrival of an in-order segment with the expected seq #; all data up to the expected seq # already ACKed | **Delayed ACK:** wait up to 500 ms for the next segment; if no next segment, send an ACK |
| Arrival of an in-order segment with the expected seq #; one other segment has an ACK pending | Immediately send a single cumulative ACK, ACKing both in-order segments |
| Arrival of an out-of-order segment with a higher-than-expected seq #: a gap detected | Immediately send a **duplicate ACK**, indicating the seq # of the next expected byte |
| Arrival of a segment that partially or completely fills the gap | Immediately send an ACK, provided the segment starts at the lower end of the gap |

## TCP fast retransmit

- If the sender receives **3 additional ACKs for the same data** ("triple duplicate
  ACKs"), it resends the unACKed segment with the smallest seq #: it is likely that the
  unACKed segment was lost, so don't wait for the timeout.
- Receipt of three duplicate ACKs indicates three segments were received after a missing
  segment: the lost segment is likely, so retransmit.

## TCP flow control

- **Question:** what happens if the network layer delivers data faster than the
  application layer removes data from the socket buffers?
- **Flow control:** the receiver controls the sender, so the sender won't overflow the
  receiver's buffer by transmitting too much, too fast.
- The TCP receiver "advertises" its free buffer space in the **rwnd** field of the TCP
  header. **RcvBuffer** size is set via socket options (typical default 4096 bytes); many
  operating systems auto-adjust RcvBuffer.
- **rwnd = RcvBuffer − [LastByteRcvd − LastByteRead]**
- The sender limits the amount of unACKed ("in-flight") data to the received rwnd:
  **LastByteSent − LastByteAcked ≤ rwnd**. This guarantees the receive buffer will not
  overflow.
- If rwnd = 0, the sender keeps sending segments with one data byte so it learns when
  the buffer has space again.

## TCP connection management: the 3-way handshake

- Before exchanging data, the sender and receiver "handshake": agree to establish a
  connection (each knowing the other is willing) and agree on connection parameters
  (for example the starting sequence numbers).
- **Why 2-way handshakes fail:** variable delays, retransmitted messages (for example
  req_conn(x)) due to message loss, message reordering, can't "see" the other side. Two
  failure scenarios: a **half-open connection** (no client) and a **duplicate data
  accepted** after the client terminated.
- **TCP 3-way handshake:**
  1. Client chooses an initial sequence number x and sends a **TCP SYN** message:
     SYNbit=1, Seq=x.
  2. Server chooses an initial sequence number y and sends a **TCP SYNACK** message,
     acking the SYN: SYNbit=1, Seq=y, ACKbit=1, ACKnum=x+1.
  3. The received SYNACK(x) indicates the server is live; the client sends an **ACK** for
     the SYNACK; this segment may contain client-to-server data: ACKbit=1, ACKnum=y+1.
     The received ACK(y) indicates the client is live.
- States: client CLOSED → SYN SENT → ESTAB; server LISTEN → SYN RCVD → ESTAB.

## Closing a TCP connection

- The client and server each close their side of the connection: send a TCP segment with
  **FIN bit = 1**.
- Respond to a received FIN with an ACK; on receiving a FIN, the ACK can be combined with
  one's own FIN.
- Simultaneous FIN exchanges can be handled.
- Client states: ESTAB → FIN_WAIT_1 (sent FIN) → FIN_WAIT_2 (got the ACK, can still
  receive data) → TIMED_WAIT (got the server's FIN, sent the ACK; wait 2 × the maximum
  segment lifetime) → CLOSED. Server: ESTAB → CLOSE_WAIT (can still send data) → LAST_ACK
  → CLOSED.

## Principles of congestion control

- **Congestion, informally:** "too many sources sending too much data too fast for the
  **network** to handle". Manifestations: **long delays** (queueing in router buffers)
  and **packet loss** (buffer overflow at routers).
- Different from flow control: flow control is one sender too fast for one receiver.
- **Scenario 1 (one router, infinite buffers, two flows, no retransmission):** maximum
  per-connection throughput is R/2; large delays as the arrival rate λin approaches
  capacity.
- **Scenario 2 (one router, finite buffers, retransmission):** the sender retransmits
  lost or timed-out packets. The application-layer input = output (λin = λout), but the
  transport-layer input includes retransmissions: λ'in ≥ λin. Costs: more work
  (retransmission) for a given receiver throughput; unneeded retransmissions (premature
  timeouts) waste link capacity.
- **Scenario 3 (four senders, multi-hop paths, timeout/retransmit):** when packets are
  dropped, any upstream transmission capacity and buffering used for that packet is
  wasted; throughput can collapse toward 0 as the offered load grows.
- **Insights:** throughput can never exceed capacity; delay increases as capacity is
  approached; loss/retransmission decreases effective throughput; un-needed duplicates
  further decrease effective throughput; upstream transmission capacity and buffering
  are wasted for packets lost downstream.
- **Approaches:** **end-end congestion control** (no explicit feedback from the network;
  congestion inferred from observed loss and delay; the approach taken by TCP) and
  **network-assisted congestion control** (routers provide direct feedback to sending or
  receiving hosts with flows passing through a congested router; may indicate the
  congestion level or explicitly set the sending rate: TCP ECN, ATM, DECbit protocols).

## TCP congestion control: AIMD

- **Approach:** senders can increase their sending rate until packet loss (congestion)
  occurs, then decrease the sending rate on the loss event.
- **Additive Increase:** increase the sending rate by **1 maximum segment size every RTT**
  until loss is detected.
- **Multiplicative Decrease:** **cut the sending rate in half** at each loss event.
- AIMD gives a **sawtooth** behaviour: probing for bandwidth.
- Multiplicative decrease detail: the sending rate is cut in half on loss detected by a
  **triple duplicate ACK** (TCP Reno), and cut to **1 MSS** when loss is detected by a
  **timeout** (TCP Tahoe).
- **Why AIMD?** A distributed, asynchronous algorithm, shown to optimize congested flow
  rates network-wide and to have desirable stability properties.

## TCP congestion control: details

- The sender limits transmission: **LastByteSent − LastByteAcked ≤ cwnd** (and also
  ≤ rwnd). cwnd (the congestion window) is dynamically adjusted in response to observed
  network congestion.
- **TCP sending behaviour:** roughly, send cwnd bytes, wait an RTT for ACKs, then send
  more bytes: **TCP rate ≈ cwnd / RTT bytes/sec**.

## TCP slow start

- When the connection begins, increase the rate **exponentially** until the first loss
  event: initially **cwnd = 1 MSS**; **double cwnd every RTT** (done by incrementing cwnd
  by 1 MSS for every ACK received).
- Summary: the initial rate is slow, but ramps up exponentially fast.
- **When should the exponential increase switch to linear?** When cwnd gets to **1/2 of
  its value before the timeout**. Implementation: a variable **ssthresh**; on a loss
  event, ssthresh is set to 1/2 of cwnd just before the loss event.

## TCP Tahoe and TCP Reno (with a worked example)

- **Slow start:** cwnd grows exponentially while cwnd < ssthresh.
- **Congestion avoidance:** once cwnd ≥ ssthresh, cwnd grows linearly (about +1 MSS per
  RTT).
- **On a timeout (both Tahoe and Reno):** ssthresh = cwnd/2; cwnd = 1 MSS; slow start
  again.
- **On a triple duplicate ACK:**
  - **TCP Tahoe:** treats it like a timeout: ssthresh = cwnd/2; cwnd = 1 MSS; slow start.
  - **TCP Reno (fast recovery):** ssthresh = cwnd/2; **cwnd = ssthresh + 3 MSS**; then
    linear growth.
- **Worked example:** a loss detected by 3 duplicate ACKs when cwnd = 12 MSS:
  ssthresh = 6. **Reno** continues from cwnd = 6 + 3 = **9 MSS** and grows linearly
  (9, 10, 11, ...). **Tahoe** drops to cwnd = **1 MSS**, then slow start: 1, 2, 4, 6
  (it reaches ssthresh = 6 and switches to linear growth: 7, 8, ...).

## TCP CUBIC

- Is there a better way than AIMD to "probe" for usable bandwidth?
- **Insight/intuition:** W_max, the sending rate at which congestion loss was detected;
  the congestion state of the bottleneck link has probably not changed much. After
  cutting the rate/window in half on loss, initially ramp to W_max faster, but then
  approach W_max more slowly.
- **TCP CUBIC:** K, the point in time when the TCP window size will reach W_max (K
  itself is tunable); increase W as a function of the **cube** of the distance between
  the current time and K: larger increases when further away from K, smaller increases
  (cautious) nearer K. TCP CUBIC is the default in Linux and the most popular TCP for
  popular Web servers.

## Delay-based congestion control and ECN

- **TCP and the congested "bottleneck link":** TCP (classic, CUBIC) increases its sending
  rate until packet loss occurs at some router's output: the bottleneck link. Goal:
  "keep the end-end pipe just full, but not fuller".
- **Delay-based TCP congestion control:** RTT_min, the minimum observed RTT
  (uncongested path); uncongested throughput with congestion window cwnd is
  cwnd/RTT_min. If the measured throughput is "very close" to the uncongested
  throughput, increase cwnd linearly (the path is not congested); if it is "far below",
  decrease cwnd linearly (the path is congested). Example: **BBR**, deployed on Google's
  (internal) backbone network.
- **Explicit congestion notification (ECN):** TCP deployments often implement
  network-assisted congestion control: two bits in the IP header (the ToS field) are
  marked by a network router to indicate congestion; the congestion indication is
  carried to the destination; the destination sets the ECE bit on the ACK segment to
  notify the sender of congestion. Involves both IP (IP header ECN bit marking) and TCP
  (TCP header C, E bit marking).

## TCP fairness and throughput

- **Fairness goal:** if K TCP sessions share the same bottleneck link of bandwidth R,
  each should have an average rate of **R/K**.
- **Is TCP fair?** Two competing TCP sessions: additive increase gives a slope of 1 as
  throughput increases; multiplicative decrease reduces throughput proportionally. The
  operating point converges to the equal bandwidth share line. Yes, under idealized
  assumptions: same RTT, a fixed number of sessions only in congestion avoidance.
- **Fairness and UDP:** multimedia apps often do not use TCP (they do not want the rate
  throttled by congestion control); instead they use UDP: send audio/video at a constant
  rate, tolerate packet loss. There is no "Internet police" policing the use of
  congestion control.
- **Fairness and parallel TCP connections:** an application can open multiple parallel
  connections between two hosts (web browsers do this). Example: a link of rate R with 9
  existing connections: a new app asking for 1 TCP gets rate R/10; a new app asking for
  11 TCPs gets about R/2.
- **Average TCP throughput** (ignoring slow start, assuming there is always data to
  send): with W the window size (in bytes) where loss occurs, the average window size
  (number of in-flight bytes) is 3/4·W, so **average throughput ≈ 0.75 · W / RTT**.
- **TCP over "long, fat pipes":** example: 1500-byte segments, 100 ms RTT, wanting
  10 Gbps throughput requires W = 83,333 in-flight segments; throughput in terms of the
  segment loss probability L [Mathis 1997]: **TCP throughput = 1.22 · MSS / (RTT · √L)**,
  so achieving 10 Gbps requires a loss rate of L = 2·10^−10: a very small loss rate.
  Versions of TCP exist for long, high-speed scenarios.

## Evolving transport-layer functionality: QUIC

- TCP and UDP have been the principal transport protocols for 40 years. Different
  "flavours" of TCP were developed for specific scenarios (long fat pipes, wireless
  networks with loss due to noise, long-delay links, data center networks, background
  traffic flows).
- Moving transport-layer functions to the application layer, on top of UDP: HTTP/3:
  **QUIC (Quick UDP Internet Connections)**: an application-layer protocol on top of
  UDP; increases the performance of HTTP; deployed on many Google servers and apps
  (Chrome, mobile YouTube app).
- QUIC adopts approaches from TCP for connection establishment, error control and
  congestion control: **error and congestion control** ("readers familiar with TCP's
  loss detection and congestion control will find algorithms here that parallel
  well-known TCP ones"); **connection establishment:** reliability, congestion control,
  authentication, encryption and state established in **one RTT** (versus TCP's
  handshake plus a separate TLS handshake: 2 serial handshakes); multiple
  application-level "streams" multiplexed over a single QUIC connection, with separate
  reliable data transfer and security per stream, and common congestion control (no HOL
  blocking between streams).

## Key formulas of Chapter 3 (summary)

| Quantity | Formula |
|---|---|
| Stop-and-wait utilization | U = (L/R) / (RTT + L/R) |
| Pipelined utilization (N packets) | U = N·(L/R) / (RTT + L/R) |
| SR window rule | N ≤ 2^(k−1) for k-bit sequence numbers |
| EstimatedRTT | (1 − α)·EstimatedRTT + α·SampleRTT, α = 0.125 |
| DevRTT | (1 − β)·DevRTT + β·abs(SampleRTT − EstimatedRTT), β = 0.25 |
| TimeoutInterval | EstimatedRTT + 4·DevRTT |
| Receive window | rwnd = RcvBuffer − (LastByteRcvd − LastByteRead) |
| Sending limit | LastByteSent − LastByteAcked ≤ min(cwnd, rwnd) |
| TCP rate | ≈ cwnd / RTT |
| Average TCP throughput | ≈ 0.75 · W / RTT |
| Throughput from loss rate | 1.22 · MSS / (RTT · √L) |
| Reno on triple dup ACK | ssthresh = cwnd/2, cwnd = ssthresh + 3 |
| Tahoe on triple dup ACK, any timeout | ssthresh = cwnd/2, cwnd = 1 MSS |
