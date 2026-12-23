"""Number questions for Computer Networks (practice.py). Every wrong answer is one typical mistake."""
import ipaddress
import math

from practice import Again, ask, makes, number as n


NTH = ("", "first", "second", "third", "fourth", "fifth", "sixth", "seventh")


# ---------- Chapter 1 ----------

@makes("packet_delay")
def one_delay(rng, hard):
    size, rate, km = rng.choice([500, 1000, 1250, 1500]), rng.choice([1, 2, 5, 10]), rng.choice([200, 600, 1000, 2000, 3000])
    trans, prop = size * 8 / (rate * 1e6) * 1000, km / 200
    story = f"A packet of {n(size)} bytes goes over a link of {rate} Mbps that is {n(km)} km long. The signal travels at 2 × 10⁸ m/s."
    if rng.random() < .5:
        return ask("transmission delay", f"{story} How long is the **transmission delay**?", (trans, f"L / R = {n(size * 8)} bits / {rate} Mbps."),
                   [(size / (rate * 1e6) * 1000, "You used bytes. The rate is in bits per second, so the packet must be in bits: times 8."),
                    (prop, "That is the propagation delay: distance / speed. The transmission delay is how long it takes to push all bits onto the link."),
                    (trans + prop, "That is both delays together. The question asks only about pushing the packet onto the link.")],
                   "How many bits have to be pushed onto the link, and how many fit per second?",
                   [f"{n(size)} bytes × 8 = {n(size * 8)} bits", f"R = {rate} Mbps = {n(rate * 1e6)} bits per second", f"{n(size * 8)} / {n(rate * 1e6)} s = {n(trans)} ms"], "ms")
    return ask("propagation delay", f"{story} How long is the **propagation delay**?", (prop, f"Distance / speed = {n(km * 1000)} m / (2 × 10⁸ m/s)."),
               [(trans, "That is the transmission delay, L / R. The propagation delay does not depend on the packet's size at all."),
                (km / 300, "You used 3 × 10⁸ m/s, the speed of light in empty space. In a cable it is about 2 × 10⁸ m/s."),
                (trans + prop, "That is both delays together. The question asks only about one bit's trip through the cable.")],
               "One single bit travels through the cable. What decides how long that takes?",
               [f"Distance: {n(km)} km = {n(km * 1000)} m", f"{n(km * 1000)} / 200,000,000 s = {n(prop)} ms"], "ms")


@makes("packet_switching")
def store_and_forward(rng, hard):
    size, rate, links, many = rng.choice([1000, 1250, 1500]), rng.choice([1, 2, 4, 10]), rng.randint(2, 5), rng.randint(3, 8) if hard else 1
    one = size * 8 / (rate * 1e6) * 1000
    what = f"{many} packets of {n(size)} bytes, one right after the other," if many > 1 else f"one packet of {n(size)} bytes"
    right = (links + many - 1) * one
    wrong = [(one * many, "That is the time for one link. But a router must receive the whole packet first, before it sends it on: every link adds a transmission delay."),
             ((links + many) * one, f"One too many. Count the links, not the devices: there are {links} links." if many == 1 else "One too many: the last packet leaves after the " + f"{many - 1} packets before it, and then crosses {links} links."),
             (right / 8, "You forgot to change bytes into bits: times 8.")]
    if many > 1:
        wrong.insert(0, (links * many * one, "That would be right if each packet waited until the one before it had arrived. But they follow each other: while packet 1 is on link 2, packet 2 is already on link 1."))
    return ask("store and forward", f"A host sends {what} over **{links} links**, each {rate} Mbps, with store-and-forward routers between them. After how long has everything arrived? (No other delays.)",
               (right, f"({links} links + {many} packets − 1) × {n(one)} ms." if many > 1 else f"{links} links × {n(one)} ms each."), wrong,
               "Each router waits for the whole packet before it sends it on.",
               [f"One packet on one link: {n(size * 8)} bits / {rate} Mbps = {n(one)} ms"] + ([f"The first packet needs {links} × {n(one)} = {n(links * one)} ms", f"The other {many - 1} arrive one after the other, {n(one)} ms apart"] if many > 1 else [])
               + [f"Together: {n(right)} ms"], "ms")


@makes("circuit_switching")
def users_on_a_link(rng, hard):
    each, active = rng.choice([.1, .2, .5, 1]), rng.choice([10, 20, 25])
    users = rng.choice([10, 15, 20, 30])
    link = each * users
    return ask("circuit users", f"A link has {n(link)} Mbps. Each user needs {n(each)} Mbps while active, and is active {active}% of the time. How many users can use it with **circuit switching**?",
               (users, "Every circuit reserves its full rate all the time, active or not."),
               [(round(users * 100 / active), f"You counted on users being active only {active}% of the time. That is what packet switching can do. A circuit stays reserved, even when nothing is sent."),
                (users * 2, "Twice as many would need twice the rate of the link."), ("as many as you like", "That is closer to packet switching: more users just make the queue longer. With circuit switching, a user without a free circuit is refused.")],
               "A circuit is reserved for one user, even while that user reads and sends nothing.", [f"{n(link)} Mbps / {n(each)} Mbps for each user = {users} users"], "users", typed=True)


@makes("circuit_switching")
def tdm_file(rng, hard):
    slots, rate, bits, setup = rng.choice([8, 16, 24, 32]), rng.choice([1.536, 2.048, 6.4]), rng.choice([320000, 640000, 1280000]), rng.choice([.5, 1])
    share = rate * 1e6 / slots
    t = bits / share
    return ask("TDM circuit", f"A link of {rate} Mbps uses TDM: each frame has {slots} slots, one for each circuit. Setting up a circuit takes {n(setup)} s. How long does it take to send a file of {n(bits)} bits over **one circuit**?",
               (t + setup, "Set-up time, plus the file over one slot's share of the link."),
               [(bits / (rate * 1e6) + setup, f"You used the whole link. One circuit gets only one of the {slots} slots."), (t, "Almost: you forgot the time to set up the circuit."),
                (t * 8 + setup, "The file is already in bits: no times 8 here.")],
               "First find the rate of one circuit.", [f"One circuit: {rate} Mbps / {slots} = {n(share / 1000)} kbps", f"File: {n(bits)} / {n(share)} = {n(t)} s", f"Plus {n(setup)} s set-up: {n(t + setup)} s"], "s")


@makes("throughput")
def bottleneck(rng, hard):
    many = rng.choice([5, 10, 20])
    rs, rc, core = rng.choice([2, 5, 8, 10]), rng.choice([1, 4, 6, 20]), rng.choice([10, 30, 50, 100])
    share, right = core / many, 0
    right = min(rs, rc, share)
    if sorted([rs, rc, share])[1] == right:
        raise Again
    names = {rs: "the server's link", rc: "the client's link", share: "its share of the shared link"}
    wrong = [(v, f"That is {names[v]}. But the data must also pass a slower place: {names[right]}, {n(right)} Mbps.") for v in (rs, rc, share) if v != right]
    wrong += [(core, f"{many} connections share that link, so one of them gets only {n(share)} Mbps of it."), ((rs + rc) / 2, "The rates are not averaged. The slowest link decides: the bottleneck.")]
    return ask("bottleneck", f"A server's link has {rs} Mbps, the client's link {rc} Mbps, and between them is a link of {core} Mbps that **{many} connections** share equally. What throughput does one connection get?",
               (right, f"The smallest of the three: {names[right]}."), wrong, "Think of water through three pipes, one after the other. Which one decides?",
               [f"Share of the middle link: {core} / {many} = {n(share)} Mbps", f"The smallest of {rs}, {rc} and {n(share)} is {n(right)} Mbps"], "Mbps")


@makes("encapsulation", "protocol_layers")
def frame_size(rng, hard):
    m, udp = rng.choice([100, 200, 400, 600, 1000, 1200]), rng.random() < .35
    top, name = (8, "UDP") if udp else (20, "TCP")
    right = m + top + 20 + 18
    return ask("frame size", f"An application sends a message of {n(m)} bytes with {name}. The headers are: {name} {top} bytes, IP 20 bytes, Ethernet 18 bytes. How big is the **frame** on the link?",
               (right, "Every layer puts its own header around what it gets from above."),
               [(right - 18, "That is the IP datagram. The link layer adds its header too."), (m + top, f"That is only the {name} segment. The network layer and the link layer also add a header."),
                (m + 18, "Only one header? The transport layer and the network layer add theirs too, each inside the next."), (m, "That is only the message itself, without any header.")],
               "Go down the layers one by one, and add each header.",
               [f"Segment: {n(m)} + {top} = {n(m + top)} bytes", f"Datagram: {n(m + top)} + 20 = {n(m + top + 20)} bytes", f"Frame: {n(m + top + 20)} + 18 = {n(right)} bytes"], "bytes")


@makes("loss_and_traceroute")
def traceroute_ttl(rng, hard):
    routers = rng.randint(4, 9)
    k = rng.randint(2, routers - 1)
    return ask("traceroute", f"There are {routers} routers between you and a server. Traceroute sends a packet with **TTL = {k}**. Who answers?",
               (f"router {k}", f"Every router takes 1 off the TTL. At router {k} it reaches 0, so router {k} drops the packet and reports it."),
               [(f"router {k + 1}", f"The packet never gets that far: router {k} takes off the last 1 and drops it."), (f"router {k - 1}", "One too early: there, the TTL is still 1."),
                ("the server", f"Only a TTL larger than {routers} reaches the server."), ("all routers on the way", "Only the router where the TTL reaches 0 answers.")],
               "Each router takes 1 off the TTL. Where does it become 0?", [f"After router 1: TTL {k - 1}", f"After router {k}: TTL 0. This router drops it and sends an ICMP message back"], typed=False)


# ---------- Chapter 2 ----------

@makes("persistent_http", "http_overview")
def page_load(rng, hard):
    rtt, m = rng.choice([20, 40, 50, 80, 100]), rng.choice([4, 6, 8, 10, 12])
    kind = rng.choice(["non-persistent", "persistent without pipelining", "persistent with pipelining"] + (["parallel"] if hard else []))
    k = rng.choice([3, 5, 6])
    values = {"non-persistent": 2 * rtt * (m + 1), "persistent without pipelining": 2 * rtt + m * rtt, "persistent with pipelining": 3 * rtt, "parallel": 2 * rtt + math.ceil(m / k) * 2 * rtt}
    say = {"non-persistent": "non-persistent HTTP, one connection after the other", "persistent without pipelining": "one persistent connection, without pipelining",
           "persistent with pipelining": "one persistent connection, with pipelining", "parallel": f"non-persistent HTTP with {k} connections at the same time"}
    why = {"non-persistent": "That is non-persistent HTTP: a new connection (2 RTT) for every object.", "persistent without pipelining": "That is one connection where each request waits for the answer before it.",
           "persistent with pipelining": "That is pipelining: all requests go out at once.", "parallel": f"That is {k} new connections at a time."}
    steps = {"non-persistent": ["Each object: 1 RTT for the connection + 1 RTT for request and answer = 2 RTT", f"{m} objects + the page itself = {m + 1}", f"{m + 1} × 2 × {rtt} ms = {n(values[kind])} ms"],
             "persistent without pipelining": [f"Connection and page: 2 × {rtt} = {2 * rtt} ms", f"Then 1 RTT for each of the {m} objects: {m} × {rtt} = {m * rtt} ms", f"Together {n(values[kind])} ms"],
             "persistent with pipelining": [f"Connection and page: 2 × {rtt} = {2 * rtt} ms", f"All {m} objects are asked for at once: 1 more RTT, {rtt} ms", f"Together {n(values[kind])} ms"],
             "parallel": [f"The page itself: 2 × {rtt} = {2 * rtt} ms", f"{m} objects, {k} at a time: {math.ceil(m / k)} rounds of 2 RTT", f"Together {n(values[kind])} ms"]}
    wrong = [(values[o], why[o]) for o in values if o != kind and (o != "parallel" or hard)]
    if kind == "non-persistent":
        wrong.insert(0, (2 * rtt * m, "You forgot the page itself: the HTML file is an object too, so there is one more."))
    else:
        wrong.insert(0, (values[kind] - rtt, "One RTT is missing: opening the TCP connection takes one before the first request."))
    return ask("page load time", f"A web page has a small HTML file and **{m} small images** on the same server. The RTT is {rtt} ms, and sending the files takes no time. How long does it take to load everything with **{say[kind]}**?",
               (values[kind], steps[kind][-1] + "."), wrong, "Count round trips: one to open a connection, one for a request and its answer.", steps[kind], "ms")


@makes("web_caching")
def cache_load(rng, hard):
    link, rate, kbit, hit = rng.choice([2, 5, 10, 15]), rng.choice([10, 15, 20, 40]), rng.choice([100, 200, 500]), rng.choice([.2, .3, .4, .5, .6])
    load = rate * kbit / 1000
    if not .5 <= load / link < 1:
        raise Again
    return ask("cache and access link", f"Browsers ask for {rate} objects a second, each {kbit} kbit. The access link has {link} Mbps. A web cache answers **{n(hit * 100)}%** of the requests. How busy is the access link now?",
               ((1 - hit) * load / link * 100, "Only the requests that the cache cannot answer use the access link."),
               [(load / link * 100, "That is without the cache."), (hit * load / link * 100, "These are the requests that the cache does answer. They never use the access link."), ((1 - hit) * 100, "That is the share of requests that go out. Now see how much of the link they need.")],
               "Which requests still have to use the access link?", [f"All requests: {rate} × {kbit} kbit = {n(load)} Mbps", f"Not in the cache: {n((1 - hit) * 100)}% of that = {n((1 - hit) * load)} Mbps", f"{n((1 - hit) * load)} / {link} = {n((1 - hit) * load / link * 100)}%"], "%")


@makes("dns")
def dns_messages(rng, hard):
    case = rng.choice(["nothing", "tld", "answer"])
    know = {"nothing": "Its local DNS server has **nothing** in its cache.", "tld": "Its local DNS server already knows the address of the **.com TLD server**, but nothing more.", "answer": "Its local DNS server has the **answer in its cache**."}
    right = {"nothing": 8, "tld": 6, "answer": 2}
    lines = {"nothing": ["Host asks its local DNS server, and gets the answer from it: 2 messages", "Local server ↔ root, ↔ TLD, ↔ authoritative: 3 × 2 = 6 messages", "Together 8"],
             "tld": ["Host ↔ local DNS server: 2 messages", "The root is skipped. Local server ↔ TLD, ↔ authoritative: 4 messages", "Together 6"], "answer": ["Host asks, local server answers from its cache: 2 messages"]}
    name = rng.choice(["www.amazon.com", "shop.example.com", "mail.company.com"])
    why = {8: "That is the full trip with an empty cache: local server, root, TLD and authoritative server.", 6: "That is the trip without the root server.", 2: "That is only right when the local server already knows the answer.",
           4: "It knows the answer already, so it asks nobody." if case == "answer" else "More servers are asked than that. Draw every question, and every answer.", 3: "Every question gets an answer, so the number must be even."}
    return ask("DNS messages", f"A host looks up {name} with iterated queries. {know[case]} How many DNS messages are sent in all (questions and answers)?",
               (right[case], lines[case][-1] + "."), [(v, why[v]) for v in (8, 6, 2, 4, 3) if v != right[case]], "Draw it: who asks whom? Every question gets an answer.", lines[case], "messages")


@makes("p2p_file_distribution", "app_architectures")
def distribution_time(rng, hard):
    f, us, many, down, up = rng.choice([4, 8, 10, 15]), rng.choice([20, 30, 40]), rng.choice([10, 20, 50, 100]), rng.choice([2, 4, 5]), rng.choice([.5, 1, 2])
    p2p = rng.random() < .55
    a, b, c, d = f * 1000 / us, f * 1000 / down, many * f * 1000 / us, many * f * 1000 / (us + many * up)
    right = max(a, b, d) if p2p else max(c, b)
    text = f"A server (upload {us} Mbps) gives a file of {f} Gbit to **{many} peers**. Each peer downloads with {down} Mbps and uploads with {n(up)} Mbps. How long does it take at least with **{'P2P' if p2p else 'client-server'}**?"
    names = [(a, "the time for the server to send one copy"), (b, "the time for one peer to download the file"), (c, "the time for the server to send all copies alone"), (d, "the time for everybody together to upload all copies")]
    wrong = [(v, f"That is {w}." + (" With P2P, the peers help to upload." if p2p and v == c else " In client-server, the peers do not upload." if not p2p and v == d else " Another part takes longer.")) for v, w in names if abs(v - right) > 1]
    steps = [f"One peer must download it: {f} Gbit / {down} Mbps = {n(b, 0)} s"] + ([f"The server must send one copy: {n(a, 0)} s", f"All {many} copies, with everybody uploading: {many * f} Gbit / ({us} + {many} × {n(up)}) Mbps = {n(d, 0)} s"] if p2p
             else [f"The server must send {many} copies: {many * f} Gbit / {us} Mbps = {n(c, 0)} s"]) + [f"The longest of these decides: {n(right, 0)} s"]
    return ask("file distribution", text, (right, "The slowest part decides."), wrong, "Several things must happen. The one that takes longest decides.", steps, "s", digits=0)


@makes("video_streaming_cdn")
def dash_choice(rng, hard):
    rates = rng.choice([[.5, 1, 2.5, 5, 8], [1, 3, 5, 10], [.7, 1.5, 3, 6, 12]])
    k = rng.randint(1, len(rates) - 2)
    now = round(rates[k] + (rates[k + 1] - rates[k]) * rng.choice([.3, .5, .7]), 1)
    if now in rates:
        raise Again
    return ask("DASH", f"A video is stored in these versions: {', '.join(n(r) for r in rates)} Mbps. The player measures that it can download with **{n(now)} Mbps** right now. Its buffer is almost empty. Which version does DASH ask for next?",
               (rates[k], f"The best version that still fits into {n(now)} Mbps."), [(rates[k + 1], f"That needs more than {n(now)} Mbps. The buffer would run empty, and the video would stop."),
                (rates[0], "That works, but a better picture would fit too."), (now, "The server has no such version. The player must choose one of the stored ones."), (rates[-1], "The best picture, but far too fast for this connection.")],
               "Which versions can be downloaded faster than they are played?", [f"Versions below {n(now)} Mbps: {', '.join(n(r) for r in rates if r < now)}", f"The best of them: {n(rates[k])} Mbps"], "Mbps")


# ---------- Chapter 3 ----------

@makes("multiplexing", "processes_and_sockets")
def how_many_sockets(rng, hard):
    hosts = [f"{rng.randint(20, 200)}.{rng.randint(1, 250)}.{rng.randint(1, 250)}.{rng.randint(1, 250)}" for _ in range(2)]
    ports = rng.sample(range(20000, 60000), 2)
    rows = [(hosts[0], ports[0]), (hosts[1], ports[0]), (hosts[0], ports[1]), (hosts[0], ports[0])]
    rng.shuffle(rows)
    tcp = rng.random() < .6
    right = 3 if tcp else 1
    why = {1: "That would be right for UDP: there, only the destination port counts.", 2: "Two hosts, but that is not what decides: the source port counts too.", 4: "Two of the four came from the same address and the same port: they belong to the same connection.", 3: "That would be right for TCP. UDP looks only at the destination port."}
    return ask("demultiplexing", f"These four {'TCP segments' if tcp else 'UDP segments'} arrive at a server, all for port {80 if tcp else 53}. The server uses {'one socket for each connection' if tcp else 'UDP'}. To how many **different sockets** do they go?",
               (right, "TCP looks at four things: source address, source port, destination address and destination port." if tcp else "A UDP socket is found by the destination port alone."),
               [(v, why[v]) for v in (1, 2, 3, 4) if v != right], "What does the transport layer look at to find the socket? TCP and UDP differ here.",
               ["TCP: a socket for every different (source address, source port, destination address, destination port)", "Two of the rows are the same, so there are 3"] if tcp else ["UDP: only the destination port counts", "All four go to port 53: one socket"],
               "sockets", table=[["Source address", "Source port"], [[a, str(p)] for a, p in rows]])


def _wrap(a, b, bits):
    s = a + b
    return (s & (2 ** bits - 1)) + (s >> bits)


@makes("udp", "error_detection")
def checksum(rng, hard):
    bits = 8
    a, b = rng.randrange(128, 256), rng.randrange(96, 256)
    if a + b < 257:
        raise Again
    s, mask = _wrap(a, b, bits), 255

    def show(v):
        t = format(v & mask, "08b")
        return t[:4] + " " + t[4:]
    right = ~s & mask
    return ask("checksum", f"Two 8-bit words: `{show(a)}` and `{show(b)}`. What is their **Internet checksum**? (Real ones use 16 bits, the steps are the same.)",
               (show(right), "Add, bring the carry around, then flip every bit."),
               [(show(s), "That is the sum. The checksum is the sum with every bit flipped."), (show(~(a + b) & mask), "The carry fell off. In this sum it is added again at the right end."),
                (show(a + b), "Two steps are missing: add the carry at the right end, then flip every bit."), (show(a ^ b), "That is XOR. The checksum uses a real sum, with carries.")],
               "Three steps: add, bring the carry around, flip.", [f"Sum: {format(a + b, '09b')}, with a carry of 1", f"Add the carry at the right end: {show(s)}", f"Flip every bit: {show(right)}"])


@makes("rdt3_stop_and_wait")
def stop_and_wait_use(rng, hard):
    size, rate, rtt, w = rng.choice([1000, 1250, 1500]), rng.choice([2, 5, 10, 20]), rng.choice([20, 30, 50, 80]), rng.choice([3, 4, 5]) if hard else 1
    t = size * 8 / (rate * 1e6) * 1000
    u = 100 * w * t / (rtt + t)
    if u > 80:
        raise Again
    return ask("utilization", f"Packets have {n(size)} bytes, the link has {rate} Mbps, the RTT is {rtt} ms. How busy is the sender with " + ("**stop-and-wait**?" if w == 1 else f"**a window of {w} packets**?"),
               (u, f"It sends for {n(w * t)} ms out of every {n(rtt + t)} ms."),
               [(100 * w * (t / 8) / (rtt + t / 8), "You forgot to change bytes into bits: times 8."), (100 * w * t / (rtt / 2 + t), "You counted only one way. The sender waits for the ACK too, so it is the whole RTT.")]
               + ([(100 * t / (rtt + t), f"That is stop-and-wait. With a window of {w}, the sender sends {w} packets in each round.")] if w > 1 else [(100 * t / rtt * 5, "The sender sends one packet, then it waits for the ACK."), (100 - u, "That is how long it only waits.")]),
               "In one round, how long does it send, and how long is the whole round?", [f"One packet takes {n(size * 8)} / {n(rate * 1e6)} s = {n(t)} ms to send", f"One round: {n(t)} ms + RTT {rtt} ms = {n(rtt + t)} ms", f"{n(w * t)} / {n(rtt + t)} = {n(u)}%"], "%")


def _list(a, b):
    return f"{a} to {b}" if b - a > 5 else ", ".join(str(x) for x in range(a, b + 1))


@makes("go_back_n")
def gbn_resend(rng, hard):
    w, lost = rng.choice([4, 5, 6]), rng.randint(1, 6)
    return ask("GBN timeout", f"**Go-Back-N**, window {w}. The sender has sent packets {_list(0, lost + w - 1)}. Only packet **{lost}** got lost. The timer runs out. Which packets does the sender send again?",
               (_list(lost, lost + w - 1), "It goes back to the lost packet and sends everything from there again: the receiver threw the later ones away."),
               [(str(lost), "That would be Selective Repeat. The Go-Back-N receiver threw away everything after the gap, so those packets are needed again too."),
                (_list(lost + 1, lost + w - 1), "And the lost packet itself? It is the first one the receiver needs."), (_list(0, lost + w - 1), f"Packets {_list(0, lost - 1) if lost > 1 else '0'} arrived and were acknowledged. They are done."),
                (_list(lost, lost + w), f"One too many: packet {lost + w} was never sent, it is outside the window.")],
               "What did the receiver do with the packets that came after the gap?", [f"Packets up to {lost - 1} arrived in order: acknowledged", f"Packet {lost} is missing, so the receiver throws away {_list(lost + 1, lost + w - 1)}", f"All of them again: {_list(lost, lost + w - 1)}"])


@makes("go_back_n")
def gbn_ack(rng, hard):
    w, base = rng.choice([4, 5]), rng.randint(2, 8)
    k = base + rng.randint(1, w - 2)
    if rng.random() < .5:
        return ask("GBN receiver", f"**Go-Back-N**: the receiver waits for packet {base}. Packet **{k + 1}** arrives. What does the receiver do?",
                   (f"throws it away and sends ACK {base - 1} again", f"It only takes the next packet in order. ACK {base - 1} says: everything up to {base - 1} is here."),
                   [(f"keeps it and sends ACK {k + 1}", "That is Selective Repeat. The Go-Back-N receiver has no place to keep packets that come too early."), (f"throws it away and sends ACK {k + 1}", f"ACK {k + 1} would mean that everything up to {k + 1} has arrived. That is not true."),
                    ("throws it away and stays silent", f"It sends an ACK for every packet that arrives: ACK {base - 1} again, the last good one."), (f"asks for packet {base} with a NAK", "Go-Back-N has no NAK. The repeated ACK says the same.")],
                   "The Go-Back-N receiver is simple: it knows only the next number it waits for.", [f"It waits for {base}, but {k + 1} comes: too early", f"It throws it away, and repeats its last ACK: {base - 1}"], typed=False)
    return ask("GBN window", f"**Go-Back-N**, window {w}. The oldest packet without an ACK is {base}. Now **ACK {k}** arrives. Which packets are in the window now?",
               (_list(k + 1, k + w), f"ACK {k} is cumulative: everything up to {k} has arrived. So the window starts at {k + 1}."),
               [(_list(base + 1, base + w), f"The window does not move one step for one ACK. ACK {k} means: everything up to {k} is there."), (_list(k, k + w - 1), f"Packet {k} is done. The window starts at the oldest packet without an ACK."), (_list(base, base + w - 1), "That was the window before the ACK.")],
               "In Go-Back-N, ACKs are cumulative. What does this one say about the packets before it?", [f"ACK {k}: packets up to {k} have arrived", f"The window starts at {k + 1} and holds {w} packets"])


@makes("selective_repeat")
def sr_choices(rng, hard):
    if rng.random() < .5:
        w, lost = rng.choice([4, 5, 6]), rng.randint(1, 6)
        return ask("SR timeout", f"**Selective Repeat**, window {w}. Packets {_list(0, lost + w - 1)} are sent, only packet **{lost}** got lost. Its timer runs out. What is sent again?",
                   (str(lost), "Only the lost one. The receiver has kept the later packets."), [(_list(lost, lost + w - 1), "That is Go-Back-N. Here the receiver keeps the packets that came after the gap."),
                    (_list(lost + 1, lost + w - 1), "These arrived and are waiting at the receiver."), (_list(0, lost), f"Everything before {lost} was acknowledged one by one.")],
                   "What does the receiver do with packets that come too early?", [f"The receiver keeps {_list(lost + 1, lost + w - 1)} and acknowledges each of them", f"Only packet {lost} has no ACK, and each packet has its own timer"])
    m = rng.choice([2, 3, 4, 5])
    return ask("SR window", f"Sequence numbers have **{m} bits**. What is the largest window that Selective Repeat may use?", (2 ** (m - 1), f"At most half of the {2 ** m} numbers."),
               [(2 ** m - 1, "That is the limit for Go-Back-N. With Selective Repeat, the receiver could take an old packet for a new one."), (2 ** m, "Then the receiver could not tell a new packet from a repeated one."), (m, "The bits give 2 to the power of " + f"{m} numbers.")],
               "New packets and repeated packets must never have the same number.", [f"{m} bits give {2 ** m} different numbers", f"The window may be at most half of that: {2 ** (m - 1)}"], "packets")


@makes("tcp_segments")
def ack_number(rng, hard):
    seq, size = rng.randrange(1000, 9000, 10), rng.choice([100, 200, 500, 1000, 1460])
    if hard:
        k = rng.randint(3, 6)
        return ask("sequence numbers", f"TCP sends a big file in segments of {n(size)} bytes. The first one has sequence number {seq}. What is the sequence number of segment number **{k}**?",
                   (seq + (k - 1) * size, f"{k - 1} segments come before it."), [(seq + k * size, f"That is the next one. Before segment {k}, only {k - 1} segments were sent."), (seq + k - 1, "TCP counts bytes, not segments."), (seq + (k - 1) * size + 1, "The first byte of a segment is the one after the last byte of the segment before: no extra 1.")],
                   "TCP numbers bytes. How many bytes came before?", [f"{k - 1} segments × {n(size)} bytes = {n((k - 1) * size)} bytes before it", f"{seq} + {n((k - 1) * size)} = {seq + (k - 1) * size}"], plain=True)
    return ask("ACK numbers", f"Host A sends a TCP segment with **sequence number {seq}** and **{n(size)} bytes** of data. Everything before it has arrived. Which ACK number does host B send back?",
               (seq + size, "The ACK number is the next byte that B waits for."), [(seq + size - 1, "That is the last byte that arrived. The ACK number names the next one that is expected."), (seq + 1, "TCP counts bytes, not segments."), (seq, "That byte has just arrived. B waits for the ones after it.")],
               "The ACK number says: this byte I want next.", [f"The segment holds the bytes {seq} to {seq + size - 1}", f"B waits for byte {seq + size}"], plain=True)


@makes("tcp_rtt_timeout")
def rtt_step(rng, hard):
    est, sample, dev = rng.choice([80, 100, 120, 160, 200]), 0, rng.choice([4, 5, 8, 10])
    sample = est + rng.choice([-40, -24, 16, 24, 40, 64])
    if rng.random() < .5:
        return ask("timeout", f"TCP has EstimatedRTT = {est} ms and DevRTT = {dev} ms. How long is the **timeout**?", (est + 4 * dev, "EstimatedRTT plus 4 times DevRTT."),
                   [(est + dev, "The safety margin is 4 times DevRTT, not once."), (est, "Without a margin, every ACK that comes a little late would cause a needless retransmission."), (4 * est + dev, "The other way round: DevRTT is taken 4 times."), (2 * est, "TCP does not simply double it. (It does that only after a timeout.)")],
                   "The estimate, plus a safety margin that grows when the RTT jumps around.", [f"TimeoutInterval = {est} + 4 × {dev} = {est + 4 * dev} ms"], "ms")
    right = .875 * est + .125 * sample
    return ask("EstimatedRTT", f"EstimatedRTT is {est} ms. A new sample arrives: **SampleRTT = {sample} ms**. With α = 0.125, what is the new EstimatedRTT?", (right, "Seven eighths of the old estimate, one eighth of the new sample."),
               [(.125 * est + .875 * sample, "You swapped the weights. The old estimate keeps 0.875, so one strange sample changes little."), ((est + sample) / 2, "Not the plain average: the new sample counts only one eighth."), (sample, "TCP does not jump to the newest sample. It moves towards it, step by step."), (est + .125 * sample, "The old estimate must be multiplied by 0.875 first.")],
               "Which one should count more: many old measurements or one new one?", [f"0.875 × {est} = {n(.875 * est)}", f"0.125 × {sample} = {n(.125 * sample)}", f"Together {n(right)} ms"], "ms")


@makes("tcp_reliable_transfer")
def acks_with_a_gap(rng, hard):
    seq, size, k = rng.randrange(100, 900, 100), rng.choice([20, 50, 100]), rng.choice([3, 4])
    s = [seq + i * size for i in range(k + 1)]
    gap = s[1]
    if rng.random() < .5:
        return ask("duplicate ACKs", f"Segments with sequence numbers {', '.join(map(str, s))} are sent, {size} bytes each. The one with **{gap} gets lost**, all others arrive in order. Which ACK numbers come back?",
                   (", ".join([str(gap)] * k), f"After the gap, TCP can only repeat: I still wait for byte {gap}."),
                   [(", ".join([str(s[1])] + [str(x + size) for x in s[2:]]), "TCP ACKs are cumulative. An ACK with a higher number would say that the lost bytes have arrived too."), (", ".join(map(str, s[:1] + s[2:])), "An ACK names the next byte that is expected, not the segment that came."), (str(gap), "Every arriving segment causes an ACK here, also the ones after the gap. That is how the sender notices the loss.")],
                   "Each arriving segment triggers an ACK with the next byte that is still missing.", [f"{s[0]} arrives: ACK {gap}", f"{gap} is missing. Each later segment gives ACK {gap} again"], typed=False)
    return ask("lost ACK", f"Host A sends two segments: sequence number {s[0]} and {s[1]}, {size} bytes each. Both arrive. **ACK {s[1]} gets lost**, but **ACK {s[2]}** arrives before the timeout. What does A send again?",
               ("nothing", f"ACK {s[2]} is cumulative: it says that all bytes before {s[2]} have arrived."), [(f"the segment with {s[0]}", f"Its own ACK is lost, but ACK {s[2]} covers it too."), ("both segments", "Both arrived, and the ACK that came says so."), (f"the segment with {s[1]}", f"ACK {s[2]} says exactly that this one has arrived.")],
               "What does a cumulative ACK say about everything before it?", [f"ACK {s[2]}: all bytes up to {s[2] - 1} have arrived", "So nothing is missing"], typed=False)


@makes("tcp_flow_control")
def receive_window(rng, hard):
    buf, read = rng.choice([8192, 16384, 32768]), rng.randrange(1000, 9000, 500)
    waiting = rng.randrange(1000, buf - 1000, 500)
    got, right = read + waiting, buf - waiting
    fly = rng.randrange(500, max(501, min(right, 6000)), 500) if hard else 0
    if hard:
        return ask("flow control", f"The receive buffer has {n(buf)} bytes, and {n(waiting)} bytes in it are not read yet. The sender has {n(fly)} bytes on the way without an ACK. How many **more** bytes may it send?",
                   (right - fly, "What is on the way must fit into the free space, together with the new bytes."), [(right, "The bytes that are already on the way need a place too."), (buf - fly, "The data that waits to be read also takes space in the buffer."), (waiting, "That is what is already in the buffer.")],
                   "First the free space, then what is already on its way.", [f"Free space: rwnd = {n(buf)} − {n(waiting)} = {n(right)} bytes", f"Already on the way: {n(fly)}. So {n(right - fly)} more"], "bytes", digits=0)
    return ask("rwnd", f"A TCP receiver has a buffer of {n(buf)} bytes. The last byte that arrived is number {n(got)}. The application has read up to byte {n(read)}. What **rwnd** does it announce?",
               (right, "The free space: the buffer minus what waits in it."), [(waiting, "That is what waits in the buffer. The window is the space that is left."), (buf, "The buffer is not empty: some bytes wait to be read."), (buf - got if buf > got else buf - read, "Bytes that the application has already read take no space any more.")],
               "How much of the buffer is free?", [f"Waiting to be read: {n(got)} − {n(read)} = {n(waiting)} bytes", f"rwnd = {n(buf)} − {n(waiting)} = {n(right)} bytes"], "bytes", digits=0)


@makes("tcp_3_way_handshake")
def handshake_numbers(rng, hard):
    x, y = rng.randrange(100, 900), rng.randrange(1000, 9000)
    third = rng.random() < .5
    if third:
        return ask("handshake numbers", f"The client sends SYN with sequence number **{x}**. The server answers SYN ACK with sequence number **{y}** and ACK {x + 1}. Which **ACK number** does the client send in the third message?",
                   (y + 1, "It confirms the server's number: the next one expected."), [(y, "The SYN counts as one byte, so the next one is one higher."), (x + 1, "That is the client's own next sequence number."), (y + 2, "One too many: only the SYN counts, as one byte.")],
                   "Each side confirms the other side's number, plus one.", [f"The server's SYN has number {y}", f"The next one expected is {y + 1}"], plain=True)
    return ask("handshake numbers", f"The client opens a connection: SYN with sequence number **{x}**. The server picks **{y}** as its own first number. Which **ACK number** is in the server's SYN ACK?",
               (x + 1, "It confirms the client's SYN, which counts as one byte."), [(x, "The SYN counts as one byte, so the server waits for the next one."), (y + 1, "That is what the client will confirm later, in the third message."), (y, "That is the server's own sequence number.")],
               "What does the server confirm: its own number or the client's?", [f"The client's SYN has number {x}", f"The server waits for {x + 1} next"], plain=True)


@makes("tcp_closing")
def fin_numbers(rng, hard):
    u = rng.randrange(1000, 9000)
    return ask("FIN and ACK", f"A client closes the connection: it sends **FIN with sequence number {u}** and no data. Which ACK number does the server send back?", (u + 1, "A FIN counts as one byte, just like a SYN."),
               [(u, "The FIN itself counts as one byte, so the next number is one higher."), (u + 2, "The FIN counts once. The server's own FIN has its own number."), (0, "Also at the end, an ACK confirms the bytes that have arrived.")],
               "Does a FIN count as a byte?", [f"FIN has number {u} and counts as one byte", f"The server waits for {u + 1}"], plain=True)


@makes("tcp_congestion_control")
def cwnd_growth(rng, hard):
    th, r = rng.choice([8, 16, 32]), rng.randint(3, 8)
    values, c = [1], 1
    for _ in range(10):
        c = min(c * 2, th) if c < th else c + 1
        values.append(c)
    right = values[r]
    k = int(math.log2(th))
    return ask("cwnd growth", f"A TCP connection starts with cwnd = 1 MSS and ssthresh = {th} MSS. Nothing gets lost. How big is cwnd **after {r} round trips**?",
               (right, f"Doubling up to {th}, then plus 1 for each round trip." if r > k else "Slow start doubles cwnd in every round trip."),
               [(2 ** r, f"It stops doubling at ssthresh = {th}. From there it is only plus 1.") if r > k else (r + 1, "Plus 1 is congestion avoidance. Below ssthresh, slow start doubles."), (r + 1, "Plus 1 is only right above ssthresh. Below it, slow start doubles."), (values[r + 1], "One round trip too many. After 0 round trips it is 1, after 1 it is 2."), (values[r - 1], "One round trip too few."), (th, "That is ssthresh.")],
               "Which phase is it in: doubling or plus one?", ["After 0, 1, 2, … round trips: " + ", ".join(map(str, values[:r + 1]))], "MSS")


@makes("tcp_congestion_control")
def after_loss(rng, hard):
    w, late = rng.choice([12, 16, 20, 24, 32]), rng.random() < .5
    h = w // 2

    def both(a, b):
        return f"ssthresh = {a}, cwnd = {b}"
    if late:
        return ask("after a timeout", f"TCP Reno has cwnd = {w} MSS. A **timeout** happens. What are ssthresh and cwnd now?", (both(h, 1), "ssthresh is half of cwnd, and cwnd starts again at 1."),
                   [(both(h, h + 3), "That is after three duplicate ACKs. A timeout is worse: nothing came back at all."), (both(w, 1), "ssthresh does not stay: it becomes half of cwnd."), (both(h, h), "After a timeout, cwnd falls all the way to 1.")],
                   "How sure can TCP be that the network still works?", [f"ssthresh = {w} / 2 = {h}", "cwnd = 1, then slow start again"], typed=False)
    return ask("after 3 duplicate ACKs", f"TCP Reno has cwnd = {w} MSS. **Three duplicate ACKs** arrive. What are ssthresh and cwnd now?", (both(h, h + 3), "Half, plus 3 for the three segments that have left the network."),
               [(both(h, 1), "That is what happens after a timeout. (TCP Tahoe does it here too, but Reno does not.)"), (both(w, h), "ssthresh is halved as well."), (both(h, w), "cwnd must go down too: a segment was lost.")],
               "Later segments still arrive. Does TCP have to start from zero?", [f"ssthresh = {w} / 2 = {h}", f"cwnd = {h} + 3 = {h + 3}"], typed=False)


@makes("tcp_congestion_control")
def average_rate(rng, hard):
    w, rtt, mss = rng.choice([40, 80, 100, 200]), rng.choice([50, 100, 200]), 1500
    full = w * mss * 8 / (rtt / 1000) / 1e6
    return ask("average throughput", f"A long TCP transfer loses a segment each time its window reaches **{w} segments** of {n(mss)} bytes. The RTT is {rtt} ms. What is its **average throughput**, roughly?",
               (.75 * full, "The window goes up and down between W/2 and W, so on average it is 3/4 of W."), [(full, "That is the highest rate, just before the loss. On average it is less."), (full / 2, "That is the lowest rate, right after the loss."), (.75 * full / 8, "You forgot to change bytes into bits.")],
               "The window moves between half and full. What is in the middle?", [f"Average window: 3/4 × {w} = {n(.75 * w)} segments", f"{n(.75 * w)} × {n(mss * 8)} bits every {rtt} ms = {n(.75 * full)} Mbps"], "Mbps")


# ---------- Chapter 4 ----------

@makes("longest_prefix_matching")
def longest_prefix(rng, hard):
    a, b = rng.randint(11, 200), rng.randint(1, 250)
    mid = rng.choice(range(16, 240, 16))
    deep = mid + rng.randint(1, 14)
    nets = [ipaddress.ip_network(f"{a}.{b}.0.0/16"), ipaddress.ip_network(f"{a}.{b}.{mid}.0/20"), ipaddress.ip_network(f"{a}.{b}.{deep}.0/24")]
    order = [0, 1, 2]
    rng.shuffle(order)
    link = {net: i for i, net in enumerate(order)}                     # network -> link number
    case = rng.choice([2, 2, 1, 1, 0])
    third = {2: deep, 1: rng.choice([x for x in range(mid, mid + 16) if x != deep]), 0: rng.choice([x for x in range(256) if not mid <= x < mid + 16])}[case]
    ip = ipaddress.ip_address(f"{a}.{b}.{third}.{rng.randint(1, 254)}")
    rows = [[str(nets[net]), str(link[net])] for net in sorted(range(3), key=lambda k: link[k])] + [["everything else", "3"]]
    wrong = []
    for net in range(3):
        if net == case:
            continue
        if ip in nets[net]:
            wrong.append((f"link {link[net]}", f"{nets[net]} matches too, but {nets[case].prefixlen} bits are longer than {nets[net].prefixlen}. The longest match wins."))
        else:
            lo, hi = nets[net][0], nets[net][-1]
            wrong.append((f"link {link[net]}", f"{nets[net]} goes from {lo} to {hi}. The address is not in it."))
    wrong.append(("link 3", "That is only for addresses that match no row. This one matches."))
    return ask("longest prefix", f"A router has this table. A packet comes in for **{ip}**. Which link does it take?", (f"link {link[case]}", f"{nets[case]} is the longest prefix that matches."), wrong,
               "More than one row can match. Which one then?", [f"{net}: from {net[0]} to {net[-1]} → {'matches' if ip in net else 'no'}" for net in nets] + [f"The longest match has {nets[case].prefixlen} bits"], typed=False, table=[["Destination", "Link"], rows])


@makes("packet_scheduling")
def send_order(rng, hard):
    kinds = [rng.choice("AB") for _ in range(6 if hard else 5)]
    if len(set(kinds)) < 2 or kinds == sorted(kinds) or min(kinds.count("A"), kinds.count("B")) < 2:
        raise Again
    a, b = [i + 1 for i, k in enumerate(kinds) if k == "A"], [i + 1 for i, k in enumerate(kinds) if k == "B"]
    rr = [x for i in range(max(len(a), len(b))) for x in (a[i:i + 1] + b[i:i + 1])]
    orders = {"FIFO": list(range(1, len(kinds) + 1)), "priority": a + b, "round robin": rr, "low": b + a}
    policy = rng.choice(["priority", "round robin", "FIFO"] if hard else ["priority", "round robin"])
    say = {"FIFO": "FIFO", "priority": "priority scheduling (class A first)", "round robin": "round robin (it starts with class A)"}
    why = {"FIFO": "That is FIFO: simply the order in which they came.", "priority": "That is priority scheduling: all of A first, then B.", "round robin": "That is round robin: one from A, one from B, and so on.", "low": "That is B first. Class A has its turn before B."}

    def show(o):
        return ", ".join(map(str, o))
    return ask("scheduling", f"These packets wait in a router, and no new ones come. In which order are they sent with **{say[policy]}**?", (show(orders[policy]), why[policy]), [(show(v), why[k]) for k, v in orders.items() if k != policy],
               "Sort them into two queues first: class A and class B.", [f"Class A: {show(a)}", f"Class B: {show(b)}", f"{policy}: {show(orders[policy])}"], table=[["Packet"] + [str(i + 1) for i in range(len(kinds))], [["Class"] + kinds]])


@makes("packet_scheduling")
def fair_share(rng, hard):
    w, rate = rng.choice([(1, 2, 3), (1, 1, 2), (2, 3, 5), (1, 3, 6)]), rng.choice([10, 60, 100, 300])
    k, total = rng.randrange(3), sum(w)
    right = rate * w[k] / total
    return ask("WFQ", f"A link of {rate} Mbps uses WFQ with three classes and the weights {w[0]}, {w[1]} and {w[2]}. All classes always have packets waiting. How much does the class with **weight {w[k]}** get?",
               (right, f"Its part is {w[k]} of {total}."), [(rate / 3, "Equal parts would be round robin with equal weights. Here the weights decide."), (rate / w[k] if w[k] > 1 else rate / 4, "Compare its weight with the sum of all weights."), (rate * w[k] / 10 if total != 10 else rate * w[k] / 100, f"The weights add up to {total}: that is the whole."), (rate * w[(k + 1) % 3] / total, "That is the share of another class.")],
               "What part of all weights together is it?", [f"All weights: {w[0]} + {w[1]} + {w[2]} = {total}", f"{rate} × {w[k]} / {total} = {n(right)} Mbps"], "Mbps")


@makes("ipv4_datagram")
def header_length(rng, hard):
    if rng.random() < .5:
        ttl, r = rng.choice([32, 64, 128]), rng.randint(5, 20)
        return ask("TTL", f"A datagram is sent with TTL = {ttl}. It passes **{r} routers**. What TTL does the destination see?", (ttl - r, "Every router takes 1 off."),
                   [(ttl - r - 1, "The destination itself does not take one off."), (ttl - r + 1, "Every router on the way takes one off, also the last one."), (ttl, "Every router must take 1 off: otherwise packets could go round forever."), (ttl + r, "The TTL counts down.")],
                   "Who changes the TTL, and by how much?", [f"{ttl} − {r} = {ttl - r}"])
    h, total = rng.choice([5, 6, 7, 8]), rng.choice([500, 1000, 1200, 1500])
    return ask("header length", f"An IPv4 datagram has the header length field = **{h}** and total length = **{n(total)}**. How many bytes of data does it carry?", (total - 4 * h, "The header length counts in units of 4 bytes."),
               [(total - h, "The header length counts 4-byte words, not bytes: times 4."), (total - 20 if h != 5 else total - 40, "The header is not always 20 bytes: the field tells you."), (total, "The total length includes the header."), (total - 8 * h, "The unit is 4 bytes (32 bits), not 8.")],
               "In which unit does the header length count?", [f"Header: {h} × 4 = {4 * h} bytes", f"Data: {n(total)} − {4 * h} = {n(total - 4 * h)} bytes"], "bytes", digits=0)


@makes("ip_fragmentation")
def fragments(rng, hard):
    size, mtu = rng.choice([2400, 3000, 4000, 4500, 5000, 6000]), rng.choice([700, 1000, 1500])
    per, data = (mtu - 20) // 8 * 8, size - 20
    count = math.ceil(data / per)
    if count < 3 or data % per == 0:
        raise Again
    last = data - (count - 1) * per
    what = rng.choice(["count", "offset", "last"] if hard else ["count", "offset"])
    base = f"A datagram of {n(size)} bytes (20 of them header) must go over a link with an MTU of {n(mtu)} bytes."
    steps = [f"Room for data in a fragment: {n(mtu)} − 20 = {n(mtu - 20)}, rounded down to a multiple of 8: {n(per)} bytes", f"Data in the datagram: {n(size)} − 20 = {n(data)} bytes"]
    if what == "count":
        return ask("number of fragments", f"{base} Into **how many fragments** is it cut?", (count, f"{n(data)} bytes of data, {n(per)} in each fragment."),
                   [(math.floor(data / per), "The rest needs a fragment too: round up."), (math.ceil(size / mtu) if math.ceil(size / mtu) != count else count + 1, "Every fragment needs its own 20-byte header, so less data fits in." if math.ceil(size / mtu) != count else "Count again: the last fragment is not full."), (count + 2, "Too many: look at how much data fits into one fragment.")],
                   "How much data fits into one fragment, after its own header?", steps + [f"{n(data)} / {n(per)} = {n(data / per)}, so {count} fragments"], "fragments")
    if what == "offset":
        k = rng.randint(2, count)
        return ask("fragment offset", f"{base} What is the **offset field** of fragment number {k}?", (((k - 1) * per) // 8, "The first data byte of the fragment, divided by 8."),
                   [((k - 1) * per, "That is the byte number. The field counts in units of 8 bytes, so divide by 8."), ((k * per) // 8, "That is the next fragment. The first one has offset 0."), ((k - 1) * mtu // 8, "Use the data in each fragment, without the header."), (k - 1, "The offset is not a counter of fragments: it says where the data belongs.")],
                   "At which data byte does this fragment start, and in which unit is that written?", steps + [f"{k - 1} fragments before it: {k - 1} × {n(per)} = {n((k - 1) * per)}", f"{n((k - 1) * per)} / 8 = {n((k - 1) * per / 8)}"], digits=0)
    return ask("last fragment", f"{base} What is the **total length** of the last fragment?", (last + 20, "The rest of the data, plus its own header."),
               [(last, "The fragment has its own header: plus 20 bytes."), (size - (count - 1) * mtu if size > (count - 1) * mtu else last + 40, "The headers are not part of the data. Count only data first."), (mtu, "The last fragment carries only the rest."), (per + 20, "That is a full fragment. The last one is smaller.")],
               "How much data is left after the full fragments?", steps + [f"{count - 1} full fragments carry {n((count - 1) * per)} bytes, {n(last)} are left", f"Plus the header: {n(last + 20)} bytes"], "bytes", digits=0)


@makes("ip_subnetting", "subnet_examples")
def one_address(rng, hard):
    p = rng.choice([25, 26, 27, 28, 29]) if not hard else rng.choice([20, 21, 22, 23, 26, 27, 28])
    a, b, c = rng.choice([(192, 168, rng.randrange(256)), (10, rng.randrange(256), rng.randrange(256)), (172, rng.randint(16, 31), rng.randrange(256))])
    ip = ipaddress.ip_address(f"{a}.{b}.{c}.{rng.randint(1, 254)}")
    net = ipaddress.ip_network(f"{ip}/{p}", strict=False)
    if ip in (net.network_address, net.broadcast_address):
        raise Again
    what = rng.choice(["network", "broadcast", "hosts"])
    step = 2 ** ((32 - p) % 8 or 8)
    byte, place = (int(str(ip).split(".")[3]), "last") if p > 24 else (c, "third")
    low = byte // step * step
    steps = [f"/{p}: {32 - p} host bits, so {n(2 ** (32 - p))} addresses in each block", f"In the {place} byte, the blocks start every {step}: 0, {step}, {2 * step}, …"]
    if what == "hosts":
        total = 2 ** (32 - p)
        return ask("usable hosts", f"How many **hosts** can get an address in the network {net}?", (total - 2, "The first address names the network, and the last one is the broadcast address."),
                   [(total, "Two of them cannot be given to hosts: the network address and the broadcast address."), (total - 1, "Two addresses are taken, not one: the first and the last."), (2 ** (p - 24 if p > 24 else p - 16) if 2 ** (p - 24 if p > 24 else p - 16) != total - 2 else total // 2, "That comes from the network bits. The hosts are counted with the host bits."), (32 - p, "That is the number of host bits. The addresses are 2 to that power.")],
                   "How many bits are left for the host part?", steps[:1] + [f"{n(total)} − 2 = {n(total - 2)}"], "hosts", digits=0)
    first, last = net.network_address, net.broadcast_address
    if what == "network":
        nxt = ipaddress.ip_address(int(first) + net.num_addresses) if int(first) + net.num_addresses < 2 ** 32 else first + 1
        return ask("network address", f"A host has the address **{ip}/{p}**. What is its **network address**?", (str(first), "All host bits are 0."),
                   [(str(ipaddress.ip_network(f"{ip}/24", strict=False).network_address), f"That is the network for /24. With /{p}, the border is somewhere else."), (str(last), "That is the broadcast address: all host bits 1."), (str(nxt), "That is the next block. The address is smaller than its start."), (str(first + 1), "That is the first host in the network.")],
                   "Where does the block start that this address lies in?", steps + [f"{byte} lies between {low} and {low + step - 1}, so the network is {first}"])
    return ask("broadcast address", f"A host has the address **{ip}/{p}**. What is the **broadcast address** of its network?", (str(last), "All host bits are 1: the last address of the block."),
               [(str(ipaddress.ip_network(f"{ip}/24", strict=False).broadcast_address), f"That is the broadcast address for /24. With /{p}, the block ends earlier or later."), (str(last - 1), "That is the last host. The broadcast address comes after it."), (str(first), "That is the network address: all host bits 0."), (str(last + 1) if int(last) < 2 ** 32 - 1 else str(last - 2), "That is already the start of the next block.")],
               "The last address of the block. Where does the block end?", steps + [f"The block goes from {first} to {last}"])


@makes("subnet_examples", "ip_subnetting")
def plan_subnets(rng, hard):
    c, need = rng.randrange(1, 250), rng.choice([10, 12, 20, 25, 28, 50, 60, 100])
    bits = math.ceil(math.log2(need + 2))
    if rng.random() < .5:
        return ask("prefix for hosts", f"A network needs **{need} hosts**. What is the smallest network that is big enough?", (f"/{32 - bits}", f"{2 ** bits} addresses, {2 ** bits - 2} for hosts."),
                   [(f"/{32 - bits + 1}", f"Too small: only {2 ** (bits - 1) - 2} hosts."), (f"/{32 - bits - 1}", "Big enough, but half of it is wasted: a smaller one fits too."), (f"/{bits}", f"{bits} is the number of host bits. The prefix is what is left: 32 − {bits}."), ("/24", "Big enough, but much larger than needed.")],
                   "How many host bits are needed? Don't forget the two special addresses.", [f"{need} hosts + 2 = {need + 2} addresses", f"2^{bits - 1} = {2 ** (bits - 1)} is too small, 2^{bits} = {2 ** bits} is enough", f"32 − {bits} = /{32 - bits}"], typed=False)
    k = rng.choice([2, 3, 4])
    many = 2 ** k if not hard else rng.choice([3, 5, 6, 7])
    borrowed = math.ceil(math.log2(many))
    p = 24 + borrowed
    return ask("splitting a network", f"Split 192.168.{c}.0/24 into **{many} networks of the same size**. How many hosts fit into each of them?", (2 ** (32 - p) - 2, f"Each one is a /{p}."),
               [(2 ** (32 - p), "Two addresses in each network are not for hosts."), (256 // many if 256 // many != 2 ** (32 - p) else 254 // many, "The size of a network is always a power of 2, and two addresses are not for hosts."), (254, "That is the whole /24, before it was split."), (2 ** borrowed, "That is the number of networks you get.")],
               "How many bits must be borrowed from the host part?", [f"{many} networks need {borrowed} borrowed bits (2^{borrowed} = {2 ** borrowed})", f"24 + {borrowed} = /{p}, so {32 - p} host bits are left", f"2^{32 - p} − 2 = {2 ** (32 - p) - 2}"], "hosts")


@makes("address_allocation")
def isp_blocks(rng, hard):
    a, b, c, k = rng.randint(100, 220), rng.randint(1, 250), rng.choice([16, 32, 64, 128]), rng.randint(3, 7)
    if rng.random() < .5:
        return ask("ISP blocks", f"An ISP owns {a}.{b}.{c}.0/20 and cuts it into **/23 blocks**, one for each customer. How many customers can it serve?", (8, "3 more bits: 2^3 blocks."),
                   [(3, "3 is the number of extra bits. The blocks are 2 to that power."), (16, "That would be /24 blocks."), (512, "That is the number of addresses in one /23 block."), (4, "That would be /22 blocks.")], "How many bits lie between /20 and /23?", ["23 − 20 = 3 bits", "2^3 = 8 blocks"], "customers")
    return ask("ISP blocks", f"An ISP owns {a}.{b}.{c}.0/20 and gives **/23 blocks** to its customers, one after the other. Which block does customer number **{k}** get?", (f"{a}.{b}.{c + 2 * (k - 1)}.0/23", "Every /23 is two /24 long, so the third byte goes up by 2."),
               [(f"{a}.{b}.{c + k - 1}.0/23", "A /23 covers 2 values of the third byte, so the steps are 2, not 1."), (f"{a}.{b}.{c + 2 * k}.0/23", f"That is customer {k + 1}. The first one gets {a}.{b}.{c}.0/23."), (f"{a}.{b}.{c + 2 * (k - 1)}.0/20", "Right start, but the customer gets a /23, not a whole /20.")],
               "How far apart do two /23 blocks start?", ["A /23 has 512 addresses: 2 steps in the third byte", f"Customer 1: {c}, customer 2: {c + 2}, … customer {k}: {c + 2 * (k - 1)}"])


@makes("nat")
def nat_table(rng, hard):
    pub = f"{rng.randint(100, 220)}.{rng.randint(1, 250)}.{rng.randint(1, 250)}.{rng.randint(1, 250)}"
    ports, inside = rng.sample(range(5001, 5099), 3), [(f"192.168.1.{h}", p) for h, p in zip(rng.sample(range(2, 60), 3), rng.sample(range(3000, 9000), 3))]
    k, server = rng.randrange(3), f"128.119.{rng.randint(1, 250)}.{rng.randint(1, 250)}"
    table = [["Outside", "Inside"], [[f"{pub}, {p}", f"{h}, {q}"] for p, (h, q) in zip(ports, inside)]]
    o = (k + 1) % 3
    if rng.random() < .5:
        return ask("NAT, inwards", f"This is a router's NAT table. From outside, a packet comes in for **{pub}, port {ports[k]}**. What does the router do?", (f"it changes the destination to {inside[k][0]}, port {inside[k][1]}", "The table says who is behind this port."),
                   [(f"it changes the source to {inside[k][0]}, port {inside[k][1]}", "The source is the server outside: that stays. The packet comes in, so the destination is changed."), (f"it changes the destination to {inside[o][0]}, port {inside[o][1]}", f"That row belongs to port {ports[o]}."), ("it throws the packet away", "It would, if there were no row for this port. But there is one."), ("it sends it to all three devices", "The port tells it exactly which device is meant.")],
                   "Find the port in the table. And which address in the packet is the router's?", [f"Port {ports[k]} is in row {k + 1}", f"New destination: {inside[k][0]}, port {inside[k][1]}"], typed=False, table=table)
    return ask("NAT, outwards", f"This is a router's NAT table. **{inside[k][0]}, port {inside[k][1]}** sends a packet to {server}, port 80. Which **source** does the server see?", (f"{pub}, port {ports[k]}", "Outside, all devices share the router's address. The port tells them apart."),
               [(f"{inside[k][0]}, port {inside[k][1]}", "Private addresses are not used outside. Nobody could answer them."), (f"{pub}, port {inside[k][1]}", "The router changes the port too: two devices could use the same one."), (f"{pub}, port {ports[o]}", f"That port belongs to {inside[o][0]}."), (f"{inside[k][0]}, port {ports[k]}", "The address is changed as well.")],
               "What is written on the outside of the table?", [f"Find {inside[k][0]}, {inside[k][1]} on the inside", f"Outside it is {pub}, {ports[k]}"], typed=False, table=table)


@makes("ipv6")
def tunnel(rng, hard):
    names = rng.sample(["A", "B", "C", "D", "E", "F", "G", "H"], 6)
    a, b, c, d, e, f = names
    return ask("tunneling", f"The path is {a} → {b} → {c} → {d} → {e} → {f}. Routers {a}, {b}, {e} and {f} speak IPv6, but **{c} and {d} know only IPv4**. {a} sends an IPv6 datagram to {f}. Which addresses are on the **IPv4 datagram** between {c} and {d}?",
               (f"source {b}, destination {e}", f"The tunnel goes from {b} to {e}. The IPv6 datagram travels inside."), [(f"source {a}, destination {f}", "These are the addresses of the IPv6 datagram inside. The outer one only goes through the tunnel."), (f"source {c}, destination {d}", "An IP datagram keeps its addresses from hop to hop. The tunnel starts and ends at the two IPv6 routers."), (f"source {b}, destination {f}", f"The tunnel ends at {e}: that is where the IPv4 part is taken off.")],
               "Who puts the IPv6 datagram into the IPv4 one, and who takes it out again?", [f"{b} is the last IPv6 router before the IPv4 part: it wraps the datagram", f"{e} is the first one after it: it unwraps it"], typed=False)


@makes("ipv6")
def short_ipv6(rng, hard):
    parts = [format(rng.randrange(1, 0xffff), "x") for _ in range(8)]
    parts[0], parts[1] = "2001", "db8"
    start, long = rng.choice([(2, 3), (3, 3), (2, 4), (3, 2)])
    for i in range(start, start + long):
        parts[i] = "0"
    full = ":".join(x.rjust(4, "0") for x in parts)
    right = str(ipaddress.ip_address(full))
    if "::" not in right:
        raise Again
    zeros = right.split("::")
    return ask("short IPv6 address", f"What is the short form of `{full}`?", (right, "Leave out zeros at the start of a group, and write :: once for the longest row of zero groups."),
               [(right.replace("::", ":"), "A single colon does not show that zero groups are missing: it needs two."), (right.replace("::", ":0:"), f"That stands for only one group of zeros. Here there are {long}."), (full.replace("0000", "").replace(":::", "::"), "Zeros at the start of a group can go too."), (zeros[0] + "::" + zeros[1].split(":", 1)[-1] if ":" in zeros[1] else right + "0", "A group that is not zero got lost.")],
               "Two rules: no zeros at the start of a group, and :: for one row of zero groups.", [f"Without leading zeros: {':'.join(parts)}", f"The row of zeros becomes :: → {right}"], typed=False)


@makes("generalized_forwarding", "sdn_control_plane")
def flow_table(rng, hard):
    a, b, c = rng.sample(range(2, 9), 3)
    rows = [[f"10.{a}.*.*", "*", "drop"], ["*", f"10.{b}.*.*", "forward(2)"], [f"10.{c}.1.*", "*", "send to controller"], ["*", "*", "forward(1)"]]
    case = rng.randrange(4)
    src, dst = [(f"10.{a}.{rng.randint(1, 99)}.{rng.randint(1, 99)}", f"10.{b}.3.4"), (f"10.{c + 10}.1.7", f"10.{b}.8.{rng.randint(1, 99)}"), (f"10.{c}.1.{rng.randint(1, 99)}", f"10.{a}.5.6"), (f"10.{c}.2.{rng.randint(1, 99)}", f"10.{a}.5.6")][case]
    why = [f"Row 1 is for packets from 10.{a}.*.*.", f"Row 2 is for packets to 10.{b}.*.*." + (" It matches, but row 1 comes first." if case == 0 else ""), f"Row 3 is for packets from 10.{c}.1.*.", "The last row is for everything that no row above matches."]
    return ask("flow table", f"A switch checks its flow table **from top to bottom** and uses the first row that matches. A packet has source {src} and destination {dst}. What happens?", (rows[case][2], ["Row 1 matches the source.", "Row 2 matches the destination.", "Row 3 matches the source.", "No row above matches, so the last one is used."][case]),
               [(rows[i][2], why[i]) for i in range(4) if i != case], "Go through the rows from the top. A star matches everything.", [f"Row {i + 1}: {'matches' if i == case else 'no'}" for i in range(case + 1)], typed=False, table=[["Source", "Destination", "Action"], rows])


# ---------- Chapter 5 ----------

def _graph(rng, hard):
    """A small connected graph drawn on the network stage: ({edge: cost}, picture)."""
    places = {"u": (.02, .5), "v": (.3, .06), "x": (.3, .94), "w": (.68, .06), "y": (.68, .94), "z": (.98, .5)}
    edges = [("u", "v"), ("u", "x"), ("v", "w"), ("x", "y"), ("w", "z"), ("y", "z"), ("v", "x"), ("w", "y")] + ([("x", "w")] if hard else [])
    cost = {e: rng.randint(1, 9) for e in edges}
    picture = {"stage": "network", "setup": {"area": [330, 290, 1240, 560], "nodes": [{"id": k, "icon": "router", "x": x, "y": y, "size": 120} for k, (x, y) in places.items()], "links": [[a, b, str(c)] for (a, b), c in cost.items()]}}
    return cost, picture


def _paths(cost, a, b):
    near = {}
    for (p, q), c in cost.items():
        near.setdefault(p, []).append((q, c))
        near.setdefault(q, []).append((p, c))
    out, wait = [], [((a,), 0)]
    while wait:
        path, total = wait.pop()
        if path[-1] == b:
            out.append((total, path))
            continue
        wait += [(path + (q,), total + c) for q, c in near[path[-1]] if q not in path]
    return sorted(out, key=lambda x: (x[0], len(x[1])))


@makes("dijkstra", "routing_algorithms")
def cheapest_path(rng, hard):
    cost, picture = _graph(rng, hard)
    paths = _paths(cost, "u", "z")
    best = paths[0]
    if paths[1][0] == best[0]:
        raise Again
    few = min(paths, key=lambda p: (len(p[1]), p[0]))
    greedy, now, seen = 0, "u", ["u"]
    while now != "z":                                    # always the cheapest next link: a typical wrong way
        nxt = sorted((c, q if p == now else p) for (p, q), c in cost.items() if now in (p, q) and (q if p == now else p) not in seen)
        if not nxt:
            greedy = None
            break
        greedy, now = greedy + nxt[0][0], nxt[0][1]
        seen.append(now)

    def show(p):
        return " → ".join(p)
    wrong = [(few[0], f"That is {show(few[1])}: the fewest links, but not the lowest cost.")] if few[0] != best[0] else []
    if greedy and greedy != best[0]:
        wrong.append((greedy, f"That is {show(seen)}: always the cheapest next link. That can lead to an expensive end."))
    wrong += [(c, f"That is {show(p)}. There is a cheaper path.") for c, p in paths[1:4]]
    return ask("shortest path", "The numbers are the costs of the links. What does the **cheapest path from u to z** cost?", (best[0], f"{show(best[1])}."), wrong,
               "Dijkstra: always go on from the node that is closest to u so far.", [f"Best path: {show(best[1])}", " + ".join(str(cost.get((a, b), cost.get((b, a)))) for a, b in zip(best[1], best[1][1:])) + f" = {best[0]}"], picture=picture)


@makes("dijkstra")
def second_node(rng, hard):
    cost, picture = _graph(rng, hard)
    dist = {t: _paths(cost, "u", t)[0][0] for t in "vwxyz"}
    order = sorted(dist, key=lambda t: dist[t])
    if len(set(dist.values())) < 5:
        raise Again
    k = 2 if hard else 1
    direct = {"v": cost[("u", "v")], "x": cost[("u", "x")]}
    return ask("Dijkstra's order", f"Dijkstra's algorithm starts at **u**. Which node is put into N′ as the **{['first', 'second', 'third'][k]} one after u**?", (order[k], f"D({order[k]}) = {dist[order[k]]} is the smallest of all nodes that are not in N′ yet."),
               [(o, f"D({o}) = {dist[o]}. " + ("It comes earlier." if order.index(o) < k else "Another node is closer to u.") + (f" The direct link costs {direct[o]}, but there is a cheaper way." if o in direct and direct[o] != dist[o] else "")) for o in order if o != order[k]],
               "In every step: the node with the smallest D that is not in N′.", ["Costs from u: " + ", ".join(f"{t} {dist[t]}" for t in order), f"Order: u, {', '.join(order)}"], typed=False, picture=picture)


@makes("distance_vector", "dv_link_cost_changes")
def bellman_ford(rng, hard):
    near = {k: (rng.randint(1, 9), rng.randint(1, 9)) for k in ("v", "w", "z")}
    total = {k: c + d for k, (c, d) in near.items()}
    best = min(total, key=total.get)
    if sorted(total.values())[0] == sorted(total.values())[1]:
        raise Again
    cheap, close = min(near, key=lambda k: near[k][0]), min(near, key=lambda k: near[k][1])
    wrong = [(near[close][1], f"That is only {close}'s distance to y. The link from x to {close} costs {near[close][0]} more."), (total[cheap], f"You took the cheapest link, to {cheap}. But from there it is far to y."),
             (total[close], f"You took the neighbour that is closest to y. But the link to {close} is expensive."), (near[cheap][0], "That is only the cost of a link."), (sorted(total.values())[1], "There is a cheaper neighbour.")]
    return ask("Bellman-Ford", "Router x has three neighbours. The table shows what the link to each one costs, and how far each one says it is from y. What is **x's distance to y**?", (total[best], f"Over {best}: {near[best][0]} + {near[best][1]}."), wrong,
               "For every neighbour: the link, plus its own distance.", [f"Over {k}: {c} + {d} = {c + d}" for k, (c, d) in near.items()] + [f"The smallest: {total[best]}"], table=[["Neighbour", "Cost of the link from x", "Its distance to y"], [[k, str(c), str(d)] for k, (c, d) in near.items()]])


@makes("bgp")
def bgp_choice(rng, hard):
    ases = [f"AS{k}" for k in rng.sample(range(10, 99), 6)]
    pref = [100, 100, 100]
    if rng.random() < .5:
        pref[2] = 200
    rows = [["R1", str(pref[0]), f"{ases[0]} {ases[1]} {ases[2]}"], ["R2", str(pref[1]), f"{ases[3]} {ases[2]}"], ["R3", str(pref[2]), f"{ases[0]} {ases[4]} {ases[5]} {ases[2]}"]]
    best = 2 if pref[2] == 200 else 1
    why = {0: "Its AS path is not the shortest, and its local preference is not higher.", 1: "Shortest AS path, yes. But the local preference is checked first, and R3's is higher.", 2: "The local preference is the same everywhere, and this AS path is the longest."}
    return ask("BGP route selection", "A router knows three BGP routes to the same prefix. Which one does it choose?", (rows[best][0], "The highest local preference wins, before anything else." if best == 2 else "The local preference is the same, so the shortest AS path wins."),
               [(rows[i][0], why[i]) for i in range(3) if i != best] + [("all three, one after the other", "BGP chooses one best route.")], "What does BGP look at first, and what next?", ["1. Highest local preference", "2. Then the shortest AS path", f"So: {rows[best][0]}"], typed=False, table=[["Route", "Local preference", "AS path"], rows])


# ---------- Chapter 6 ----------

@makes("error_detection")
def crc_remainder(rng, hard):
    g = rng.choice(["1001", "1011", "1101"] + (["10011"] if hard else []))
    d = "1" + "".join(rng.choice("01") for _ in range(6 if hard else 5))
    r = len(g) - 1

    def rest(bits):
        v = [int(x) for x in bits]
        for i in range(len(v) - r):
            if v[i]:
                for j, x in enumerate(g):
                    v[i + j] ^= int(x)
        return "".join(map(str, v[-r:]))
    right = rest(d + "0" * r)
    wrong = [(rest(d), f"You divided D itself. First append {r} zeros."), (rest(d + "0" * (r - 1)), f"One zero is missing: G has {r + 1} bits, so append {r}."), (rest(d + "0" * (r + 1)), f"One zero too many: G has {r + 1} bits, so append {r}."), (format(int(d + "0" * r, 2) % int(g, 2), f"0{r}b")[-r:], "Subtract without borrowing: it is XOR, bit by bit.")]
    return ask("CRC", f"The data is D = `{d}`, the generator G = `{g}`. Which CRC bits are sent after the data?", (right, f"The remainder of `{d + '0' * r}` divided by G."), wrong, "Append as many zeros as G has bits, minus one. Then divide with XOR.",
               [f"G has {r + 1} bits: append {r} zeros → {d + '0' * r}", "Divide by G, always with XOR", f"The remainder is {right}", f"Sent: {d}{right}"])


@makes("error_detection")
def two_dim_parity(rng, hard):
    rows, cols = 3, 4
    m = [[rng.randint(0, 1) for _ in range(cols)] for _ in range(rows)]
    for r in m:
        r.append(sum(r) % 2)
    m.append([sum(r[c] for r in m) % 2 for c in range(cols + 1)])
    i, j = rng.randrange(rows), rng.randrange(cols)
    m[i][j] ^= 1

    def place(a, b):
        return f"row {a + 1}, column {b + 1}"
    oi, oj = rng.choice([x for x in range(rows) if x != i]), rng.choice([x for x in range(cols) if x != j])
    return ask("two-dimensional parity", "Every row and every column should have an **even number of ones** (the last row and column hold the parity bits). One bit has flipped on the way. Which one?", (place(i, j), f"Row {i + 1} and column {j + 1} are odd. The bit where they cross is wrong."),
               [(place(oi, j), f"Row {oi + 1} has an even number of ones: it is fine."), (place(i, oj), f"Column {oj + 1} has an even number of ones: it is fine."), (place(oi, oj), "Both its row and its column are even."), ("you cannot know", "With parity in both directions, one single error can be found, and even repaired.")],
               "Find the row with an odd number of ones. Then the column.", [f"Row {i + 1}: {sum(m[i])} ones, odd", f"Column {j + 1}: {sum(r[j] for r in m)} ones, odd", f"They cross at {place(i, j)}"], typed=False,
               table=[[""] + [str(c + 1) for c in range(cols)] + ["parity"], [[("parity" if k == rows else str(k + 1))] + [str(x) for x in r] for k, r in enumerate(m)]])


@makes("channel_partitioning")
def tdma_share(rng, hard):
    rate, many, busy = rng.choice([10, 24, 60, 100]), rng.choice([4, 5, 8, 10]), rng.choice([1, 2, 3])
    return ask("TDMA", f"{many} stations share a channel of {rate} Mbps with **TDMA**. Right now only {busy} of them {'has' if busy == 1 else 'have'} something to send. How much does {'it' if busy == 1 else 'each of them'} get?", (rate / many, "Every station has its fixed slot, also when it sends nothing."),
               [(rate / busy if busy > 1 else rate, "The slots of silent stations stay empty: nobody else may use them."), (rate / (many - busy), "The silent stations do not give their slots away."), (rate if busy > 1 else rate / 2, "One station never gets more than its own slot.")],
               "What happens to the slot of a station that is silent?", [f"{rate} Mbps / {many} slots = {n(rate / many)} Mbps"], "Mbps")


@makes("aloha")
def aloha_rate(rng, hard):
    rate, slotted = rng.choice([10, 20, 50, 100]), rng.random() < .5
    right, other = rate / math.e / (1 if slotted else 2), rate / math.e / (2 if slotted else 1)
    return ask("ALOHA efficiency", f"Many stations share a channel of {rate} Mbps with **{'slotted' if slotted else 'pure'} ALOHA**. How much gets through at best, about?", (right, f"{'1/e, about 37%' if slotted else '1/(2e), about 18%'} of the channel."),
               [(other, f"That is {'pure' if slotted else 'slotted'} ALOHA."), (rate, "Some time is lost: collisions and empty slots."), (rate / 2, "Not half. Collisions and empty times take more than that."), (rate * .63, "That is the part that is lost.")],
               "Which part of the time does exactly one station send?", [f"Best efficiency: {'0.37' if slotted else '0.18'}", f"{'0.37' if slotted else '0.184'} × {rate} = about {n(right, 1)} Mbps"], "Mbps", digits=1)


@makes("csma_cd")
def backoff(rng, hard):
    m, rate = rng.randint(2, 6), rng.choice([10, 100])
    top = 2 ** m - 1
    if not hard:
        return ask("binary backoff", f"A frame has just had its **{NTH[m]} collision** in a row. From which numbers does Ethernet choose K now?", (f"0 to {top}", f"2 to the power of {m} numbers: 0 to {top}."),
                   [(f"0 to {m}", "The range doubles with every collision, it does not grow by one."), (f"0 to {top + 1}", f"One too many: with the 0, that would be {top + 2} numbers."), (f"0 to {2 ** (m - 1) - 1}", "That was after the collision before."), (f"1 to {2 ** m}", "0 is possible too: then it tries again at once.")],
                   "The range doubles with every collision.", ["After collision 1: 0 to 1, after 2: 0 to 3, after 3: 0 to 7", f"After {m}: 0 to 2^{m} − 1 = {top}"], typed=False)
    k = rng.randint(2, top)
    t = k * 512 / rate
    return ask("backoff time", f"After a collision, a card on a {rate} Mbps Ethernet draws **K = {k}**. How long does it wait?", (t, "K times 512 bit times."),
               [(k * 51.2 if rate == 100 else k * 5.12, f"One bit takes {n(1 / rate)} microseconds at {rate} Mbps."), (k * 64 / rate, "It is 512 bits, not 512 bits divided by 8."), (512 / rate, "That is for K = 1.")],
               "The waiting time is counted in bit times.", [f"512 bits at {rate} Mbps take {n(512 / rate)} µs", f"{k} × {n(512 / rate)} = {n(t)} µs"], "µs")


def _mac(rng):
    return "-".join(format(rng.randrange(256), "02X") for _ in range(6))


@makes("mac_and_arp", "routing_to_another_subnet")
def frame_addresses(rng, hard):
    net1, net2 = rng.sample(range(100, 250), 2)
    a, r1, r2, b = _mac(rng), _mac(rng), _mac(rng), _mac(rng)
    ip = {"A": f"111.111.{net1}.{rng.randint(2, 200)}", "R (left)": f"111.111.{net1}.1", "R (right)": f"222.222.{net2}.1", "B": f"222.222.{net2}.{rng.randint(2, 200)}"}
    table = [["", "IP address", "MAC address"], [["A", ip["A"], a], ["R, side of A", ip["R (left)"], r1], ["R, side of B", ip["R (right)"], r2], ["B", ip["B"], b]]]
    if hard and rng.random() < .5:
        return ask("second hop", "A sends a datagram to B, which is in **another network**, behind router R. Which **source addresses** does the frame have on the way **from R to B**?", ("MAC of R (side of B), IP of A", "The frame is new on every link, but the IP addresses stay."),
                   [("MAC of A, IP of A", "A's frame ended at the router. R builds a new one, with its own MAC address."), ("MAC of R (side of B), IP of R", "The router does not change the IP addresses: the datagram is still from A."), ("MAC of R (side of A), IP of A", "R sends through its card on B's side.")],
                   "Which addresses change at a router, and which stay?", ["IP source: still A", "MAC source: the card that sends this frame, R on B's side"], typed=False, table=table)
    return ask("first hop", "A sends a datagram to B, which is in **another network**, behind router R. Which **destination addresses** does A's frame have?", ("MAC of R (side of A), IP of B", "The frame only goes to the router. The datagram inside goes to B."),
               [("MAC of B, IP of B", "A MAC address works only inside one network. B's card would never see this frame."), ("MAC of R (side of A), IP of R", "The datagram is for B, not for the router."), ("MAC of R (side of B), IP of B", "A can only reach the router's card on its own side.")],
               "The MAC address is for the next hop, the IP address for the end of the trip.", ["IP destination: B, from the start to the end", "MAC destination: the next hop, R on A's side"], typed=False, table=table)


@makes("mac_and_arp")
def arp_query(rng, hard):
    a, b = _mac(rng), _mac(rng)
    return ask("ARP query", f"A (MAC {a}) wants to send to B in the same network. It knows B's IP address, but not its MAC address. It sends an **ARP query**. Which destination MAC address does this frame have?", ("FF-FF-FF-FF-FF-FF", "The broadcast address: everybody gets it, and only B answers."),
               [(b, "That is B's address. A doesn't know it yet: that is exactly what it asks for."), (a, "That is A's own address: the source."), ("00-00-00-00-00-00", "Nobody listens to this one. To reach everybody, all bits are 1.")], "A does not know who B is. So whom must it ask?", ["A doesn't know B's address, so it asks everybody", "All bits 1 = FF-FF-FF-FF-FF-FF"], typed=False)


@makes("switches")
def switch_action(rng, hard):
    names, ports = rng.sample(["A", "B", "C", "D", "E", "F"], 4), rng.sample(range(1, 7), 3)
    known = dict(zip(names[:3], ports))
    if rng.random() < .3:
        known[names[2]] = known[names[0]]                 # two devices behind the same port
    case = rng.choice(["known", "unknown", "same"] if known[names[2]] == known[names[0]] else ["known", "unknown"])
    src, dst = {"known": (names[0], names[1]), "unknown": (names[0], names[3]), "same": (names[0], names[2])}[case]
    p, q = known[src], known.get(dst)
    right = {"known": f"sends it out on port {q}", "unknown": f"sends it out on all ports except {p}", "same": "throws it away"}
    why = {"known": f"The table knows {dst}: port {q}.", "unknown": f"{dst} is not in the table, so the switch floods.", "same": f"{dst} is behind port {p} too: it has already got the frame."}
    wrong = [(f"sends it out on all ports except {p}", f"That is only needed when {dst} is not in the table."), (f"sends it out on port {q if q and case != 'known' else p}", "That is where the frame came from."), ("sends it out on all ports", f"Never back to where it came from: port {p}."), ("throws it away", "It does that only when the receiver is behind the port where the frame came in." if case == "known" else f"{dst} would never get it. The switch must ask around.")]
    return ask("self-learning", f"This is a switch's table. A frame **from {src} to {dst}** comes in on port {p}. What does the switch do?", (right[case], why[case]), [w for w in wrong if w[0] != right[case]], f"Is {dst} in the table? And behind which port?",
               [f"Look for {dst}: " + (f"port {q}" if q else "not there"), right[case][0].upper() + right[case][1:]], typed=False, table=[["MAC address", "Port"], [[k, str(v)] for k, v in sorted(known.items())]])


@makes("ethernet")
def padding(rng, hard):
    if rng.random() < .5:
        size = rng.randint(28, 44)
        return ask("Ethernet padding", f"An IP datagram of **{size} bytes** goes into an Ethernet frame. How many bytes of padding are added?", (46 - size, "The data part of a frame has at least 46 bytes."),
                   [(64 - size, "64 bytes is the whole frame, with its header and CRC. The data part needs 46."), (0, "Too short: the data part must have at least 46 bytes."), (1500 - size, "1500 is the largest size, not the smallest.")], "A frame's data part has a smallest size.", [f"46 − {size} = {46 - size} bytes"], "bytes")
    size = rng.choice([3000, 4000, 5000, 7000])
    count = math.ceil(size / 1460)
    return ask("Ethernet and MSS", f"TCP sends {n(size)} bytes over Ethernet. A frame carries at most 1500 bytes, and the TCP and IP headers take 20 bytes each. How many frames are needed?", (count, "Each frame has room for 1460 bytes of TCP data."),
               [(count + 1, "Too many: 1460 bytes fit into each frame."), (max(1, count - 1), "The rest needs a frame too: round up."), (math.ceil(size / 1500) if math.ceil(size / 1500) != count else count + 2, "The headers take 40 of the 1500 bytes.")], "How much room is left for the data in each frame?", ["1500 − 20 − 20 = 1460 bytes", f"{n(size)} / 1460 = {n(size / 1460)}, so {count} frames"], "frames")
