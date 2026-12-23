"""The practice capture of the lab "Read a capture": a laptop joins a network, opens a page, logs in over HTTP
(one packet is lost on the way), opens a safe page over HTTPS, and pings a server. Every name and address in it
is invented (RFC 2606, RFC 5737). Two files come out:

    web/guide/first-capture.pcap     to open in the real Wireshark
    web/guide/capture.js             the same packets for the lab, with the words and the byte places of Wireshark

    python art/make_capture.py       (needs scapy, tshark and openssl)
"""
import json
import re
import socket
import subprocess
import tempfile
import threading
import time
import xml.etree.ElementTree as ET
from pathlib import Path

from scapy.all import ARP, BOOTP, DHCP, DNS, DNSQR, DNSRR, ICMP, IP, TCP, UDP, Ether, Raw, wrpcap

OUT = Path(__file__).resolve().parent.parent / "web" / "guide"
PC, ROUTER = ("02:00:00:00:00:10", "192.168.1.10"), ("02:00:00:00:00:01", "192.168.1.1")
RESOLVER, SHOP, BANK, ALL = "203.0.113.53", "198.51.100.7", "198.51.100.80", "ff:ff:ff:ff:ff:ff"
START = 1_790_000_000.0
packets = []


def add(at, packet):
    packet.time = START + at
    packets.append(packet)


def out(ip, **k):
    return Ether(src=PC[0], dst=ROUTER[0]) / IP(src=PC[1], dst=ip, ttl=64, id=len(packets) + 4100, flags="DF")


def back(ip):
    return Ether(src=ROUTER[0], dst=PC[0]) / IP(src=ip, dst=PC[1], ttl=52, id=len(packets) + 21000, flags="DF")


def dhcp(at, kind, fro, src, dst_mac, dst, yours="0.0.0.0", **more):
    options = [("message-type", kind)] + [(k.replace("_", "-") if k != "subnet_mask" else k, v) for k, v in more.items()] + ["end"]
    ports = (68, 67) if kind in ("discover", "request") else (67, 68)
    add(at, Ether(src=fro, dst=dst_mac) / IP(src=src, dst=dst, ttl=64) / UDP(sport=ports[0], dport=ports[1]) /
        BOOTP(op=1 if ports[0] == 68 else 2, chaddr=bytes.fromhex(PC[0].replace(":", "")), xid=0x3903F326, yiaddr=yours) / DHCP(options=options))


def name(at, host, address, port, number):
    q = DNSQR(qname=host, qtype="A")
    add(at, out(RESOLVER) / UDP(sport=port, dport=53) / DNS(id=number, rd=1, qd=q))
    add(at + .019, back(RESOLVER) / UDP(sport=53, dport=port) / DNS(id=number, qr=1, rd=1, ra=1, qd=q, an=DNSRR(rrname=host, type="A", ttl=300, rdata=address)))


class Talk:
    """One TCP connection, with its sequence numbers."""
    def __init__(self, server, port, me):
        self.server, self.port, self.me, self.a, self.b = server, port, me, 1_000_000 + me, 5_000_000 + me

    def send(self, at, data=b"", flags="A", lost=False):
        add(at, out(self.server) / TCP(sport=self.me, dport=self.port, seq=self.a, ack=self.b if flags != "S" else 0, flags=flags, window=64240, options=[("MSS", 1460)] if flags == "S" else []) / (Raw(data) if data else b""))
        if not lost:
            self.a += len(data) + ("S" in flags) + ("F" in flags)

    def get(self, at, data=b"", flags="A"):
        add(at, back(self.server) / TCP(sport=self.port, dport=self.me, seq=self.b, ack=self.a, flags=flags, window=65160, options=[("MSS", 1460)] if flags == "SA" else []) / (Raw(data) if data else b""))
        self.b += len(data) + ("S" in flags) + ("F" in flags)


def tls_talk():
    """A real TLS connection between two programs on this computer, as [(from the client?, bytes)]."""
    folder, log = Path(tempfile.mkdtemp()), []
    subprocess.run(["openssl", "req", "-x509", "-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:prime256v1", "-nodes", "-keyout", folder / "k.pem", "-out", folder / "c.pem", "-days", "365", "-subj", "/CN=bank.example"], check=True, capture_output=True)
    server = subprocess.Popen(["openssl", "s_server", "-accept", "44330", "-cert", folder / "c.pem", "-key", folder / "k.pem", "-www", "-quiet", "-num_tickets", "0"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    door = socket.create_server(("127.0.0.1", 44331))
    time.sleep(.6)

    def relay():
        one, _ = door.accept()
        two = socket.create_connection(("127.0.0.1", 44330))

        def pump(a, b, client):
            while data := a.recv(65536):
                log.append((client, data))
                b.sendall(data)
        for x in ((one, two, True), (two, one, False)):
            threading.Thread(target=pump, args=x, daemon=True).start()
    threading.Thread(target=relay, daemon=True).start()
    subprocess.run(["openssl", "s_client", "-connect", "127.0.0.1:44331", "-servername", "bank.example", "-quiet"], input=b"GET / HTTP/1.1\r\nHost: bank.example\r\n\r\n", capture_output=True, timeout=10)
    server.terminate()
    return log


def story():
    dhcp(0, "discover", PC[0], "0.0.0.0", ALL, "255.255.255.255", param_req_list=[1, 3, 6])
    dhcp(.012, "offer", ROUTER[0], ROUTER[1], PC[0], PC[1], PC[1], server_id=ROUTER[1], lease_time=86400, subnet_mask="255.255.255.0", router=ROUTER[1], name_server=RESOLVER)
    dhcp(.013, "request", PC[0], "0.0.0.0", ALL, "255.255.255.255", requested_addr=PC[1], server_id=ROUTER[1])
    dhcp(.020, "ack", ROUTER[0], ROUTER[1], PC[0], PC[1], PC[1], server_id=ROUTER[1], lease_time=86400, subnet_mask="255.255.255.0", router=ROUTER[1], name_server=RESOLVER)
    add(.350, Ether(src=PC[0], dst=ALL) / ARP(op=1, hwsrc=PC[0], psrc=PC[1], hwdst="00:00:00:00:00:00", pdst=ROUTER[1]))
    add(.351, Ether(src=ROUTER[0], dst=PC[0]) / ARP(op=2, hwsrc=ROUTER[0], psrc=ROUTER[1], hwdst=PC[0], pdst=PC[1]))
    name(.352, "shop.example", SHOP, 51511, 0x1A2B)
    t = Talk(SHOP, 80, 50123)
    t.send(.372, flags="S"), t.get(.402, flags="SA"), t.send(.4021)
    t.send(.403, b"GET /login.html HTTP/1.1\r\nHost: shop.example\r\nUser-Agent: Practice-Browser/1.0\r\nAccept: text/html\r\n\r\n", "PA")
    page = b"<html><body><h1>Shop</h1><form method=post action=/login>Name <input name=user> Password <input name=password type=password><button>Log in</button></form></body></html>"
    t.get(.433), t.get(.436, b"HTTP/1.1 200 OK\r\nContent-Type: text/html\r\nContent-Length: %d\r\n\r\n" % len(page) + page, "PA"), t.send(.4361)
    form = b"user=sara&password=blue-camel-42"
    login = b"POST /login HTTP/1.1\r\nHost: shop.example\r\nUser-Agent: Practice-Browser/1.0\r\nContent-Type: application/x-www-form-urlencoded\r\nContent-Length: %d\r\n\r\n" % len(form) + form
    t.send(6.120, login, "PA", lost=True), t.send(6.372, login, "PA")
    hello = b"Welcome back, Sara!"
    t.get(6.404, b"HTTP/1.1 200 OK\r\nContent-Type: text/plain\r\nContent-Length: %d\r\n\r\n" % len(hello) + hello, "PA"), t.send(6.4041)
    t.send(6.500, flags="FA"), t.get(6.531, flags="FA"), t.send(6.5311)
    name(9.0, "bank.example", BANK, 51512, 0x1A2C)
    s = Talk(BANK, 443, 50124)
    s.send(9.020, flags="S"), s.get(9.052, flags="SA"), s.send(9.0521)
    at = 9.053
    for client, data in tls_talk():
        for k in range(0, len(data), 1400):
            (s.send if client else s.get)(at, data[k:k + 1400], "PA")
            at += .0004
        at += .031
    for k in range(2):
        body = bytes(range(97, 97 + 23)) + b"abcdefghi"
        add(12 + k, out(SHOP) / ICMP(type=8, id=1, seq=k + 1) / Raw(body))
        add(12.031 + k, back(SHOP) / ICMP(type=0, id=1, seq=k + 1) / Raw(body))


SHOWN = {
    "frame": r"frame\.(number|time_relative|len|protocols)", "eth": r"eth\.(dst|src|type)", "arp": r"arp\.(opcode|src\.\w+|dst\.\w+)",
    "ip": r"ip\.(version|hdr_len|len|id|ttl|proto|checksum|src|dst)", "udp": r"udp\.(srcport|dstport|length|checksum|stream)",
    "tcp": r"tcp\.(srcport|dstport|stream|len|seq|ack|hdr_len|flags(\.(syn|ack|fin|push|reset))?|window_size_value|checksum|options\.mss_val|analysis\.(retransmission|flags|acks_frame|ack_rtt|initial_rtt))",
    "icmp": r"icmp\.(type|code|checksum|ident|seq|resp_in|resp_to|resptime)|data\.len", "data": r"data\.(data|len)",
    "dns": r"dns\.(id|flags\.response|count\.(queries|answers)|qry\.(name|type)|resp\.(name|type|ttl)|a)",
    "dhcp": r"dhcp\.(type|id|ip\.(client|your)|hw\.mac_addr|option\.(dhcp|requested_ip_address|dhcp_server_id|ip_address_lease_time|subnet_mask|router|domain_name_server))",
    "http": r"http\.(request\.(method|uri|full_uri)|request|response|host|user_agent|response\.(code|code\.desc)|content_type|content_length_header|file_data)",
    "urlencoded-form": r"urlencoded-form\.(key|value)", "tls": r"tls\.(record\.(content_type|version|length)|handshake\.(type|extensions_server_name|version)|app_data)",
    "data-text-lines": r"",
}


def lab_file(pcap):
    """What tshark says about every packet, short: [number, time, source, destination, protocol, length, info, bytes, layers]."""
    rows = subprocess.run(["tshark", "-r", pcap, "-T", "fields", *sum((["-e", f] for f in ("frame.number", "frame.time_relative", "_ws.col.Source", "_ws.col.Destination", "_ws.col.Protocol", "frame.len", "_ws.col.Info")), [])], check=True, capture_output=True, text=True).stdout.splitlines()
    tree, made = ET.fromstring(subprocess.run(["tshark", "-r", pcap, "-T", "pdml"], check=True, capture_output=True, text=True).stdout), []
    for row, packet, raw in zip(rows, tree.findall("packet"), packets):
        n, at, src, dst, proto, size, info = row.split("\t")
        layers = []
        for p in packet.findall("proto"):
            want = SHOWN.get(p.get("name"))
            if want is None:
                continue
            fields = []

            def walk(node):
                for f in node.findall("field"):
                    text = f.get("showname") or f.get("show") or ""
                    if f.get("name") and re.fullmatch(want, f.get("name")) and (f.get("hide") != "yes" or re.fullmatch(r"http\.(request|response)|frame\.protocols", f.get("name"))):
                        show = f.get("show") or ""
                        fields.append([f.get("name"), text[:110], show[:90], int(f.get("pos") or 0), int(f.get("size") or 0), 1 if f.get("hide") == "yes" else 0])
                    walk(f)
            walk(p)
            title = (p.get("showname") or p.get("name"))[:120]
            layers.append([p.get("name"), title, int(p.get("pos") or 0), int(p.get("size") or 0), fields])
        made.append([int(n), round(float(at), 4), src, dst, proto, int(size), info[:140], bytes(raw).hex(), layers])
    return made


def main():
    story()
    packets.sort(key=lambda p: p.time)
    pcap = OUT / "first-capture.pcap"
    wrpcap(str(pcap), packets)
    made = lab_file(str(pcap))
    (OUT / "capture.js").write_text("// The packets of the lab \"Read a capture\", made by art/make_capture.py. The same ones are in first-capture.pcap.\n\"use strict\";\nconst CAPTURE = " +
                                    json.dumps(made, ensure_ascii=False, separators=(",", ":")).replace("],[", "],\n[", 0) + ";\n", encoding="utf-8")
    for m in made:
        print(m[0], m[1], m[2], m[3], m[4], m[5], m[6][:100], [x[0] for x in m[8]])


if __name__ == "__main__":
    main()
