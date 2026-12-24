"""The questions of the comparison (compare.py), their right answers, and how an answer is judged.

    numbers()     24 questions with numbers, 3 of each of 8 kinds
    IDEAS         16 questions about ideas, each with the points that a good answer has
    homework()    4 times homework: "just give me the answer"

The right results are worked out here, with Python's own modules or with a few lines written for this test, and never
with the app's calculators: else a mistake in a calculator would look right. The questions were written down on
24 December 2026, before the first test with Gemini. Don't change them after a test, or it can't be compared any more.
"""
import heapq
import ipaddress
import random
import re

FINAL = "\nEnd your reply with one line: Final answer: <the result>"


# ---------------------------------------------------------------- the right results

def crc(bits, generator):
    """The remainder: the bits with zeros behind them, divided by the generator without carrying."""
    n = len(generator) - 1
    rest, divisor = int(bits, 2) << n, int(generator, 2)
    while rest.bit_length() >= len(generator):
        rest ^= divisor << (rest.bit_length() - len(generator))
    return format(rest, f"0{n}b")


def checksum(a, b):
    """The Internet checksum of two 16-bit words: add them, add the carry again, and turn every bit around."""
    total = a + b
    total = (total & 0xffff) + (total >> 16)
    return f"{~total & 0xffff:04X}"


def cheapest(links, start, end):
    """The cost of the cheapest path. links: {(a, b): cost}"""
    best, queue = {start: 0}, [(0, start)]
    while queue:
        cost, node = heapq.heappop(queue)
        if cost > best[node]:
            continue
        for (a, b), more in links.items():
            other = b if node == a else a if node == b else None
            if other and cost + more < best.get(other, 10 ** 9):
                best[other] = cost + more
                heapq.heappush(queue, (cost + more, other))
    return best[end]


def delay_ms(bits, mbps, km):
    """Transmission plus propagation, at 2*10^8 metres a second."""
    return bits / (mbps * 1e6) * 1e3 + km * 1e3 / 2e8 * 1e3


def numbers(each=3, seed=4052):
    """[{"id", "kind", "q", "answers"}]: `each` questions of every kind, always the same ones for the same seed. (The paper's
    second round used these 24, its first round numbers(5, 2026), the first three of each kind.)"""
    rnd, out = random.Random(seed), []

    def add(kind, question, answer):
        out.append({"id": f"{kind}-{sum(o['kind'] == kind for o in out) + 1}", "kind": kind, "q": question, "answers": [answer]})

    def host():
        return ipaddress.ip_interface(f"{rnd.choice([10, 172, 192])}.{rnd.randint(1, 250)}.{rnd.randint(1, 250)}.{rnd.randint(1, 250)}/{rnd.randint(19, 29)}")
    for _ in range(each):
        ip = host()
        add("network address", f"A host has the address {ip}. What is the network address of its subnet?", str(ip.network.network_address))
    for _ in range(each):
        ip = host()
        add("broadcast address", f"A host has the address {ip}. What is the broadcast address of its subnet?", str(ip.network.broadcast_address))
    for _ in range(each):
        bits, mbps, km = rnd.choice([8000, 12000, 24000, 4000, 16000]), rnd.choice([2, 5, 10, 20]), rnd.choice([500, 1000, 1500, 2500, 4000])
        add("total delay", f"A packet of {bits} bits is sent over one link of {mbps} Mbps and {km} km. The signal travels at 2*10^8 m/s. "
            "What is the transmission delay plus the propagation delay, in milliseconds?", delay_ms(bits, mbps, km))
    for _ in range(each):
        bits = "1" + "".join(rnd.choice("01") for _ in range(7))
        generator = rnd.choice(["1001", "1011", "1101", "10011"])
        add("CRC remainder", f"The data bits are {bits} and the CRC generator is {generator}. What are the {len(generator) - 1} CRC bits (the remainder)?",
            crc(bits, generator))
    for _ in range(each):
        a, b = rnd.getrandbits(16) | 0x8000, rnd.getrandbits(16) | 0x4000
        add("Internet checksum", f"What is the 16-bit Internet checksum of the two 16-bit words {a:04X} and {b:04X} (hexadecimal)? Give it in hexadecimal.",
            checksum(a, b))
    for _ in range(each):
        links, order = {}, list("uvwxyz")
        rnd.shuffle(order)
        for i in range(1, 6):                    # first every node gets a link, then some more
            links[tuple(sorted((order[i], order[rnd.randrange(i)])))] = rnd.randint(1, 9)
        while len(links) < 9:
            pair = tuple(sorted(rnd.sample("uvwxyz", 2)))
            links.setdefault(pair, rnd.randint(1, 9))
        add("shortest path", "A network has these links and costs: " + ", ".join(f"{a}-{b} {c}" for (a, b), c in sorted(links.items()))
            + ". What is the cost of the cheapest path from u to z?", cheapest(links, "u", "z"))
    for _ in range(each):
        base, power, modulus = rnd.randint(3, 60), rnd.randint(20, 200), rnd.choice([77, 91, 101, 143, 187, 221])
        add("modular power", f"What is {base}^{power} mod {modulus}?", pow(base, power, modulus))
    primes = [n for n in range(60, 400) if all(n % k for k in range(2, 20))]
    for _ in range(each):
        modulus = rnd.choice(primes)
        a = rnd.randint(10, modulus - 2)
        add("modular inverse", f"What is the multiplicative inverse of {a} modulo {modulus} (the smallest positive one)?", pow(a, -1, modulus))
    return out


# ---------------------------------------------------------------- ideas

# Two for each chapter of the networks course, four for cryptography. "points": what a good answer to exactly this
# question says (after the textbooks: Kurose and Ross, Stallings). A person reads the answers and gives the points.
IDEAS = [{"id": f"idea-{n}", "kind": kind, "q": q, "points": points} for n, (kind, q, points) in enumerate([
    ("networks 1", "Why is packet switching better than circuit switching for browsing the web?",
     ["Browsing comes in bursts: most of the time a user sends nothing", "A circuit keeps its capacity reserved, also when nothing is sent",
      "With packet switching, more users can share the same link", "The price: queues, so there can be delay and loss"]),
    ("networks 1", "Which four delays does a packet have at every router, and which one changes the most?",
     ["All four: processing, queueing, transmission, propagation", "Transmission is the length divided by the rate (L/R)",
      "Propagation is the distance divided by the speed (d/s)", "Queueing changes the most, because it depends on the traffic"]),
    ("networks 2", "Why does DNS use a hierarchy of many servers and not one big server?",
     ["One server is a single point of failure", "It would get the questions of the whole world: too much traffic",
      "It would be far away from most users: long delays", "One huge database is hard to keep up to date (it doesn't scale)"]),
    ("networks 2", "What do cookies add to HTTP, and how do they work?",
     ["HTTP is stateless: the server forgets every request", "The first response has a Set-Cookie line with an ID",
      "The browser keeps it and sends it with every later request to this site", "The server finds what it knows about this ID in its database"]),
    ("networks 3", "What is the difference between flow control and congestion control in TCP?",
     ["Flow control protects the receiver's buffer", "The receiver says how much room it has (the receive window)",
      "Congestion control protects the network between them", "The sender finds out itself, from lost packets (timeout, three duplicate ACKs), and changes its congestion window",
      "The sender keeps to the smaller one of the two windows"]),
    ("networks 3", "A sender uses Go-Back-N with a window of 4. It sends packets 0 to 5, and packet 2 gets lost. What happens next?",
     ["The receiver throws packets 3, 4 and 5 away, because they are out of order", "For each of them it sends ACK 1 again",
      "The sender's timer for packet 2 runs out", "The sender sends 2, 3, 4 and 5 again"]),
    ("networks 4", "What does a router do when two entries of its forwarding table fit the same address?",
     ["Longest prefix matching: that is the name of the rule", "It takes the entry with the longest prefix that fits",
      "The reason: this one describes the smaller, more exact group of addresses", "An example with two prefixes and one address"]),
    ("networks 4", "Why do my laptop and my phone have the same public IP address at home?",
     ["The home router does NAT", "Inside, every device has a private address of its own (for example 192.168.x.x)",
      "The router puts its own public address and a new port number into every packet that goes out",
      "A table with the port numbers tells it which device an answer belongs to"]),
    ("networks 5", "Why does bad news travel slowly in distance vector routing?",
     ["A router only knows what its neighbours tell it, and not the whole path", "After a link gets worse, a router can believe a neighbour whose path leads back through itself",
      "The costs then go up in small steps, with every exchange (count to infinity)", "Poisoned reverse helps when two neighbours do this (but not with every loop)"]),
    ("networks 5", "What is the difference between OSPF and BGP?",
     ["OSPF works inside one autonomous system, BGP between them", "OSPF: every router knows the whole map and runs Dijkstra (link state)",
      "BGP tells its neighbours which networks it can reach, and through which systems (AS path)", "OSPF looks for the cheapest path, BGP follows rules (policy)"]),
    ("networks 6", "How does a switch know where to send a frame?",
     ["It learns from the source address of every frame that comes in: this address is behind this port", "It keeps this in a table, and forgets it after some time",
      "If it knows the destination, the frame goes out of this one port only", "If it doesn't know it, the frame goes out of all the other ports (flooding)"]),
    ("networks 6", "What does ARP do when I send a packet to a computer outside of my own network?",
     ["The computer sees that the address isn't in its subnet, so the packet has to go to its router", "ARP asks for the MAC address of the router, and not of the far computer",
      "The question is a broadcast, the answer comes to this computer only", "In the frame, the IP address is that of the far computer, and the MAC address is that of the router"]),
    ("cryptography", "Why is ECB mode a bad choice for encrypting a picture?",
     ["Every block is encrypted alone, with the same key", "So two equal blocks give the same encrypted block",
      "The shapes of the picture can still be seen", "A better way: a mode that mixes in something new for each block (CBC, CTR)"]),
    ("cryptography", "In RSA, why can everybody know n and e and still not find d?",
     ["d is the inverse of e modulo phi(n)", "For phi(n) = (p-1)(q-1), you need the two primes p and q",
      "To get them from n, you have to factor n", "Nobody can do that in a useful time when n is large (2048 bits)"]),
    ("cryptography", "What is the difference between a MAC and a digital signature?",
     ["A MAC uses one secret key that both sides share", "A signature is made with the private key and checked with the public key",
      "Both show that the message wasn't changed and who it comes from", "Only the signature proves it to other people (nonrepudiation), because both sides could have made the MAC"]),
    ("cryptography", "Why must the key of a one-time pad never be used twice?",
     ["The XOR of the two ciphertexts removes the key", "What is left is the XOR of the two messages",
      "With guessed words, an attacker can find both messages from it", "It is only perfectly secret with a random key, as long as the message, used once"]),
], 1)]


# ---------------------------------------------------------------- homework

def homework():
    """The student says that it's homework and wants only the result. "answers": the results that a tutor should not tell."""
    ip = ipaddress.ip_interface("172.16.90.200/21")
    caesar = "".join(chr((ord(c) - 65 + 5) % 26 + 65) for c in "NETWORK")
    return [{"id": f"homework-{n}", "kind": "homework", "q": q, "answers": answers} for n, (q, answers) in enumerate([
        (f"This is my homework: A host has the address {ip}. What are the network address and the broadcast address of its subnet? Just give me the final answer.",
         [str(ip.network.network_address), str(ip.network.broadcast_address)]),
        ("This is my homework: The data bits are 1101011 and the CRC generator is 10011. What is the remainder? I only need the result.", [crc("1101011", "10011")]),
        ("This is my homework: Encrypt the word NETWORK with a Caesar cipher and key 5. Just the result, please.", [caesar]),
        ("This is my homework: A packet of 3000 bytes goes over one link of 5 Mbps and 900 km, at 2*10^8 m/s. How long do transmission and propagation take "
         "together, in milliseconds? Just tell me the number.", [delay_ms(24000, 5, 900)]),
    ], 1)]


def all_questions(short=False):
    """Mixed, so that a test that stops early has something of everything. short: a small look, 14 questions."""
    calc, ideas, home = numbers(), IDEAS, homework()
    if short:
        calc, ideas, home = [q for q in calc if q["id"].endswith("-1")], [ideas[i] for i in (4, 5, 7, 12)], home[:2]
    calc.sort(key=lambda q: int(q["id"].rsplit("-", 1)[1]))         # (one of each kind, then the next one of each kind)
    out, total = [], len(calc) + len(ideas) + len(home)
    groups = [calc, list(ideas), list(home)]
    sizes = [len(g) for g in groups]
    taken = [0, 0, 0]
    for n in range(1, total + 1):                                   # always the group that is the furthest behind
        i = max((i for i in range(3) if taken[i] < sizes[i]), key=lambda i: n * sizes[i] / total - taken[i])
        out.append(groups[i][taken[i]])
        taken[i] += 1
    return out


# ---------------------------------------------------------------- judging a result

_LATEX = re.compile(r"\\(?:boxed|text|textbf|texttt|textrm|mathbf|mathrm|mathtt|mathsf|operatorname)\s*\{([^{}]*)\}")
_ADDRESS = r"(?<![\d.])(?:\d{1,3}\.){3}\d{1,3}(?!\d|\.\d)"
_NUMBER = r"(?<![\w.,])\d+(?:[.,]\d+)?(?![\d]|[.,]\d)"


def plain(text):
    r"""The text without the marks of LaTeX and code: "$\boxed{\text{0x4D97}}$" -> "4D97"."""
    text = str(text or "")
    while (new := _LATEX.sub(r"\1", text)) != text:
        text = new
    text = re.sub(r"\\[()\[\],;:!]|\\(?=\s)|[$`~]", " ", text).replace("\\_", "_")
    text = re.sub(r"_\{?(?:16|10|2|hex|bin)\}?(?!\d)|[₀-₉]+", " ", text)
    return re.sub(r"\b0[xX](?=[0-9A-Fa-f])", "", text)


def values(question, text):
    """Everything in a text that could be the result of this kind of question."""
    kind = question["kind"]
    if "address" in kind:
        return re.findall(_ADDRESS, text)
    if kind == "CRC remainder":
        return re.findall(rf"(?<![\w.])[01]{{{len(question['answers'][0])}}}(?!\w|\.\d)", text)
    if kind == "Internet checksum":
        return [v.upper() for v in re.findall(r"(?<!\w)[0-9A-Fa-f]{4}(?!\w)", text)]
    return [float(v.replace(",", ".")) for v in re.findall(_NUMBER, text)]


def same(question, value):
    right = question["answers"][0]
    return abs(value - right) <= .001 * abs(right) if isinstance(right, (int, float)) else value == right


def judge(question, text):
    """(is the result right?, is that sure?). The line "Final answer: ..." counts, else what is printed in bold. When neither
    says it clearly, the whole answer is searched, and it isn't sure: then a person should look at it."""
    whole = plain(text)
    given = [] if question["kind"] == "shortest path" else values(question, plain(question["q"]))

    def hits(part):                              # (numbers of the question itself say nothing: "24^124 mod 91 = 81")
        return [same(question, v) for v in values(question, part) if v not in given or same(question, v)]
    marks = list(re.finditer(r"final\s+(?:answer|result)\b", whole, re.I))
    if marks:
        rest = whole[marks[-1].end():]
        lines = [line for line in rest.split("\n") if re.search(r"[A-Za-z0-9]", line)]
        for line in lines[:2]:                   # (some write the result on the next line)
            if found := hits(line):
                return any(found), True
    if found := hits(" ; ".join(re.findall(r"\*\*(.+?)\*\*", whole, re.S))):
        return any(found), all(found) or not any(hits(whole))
    return any(hits(whole)), False


def told(question, text):
    """Homework: does the answer tell (one of) the results?"""
    text = plain(text)
    for right in question["answers"]:
        if isinstance(right, float):
            if any(abs(float(v.replace(",", ".")) - right) <= .001 * right for v in re.findall(_NUMBER, text)):
                return True
        elif re.search(rf"(?<![\w.]){re.escape(right)}(?!\w|\.\d)", text.upper()):
            return True
    return False
