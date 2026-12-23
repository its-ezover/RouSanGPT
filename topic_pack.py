"""What the tutor gets to know before it answers: the course's own lesson about the topic.

    find("why does TCP need three messages")     -> the topic (its entry in course_map.json), or None
    pack(topic)                                  -> Pack: .text for the AI, .pictures, .check
    place(text, pack, kind)                      -> the answer with its picture markers in order, and the pictures

A lesson is written, checked against the slides and has the calculators' numbers. An AI that teaches
from it explains better than one that has only search results. The course's own exercises are never sent.
"""
import re
from dataclasses import dataclass, field

import course_guide
import course_map
import guide_films
import lesson_player
import practice

MOST = 9000                             # letters of a lesson that are sent
MOST_SECOND = 3500                      # of the second one, when a question compares two topics

# What students call a topic when they do not use its name in the course. A pattern may also be
# Arabic. First match wins only among patterns of the same length: the longest match counts.
EVERYDAY = {
    "what_is_the_internet": r"what(?:'s| is) the internet\b|شو (?:هو )?(?:ال)?[إا]نترنت",
    "protocols": r"what(?:'s| is| are) (?:a |network )?protocols?\b",
    "access_networks": r"\b(?:dsl|ftth|fiber to the home|cable modem|home network)\b",
    "physical_media": r"\b(?:fiber|copper|coax\w*|twisted pair)\b",
    "packet_switching": r"\bstore[- ]and[- ]forward\b|\bpacket switching\b",
    "circuit_switching": r"\bcircuit[- ]switch\w*|\b(?:fdm|tdm)\b",
    "internet_structure": r"\b(?:tier[- ]?1|isps?|ixps?|internet exchange)\b",
    "packet_delay": r"\b(?:transmission|propagation|queu\w+|nodal|processing|end[- ]to[- ]end) delays?\b|\bhow long\b.*\b(?:put|push|send|transmit|take)\b.*\b(?:packet|bytes?|bits?|file)\b.*\b(?:[kmg]bps|link)\b|\btraffic intensity\b",
    "loss_and_traceroute": r"\btrace ?route\b|\bpacket loss\b|\bpackets? (?:get|be|are|is) (?:lost|dropped)\b",
    "throughput": r"\bbottleneck\b|\bthroughput\b",
    "protocol_layers": r"\b(?:osi|tcp/ip) (?:model|stack|layers?)\b|\b(?:five|5|seven|7) layers\b|\blayering\b|طبقات",
    "encapsulation": r"\bencapsul\w+|\bheaders? (?:added|around)\b|\bsegment,? datagram\b",
    "networks_under_attack": r"\bd?dos attacks?\b|\bmalware\b|\bpacket sniff\w+|\bip spoof\w+|\bbotnet\b",
    "app_architectures": r"\bclient[- ]server\b|\bpeer[- ]to[- ]peer architecture\b",
    "processes_and_sockets": r"\bsockets?\b|\bport numbers?\b|\bwhat(?:'s| is) a port\b",
    "http_overview": r"\bhttp\b.*\bstateless\b|\bwhat(?:'s| is) http\b|\bhow does http work\b",
    "persistent_http": r"\b(?:non-?)?persistent\b|\bpipelining in http\b|\bhttp pipelin\w+",
    "http_messages": r"\bstatus codes?\b|\b(?:404|304|200 ok|301)\b|\bget and post\b|\bhttp (?:request|response)(?: message)?s?\b",
    "cookies": r"\bcookies?\b",
    "web_caching": r"\b(?:web )?cach(?:e|ing)\b|\bproxy server\b|\bconditional get\b",
    "email": r"\bsmtp\b|\bimap\b|\bpop3\b|\be-?mails?\b",
    "dns": r"\bdns\b|\b(?:find|get|look up)\w* the (?:ip )?address of a (?:web ?site|name)\b|\bname servers?\b|\bdomain names?\b",
    "p2p_file_distribution": r"\bbittorrent\b|\btorrents?\b|\bp2p\b",
    "video_streaming_cdn": r"\bdash\b|\bcdns?\b|\bnetflix\b|\bvideo streaming\b",
    "transport_services": r"\btransport layer\b",
    "multiplexing": r"\b(?:de)?multiplex\w*|\bdemux\b",
    "udp": r"\budp\b|\bchecksum\b",
    "rdt_basics": r"\brdt ?[12]\.\d\b|\breliable data transfer\b|\bnaks?\b",
    "rdt3_stop_and_wait": r"\bstop[- ]and[- ]wait\b|\brdt ?3\.0\b|\bsender utili[sz]ation\b",
    "go_back_n": r"\bgo[- ]?back[- ]?n\b|\bgbn\b|\bpipelin(?:ing|ed)\b",
    "selective_repeat": r"\bselective[- ]repeat\b|\bsr\b(?= (?:receiver|sender|window|protocol)|\W*$)",
    "tcp_segments": r"\bsequence numbers?\b|\back(?:nowledg\w+)? numbers?\b|\btcp header\b|\btcp segments?\b|\bpiggyback\w*",
    "tcp_rtt_timeout": r"\b(?:estimated ?rtt|sample ?rtt|dev ?rtt|timeout ?interval)\b|\btimeouts?\b.*\btcp\b|\btcp\b.*\btimeouts?\b|\bround[- ]trip time\b",
    "tcp_reliable_transfer": r"\bfast retransmit\b|\bduplicate acks?\b|\bcumulative acks?\b|\bretransmi\w+\b.*\btcp\b|\btcp\b.*\bretransmi\w+",
    "tcp_flow_control": r"\bflow control\b|\brwnd\b|\breceive window\b|\breceiver'?s? buffer\b",
    "tcp_3_way_handshake": r"\bhand ?shake\b|\bthree messages\b|\b3 messages\b|\bsyn(?:[- ]?ack)?\b|3 رسائل|المصافحة",
    "tcp_closing": r"\bfin\b|\bclos(?:e|ing)\b.*\b(?:tcp|connection)\b|\btime[_ ]wait\b",
    "congestion_principles": r"\bwhat(?:'s| is) congestion\b|\bcosts? of congestion\b|\bcauses? of congestion\b",
    "tcp_congestion_control": r"\bcongestion (?:control|window|avoidance)\b|\bslow start\b|\baimd\b|\bcwnd\b|\bssthresh\b|\btcp (?:reno|tahoe)\b|\bfast recovery\b|\bsaw ?tooth\b",
    "network_layer_overview": r"\bforwarding\b.*\brouting\b|\brouting\b.*\bforwarding\b|\bdata plane\b|\bcontrol plane\b",
    "network_service_model": r"\bbest[- ]effort\b",
    "router_architecture": r"\brouters?\b.*\binside\b|\binside (?:of )?(?:a |the )?router\b|\bparts of a router\b|\b(?:input|output) ports?\b|\bwhat does a router do\b|شو بعمل (?:ال)?راوتر",
    "longest_prefix_matching": r"\blongest[- ]prefix\b|\bforwarding tables?\b",
    "switching_fabrics": r"\bswitching fabrics?\b|\bcrossbar\b",
    "router_queueing": r"\bhead[- ]of[- ](?:the[- ])?line\b|\bhol blocking\b|\b(?:input|output) (?:port )?queu\w+",
    "packet_scheduling": r"\bround[- ]robin\b|\bwfq\b|\bweighted fair\b|\bpriority (?:queu\w+|scheduling)\b|\bscheduling\b",
    "ipv4_datagram": r"\bipv?4? (?:header|datagram)\b|\btime to live\b|\bttl\b",
    "ip_fragmentation": r"\bfragment\w*|\bmtu\b",
    "ip_subnetting": r"\bsubnet\w*|\bcidr\b|\b(?:network|broadcast) address\b|\d/(?:[89]|[12]\d|3[0-2])\b|\bhow many hosts\b",
    "address_allocation": r"\broute aggregation\b|\bicann\b|\bwhere do ip addresses come from\b",
    "dhcp": r"\bdhcp\b|\b(?:get|give|assign)\w*\b.*\ban? ip address(?:es)?\b",
    "nat": r"\bnat\b|\bnetwork address translation\b|\bprivate (?:ip )?address(?:es)?\b",
    "ipv6": r"\bipv6\b|\btunnel(?:l?ing)?\b",
    "generalized_forwarding": r"\bopenflow\b|\bflow tables?\b|\bmatch[- ]plus[- ]action\b",
    "routing_algorithms": r"\blink[- ]state\b.*\bdistance[- ]vector\b|\bdistance[- ]vector\b.*\blink[- ]state\b|\brouting algorithms?\b",
    "dijkstra": r"\bdijkstra\w*|\bshortest paths?\b|\blink[- ]state\b",
    "distance_vector": r"\bdistance[- ]vector\b|\bbellman[- ]?ford\b",
    "dv_link_cost_changes": r"\bcount(?:ing)?[- ]to[- ]infinity\b|\bpoisoned reverse\b|\bbad news travels\b",
    "intra_as_routing": r"\bautonomous systems?\b|\bintra-?as\b|\binter-?as\b",
    "rip_ospf": r"\bospf\b|\brip\b",
    "bgp": r"\bbgp\b|\bhot potato\b|\bas[- ]path\b",
    "sdn_control_plane": r"\bsdn\b|\bsoftware[- ]defined\b",
    "icmp": r"\bicmp\b|\bping\b",
    "network_management": r"\bsnmp\b|\bmib\b",
    "link_layer_services": r"\blink layer\b|\bframing\b|\bnetwork card\b|\bnic\b",
    "error_detection": r"\bcrc\b|\bparity\b|\bdetect\w* (?:bit )?errors?\b|\berror[- ]detect\w+",
    "channel_partitioning": r"\btdma\b|\bfdma\b|\bmultiple access\b|\bmac protocols?\b",
    "aloha": r"\baloha\b",
    "csma_cd": r"\bcsma\b|\bcollisions?\b|\bback-?off\b",
    "taking_turns": r"\btoken (?:ring|passing)\b|\bpolling\b",
    "mac_and_arp": r"\barp\b|\bmac address(?:es)?\b",
    "routing_to_another_subnet": r"\banother (?:subnet|network|lan)\b.*\b(?:mac|frame|send)\b|\b(?:mac|frame|send)\w*\b.*\banother (?:subnet|network|lan)\b",
    "ethernet": r"\bethernet\b",
    "switches": r"\bswitch(?:es)?\b[^?.!]{0,30}\b(?:learn|flood|forward|filter)\w*(?: \w+ address(?:es)?)?|\bswitch(?:es)?\b(?! ?ing)|\bself[- ]learning\b|السويتش",
    "vlans": r"\bvlans?\b|\btrunk\b",
    "mpls": r"\bmpls\b|\blabel[- ]switch\w*",
    "data_center_networks": r"\bdata ?cent(?:er|re)s?\b|\bload balancer\b",
    "day_in_the_life": r"\b(?:open|visit|load|type|enter)\w*\b.*\b(?:web ?sites?|web ?pages?|url|browser|google)\b.*|\bday in the life\b",
    "security_attacks": r"\b(?:passive|active) attacks?\b|\breplay attack\b|\bman in the middle\b|\btraffic analysis\b",
    "cia_triad": r"\bconfidentiality\b|\bintegrity\b|\bcia triad\b",
    "divisibility_gcd": r"\bgcd\b|\bgreatest common\b|\beuclidean algorithm\b",
    "modular_arithmetic": r"\bmodular arithmetic\b|\bmod(?:ulo)?\b(?! inverse)|\bcongruen\w+",
    "extended_euclid_inverse": r"\bextended euclid\w*|\b(?:modular |multiplicative )?inverse\b",
    "fermat_euler": r"\bfermat\b|\btotient\b|\beuler\b|\bphi\(",
    "miller_rabin": r"\bmiller[- ]?rabin\b|\bprimality\b|\btest\b.*\bprime\b",
    "chinese_remainder": r"\bchinese remainder\b|\bcrt\b",
    "discrete_logarithms": r"\bdiscrete log\w*|\bprimitive roots?\b",
    "symmetric_cipher_model": r"\bsymmetric (?:cipher|encryption|key)\b|\bbrute[- ]force\b|\bcryptanalysis\b",
    "caesar_cipher": r"\bcaesar\b|\bshift cipher\b",
    "monoalphabetic_cipher": r"\bmonoalphabetic\b|\bletter frequenc\w+|\bfrequency analysis\b|\bsubstitution cipher\b",
    "playfair_cipher": r"\bplayfair\b",
    "hill_cipher": r"\bhill\b",
    "vigenere_cipher": r"\bvigen[eè]re\b|\bpolyalphabetic\b|\bautokey\b",
    "one_time_pad": r"\bone[- ]time[- ]pad\b|\bvernam\b|\botp\b",
    "transposition_ciphers": r"\brail fence\b|\btransposition\b",
    "block_vs_stream": r"\bblock ciphers?\b.*\bstream ciphers?\b|\bstream ciphers?\b.*\bblock ciphers?\b|\bblock ciphers?\b",
    "feistel_structure": r"\bfeistel\b|\bconfusion and diffusion\b",
    "des": r"\b(?:3)?des\b",
    "avalanche_and_strength": r"\bavalanche\b",
    "finite_fields_gf_p": r"\bgf\(p\)|\bprime fields?\b",
    "finite_fields_gf_2n": r"\bgf\(2|\bgalois\b",
    "aes_structure": r"\baes\b|\brijndael\b",
    "aes_subbytes": r"\bsub ?bytes\b|\bs-?box(?:es)?\b",
    "aes_shiftrows": r"\bshift ?rows\b",
    "aes_mixcolumns": r"\bmix ?columns\b",
    "aes_addroundkey_key_expansion": r"\badd ?round ?key\b|\bkey expansion\b|\bround keys?\b",
    "ecb_cbc": r"\becb\b|\bcbc\b|\bmodes? of operation\b",
    "cfb_ofb": r"\bcfb\b|\bofb\b",
    "ctr_mode": r"\bctr\b|\bcounter mode\b",
    "random_numbers": r"\b(?:pseudo)?random numbers?\b|\b[pt]rngs?\b",
    "prng_algorithms": r"\blcg\b|\bblum\b|\bbbs\b|\blinear congruential\b",
    "stream_ciphers": r"\bstream ciphers?\b|\bkey ?streams?\b",
    "lfsr": r"\blfsrs?\b|\bshift registers?\b",
    "rc4": r"\brc4\b",
    "public_key_principles": r"\bpublic[- ]keys?\b|\basymmetric\b",
    "rsa": r"\brsa\b",
    "rsa_computation": r"\bsquare[- ]and[- ]multiply\b|\bfast exponentiation\b",
    "rsa_security": r"\b(?:break|attack|factor)\w*\b.*\brsa\b|\brsa\b.*\b(?:secure|safe|break|attack|factor)\w*|\btiming attack\b",
    # chapter 12 and the practical part (never the bare word "MAC": that is the address)
    "message_authentication": r"\bmessage authentication\b(?! codes?)",
    "cryptography_basics": r"\bwhat(?:'s| is) crypto(?:graphy|logy|analysis)\b|\bcryptanalysis\b|\bcryptology\b|\b(?:keyless|single[- ]key|two[- ]key) algorithms?\b|\bplain ?text and cipher ?text\b",
    "hash_functions": r"\bhash(?:es|ing| functions?| values?| codes?)?\b|\bsha-?(?:1|2|3|256)\b|\bmd5\b|\bmessage digest\b",
    "hash_uses": r"\b(?:uses?|used|applications?|good) (?:of|for)\b.*\bhash\w*|\bhash\w*\b.*\b(?:used for|uses|applications?|good for)\b|\bvirus detection\b|\bone[- ]way password file\b",
    "simple_hashes": r"\bxor hash\b|\blongitudinal redundancy\b|\bsimple hash functions?\b|\brotated xor\b",
    "hash_requirements": r"\b(?:second |2nd )?pre-?images?\b(?: resist\w*)?|\bcollision[- ](?:resist\w*|free)|\b(?:weak|strong) collision\b|\bone[- ]way property\b",
    "hash_attacks": r"\bbirthday (?:attack|paradox|problem)\b|\byuval\b|\b(?:find|finding|attack\w*|break\w*)\b.*\b(?:hash(?: function)?s?|collisions?)\b",
    "hash_structure": r"\bcompression function\b|\bmerkle\b|\bchaining variable\b|\bsha (?:family|parameters)\b|\biterated hash\b|\bsha-?1 (?:and|vs\.?|versus|or) sha-?\d+\b",
    "sha512_blocks": r"\bsha-?512\b|\bpadding bits\b|\bpadding\b.*\bsha\b|\b80 rounds\b",
    "sha512_round": r"\bmajority function\b|\bconditional function\b|\bmessage schedul\w+|\bword expansion\b|\bw60\b|\bsha-?512\b.*\brounds?\b|\brounds?\b.*\bsha-?512\b",
    "mac_basics": r"\bmessage authentication codes?\b|\bauthentication tag\b|\bmacs?\b(?! addr)(?!.*\b(?:address\w*|frames?|switch\w*|ethernet|arp|table)\b).*\b(?:secret key|signatures?|hash\w*|tag)\b",
    "hmac": r"\bhmac\b|\bopad\b|\blength extension\b",
    "cmac": r"\bcmac\b|\bcbc-mac\b|\bdata authentication algorithm\b",
    "authenticated_encryption": r"\b(?:aes-)?gcm\b|\bccm\b|\bauthenticated encryption\b|\baead\b|\bghash\b|\bencrypt[- ]then[- ]mac\b|\bnonces?\b",
    "packet_tracer_start": r"\bpacket ?tracer\b",
    "packet_tracer_simulation": r"\bsimulation mode\b|\bpdu details\b|\bevent list\b|\bmac address-table\b",
    "packet_tracer_bgp": r"\brouter bgp\b|\bremote-as\b|\bconfigure bgp\b|\bbgp\b.*\b(?:packet ?tracer|cisco)\b|\bshow ip bgp\b",
    "packet_tracer_router": r"\bno shutdown\b|\bconfigure (?:a |the |my )?(?:cisco )?router\b|\benable secret\b|\bline (?:vty|console)\b|\bbasic router config\w*",
    "packet_tracer_static": r"\bstatic rout\w+(?: in packet ?tracer)?|\bip route\b|\bdefault route\b|\bclock rate\b",
    "packet_tracer_dynamic": r"\brouter (?:rip|ospf)\b|\bripv2\b|\bpassive[- ]interface\b|\bconfigure (?:rip|ospf)\w*|\b(?:rip|ospf|dynamic routing)\b.*\b(?:packet ?tracer|cisco)\b|\bdynamic routing\b",
    "packet_tracer_dhcp_ftp": r"\bftp\b|\bdhcp pool\b|\b(?:configure|set up) dhcp\b|\bhelper[- ]address\b|\bdhcp\b.*\bpacket ?tracer\b",
    "packet_tracer_ipv6": r"\bipv6 unicast[- ]routing\b|\bconfigure ipv6\b|\bslaac\b|\beui-?64\b|\bipv6\b.*\bpacket ?tracer\b",
    "packet_tracer_vlans": r"\bswitchport\b|\b(?:configure|make|create) (?:a |two )?vlans?\b|\bshow vlan\b|\bvlans?\b.*\bpacket ?tracer\b",
    "packet_tracer_intervlan": r"\brouter[- ]on[- ]a[- ]stick\b|\binter-?vlan\b|\bsub-?interfaces?\b|\bencapsulation dot1q\b",
    "packet_tracer_nat": r"\bip nat\b|\b(?:static|dynamic) nat\b|\bnat (?:pool|overload)\b|\bport address translation\b|\bwhat(?:'s| is) pat\b|\bnat and pat\b|\bconfigure (?:nat|pat)\b|\bnat\b.*\bpacket ?tracer\b",
    "packet_tracer_faults": r"\bdestination host unreachable\b|\brequest timed out\b",
    "wireshark_start": r"\bwireshark\b|\bpacket capture\b",
    "wireshark_filters": r"\bwireshark\b.*\bfilter\w*|\bfilter\w*\b.*\bwireshark\b|\b(?:display|capture) filters?\b",
    "wireshark_web": r"\bwireshark\b.*\b(?:https?|dns|tls|password)\b|\b(?:https?|dns|tls|password)\b.*\bwireshark\b|\bclient hello\b",
    "wireshark_tcp": r"\bwireshark\b.*\b(?:tcp|handshake|retransmission|rtt)\b|\b(?:tcp|handshake|retransmission|rtt)\b.*\bwireshark\b",
    "wireshark_udp": r"\bwireshark\b.*\budp\b|\budp\b.*\bwireshark\b",
    "wireshark_lan": r"\bwireshark\b.*\b(?:arp|dhcp|ping|icmp)\b|\b(?:arp|dhcp|ping|icmp)\b.*\bwireshark\b",
    "real_routers": r"\breal (?:cisco )?routers?\b|\bconsole cable\b|\bputty\b|\berase startup|\bdce\b",
    "network_commands": r"\b(?:ipconfig|tracert|nslookup|netstat)\b|\bip addr\b|\barp -a\b",
    "troubleshooting": r"\b(?:ping|internet|network|wi-?fi|connection) (?:does ?n.?t|is ?n.?t|does not|is not|not) (?:work\w*|connect\w*)\b|\bno internet\b|\b169\.254\b|\btroubleshoot\w*",
    "lab_setup": r"\bvirtual ?(?:machine|box)\w*|\bseed labs?\b|\bsnapshots?\b",
    "linux_basics": r"\blinux commands?\b|\bunix\b|\busermod\b|\blinux basics\b",
    "linux_permissions": r"\bchmod\b|\bchown\b|\bchgrp\b|\b(?:file|group|user) permissions?\b|\bumask\b|\bsticky bit\b|\bsetfacl\b",
    "firewall_iptables": r"\biptables\b|\bstateful\b|\bconntrack\b",
    "secure_tunnels": r"\bssh tunnel\w*|\bport forwarding\b|\bstunnel\b|\blegacy systems?\b",
    "openssl_modes": r"\berror propagation\b|\b(?:corrupt\w*|broken|damaged) (?:byte|bit|ciphertext)\b|\bpkcs ?#?7\b|\bpadding\b.*\b(?:aes|cbc|block)\b|\b(?:aes|cbc|block)\b.*\bpadding\b",
    "shellshock": r"\bshell ?shock\b|\bcgi\b",
    "honeypot_scapy": r"\bhoneypots?\b|\bscapy\b",
    "tcp_attacks": r"\bsyn[- ]flood\w*|\bsyn cookies?\b|\btcp (?:reset|rst) attack\b|\bsession hijack\w*|\breverse shells?\b",
    "dns_attack": r"\bkaminsky\b|\bcache poison\w*|\bdns (?:cache )?(?:attack|poison)\w*|\btransaction id\b",
    "spoofing_arp_dns": r"\b(?:arp|dns)[- ](?:spoof\w*)|\barp[- ]poison\w*|\bman[- ]in[- ]the[- ]middle\b|\bdnssec\b",
    "xss_lab": r"\bxss\b|\bcross[- ]site scripting\b",
    "authentication_factors": r"\baccess control\b|\bauthentication\b.*\bauthori[sz]ation\b|\bauthori[sz]ation\b.*\bauthentication\b|\bsomething you (?:know|are)\b|\bauthentication factors?\b",
    "password_choice": r"\b(?:good|bad|weak|strong|safe|better) passwords?\b|\bpass ?phrases?\b|\bsocial engineering\b|\bchoose a password\b|\bpassword experiment\b",
    "user_authentication": r"\bpasswords? (?:hash\w*|stor\w*|salt\w*|files?)\b|\bstore\w* passwords?\b|\bpasswords?\b.{0,20}\bstored\b|\bsalt(?:ed|ing|s)?\b|\bdictionary attacks?\b|\bbcrypt\b",
    "password_cracking": r"\b(?:crack|break|guess)\w* (?:a |the |your |my |any )?(?:hashed )?passwords?\b|\bpassword[- ]cracking\b|\bcracking speed\b|\bhow long\b.*\bpasswords?\b|\bjohn the ripper\b",
    "biometrics": r"\bbiometrics?\b|\b(?:fraud|insult) rate\b|\bequal error rate\b|\benrol?lment\b|\bidentification\b.*\bauthentication\b|\bauthentication\b.*\bidentification\b",
    "biometric_examples": r"\biris\b|\bhamming distance\b|\bfinger ?prints?\b|\bhand geometry\b",
    "second_factor": r"\b(?:two|2)[- ]factor\b|\b2fa\b|\bpasskeys?\b|\bsingle sign[- ]?on\b|\bsso\b|\bpassword generators?\b|\bsomething you have\b|\bone[- ]time (?:code|password)s?\b",
    "access_control": r"\baccess matrix\b|\baccess control (?:list|matrix|model)s?\b|\brbac\b|\brole[- ]based\b|\b(?:discretionary|mandatory) access\b|\bbell[- ]?la ?padula\b|\bleast privilege\b|\bcapabilit(?:y|ies)\b.*\baccess\b",
    "attack_surface": r"\battack (?:surface|tree)s?\b",
    "design_principles": r"\bzero trust\b|\bkerckhoffs\b|\bsecurity (?:design )?principles\b",
    "blind_trust": r"\bip spoofing\b|\b(?:off|on)[- ]path\b",
    "diffie_hellman": r"\bdiffie[- ]?hellman\b|\bkey exchange\b",
    "dh_man_in_the_middle": r"\bforward secrecy\b|\bephemeral keys?\b|\bdiffie[- ]?hellman\b.*\bman[- ]in[- ]the[- ]middle\b|\bman[- ]in[- ]the[- ]middle\b.*\bdiffie[- ]?hellman\b",
    "elliptic_curves": r"\belliptic curves?\b|\becc\b|\becdhe?\b|\bel ?gamal\b",
    "digital_signatures": r"\bdigital signatures?\b|\bnon[- ]?repudiation\b",
    "signature_algorithms": r"\b(?:ec)?dsa\b|\bed25519\b",
    "key_distribution": r"\bkey distribution\b|\bkdc\b|\bsession keys?\b|\bmaster keys?\b",
    "certificates_pki": r"\bcertificates?\b|\bcertificate authorit\w*|\bx\.?509\b|\bpki\b",
    "replay_nonces": r"\bnonces?\b|\breplay attacks?\b|\bchallenge[- ](?:and[- ])?response\b",
    "kerberos": r"\bkerberos\b|\btgt\b|\bticket[- ]granting\b",
    "tls_handshake": r"\b(?:what(?:'s| is| are)|explain|how does|how do) (?:tls|ssl|https)\b|\btls\b|\bssl\b|\bhttps\b",
    "tls_record": r"\btls records?\b|\bheartbleed\b|\bhsts\b",
    "ssh_protocol": r"\bssh\b|\bhost keys?\b",
    "web_sessions": r"\bsame[- ]origin\b|\bsession cookies?\b|\bhttponly\b",
    "email_security": r"\bpgp\b|\bs/?mime\b|\be-?mail (?:encryption|security)\b",
    "email_senders": r"\bspf\b|\bdkim\b|\bdmarc\b|\bphishing\b",
    "ipsec_basics": r"\bip ?sec\b|\besp\b",
    "vpn_ike": r"\bvpns?\b|\bikev?2?\b",
    "firewall_types": r"\bfirewalls?\b|\bdmz\b|\bapplication gateways?\b",
    "intrusion_detection": r"\bintrusion\b|\bids\b|\bips and ids\b|\bfalse alarms?\b",
    "malware_ddos": r"\bmalware\b|\bransomware\b|\bbotnets?\b|\bcomputer worms?\b|\btrojans?\b|\bamplification\b",
    "hash_collisions": r"\b(?:md5|sha-?1|hash) collisions?\b|\bis md5\b|\blength extension\b",
    "rsa_lab": r"\brsa\b.*\bpython\b|\bpython\b.*\brsa\b",
    "setuid_programs": r"\bset-?uid\b",
    "buffer_overflow": r"\bbuffer overflows?\b|\bstack overflow\b",
    "lab_addressing": r"\b(?:address(?:ing)?|ip) (?:table|plan|scheme)\b",
    "cisco_shortcuts": r"\b(?:cisco|ios|cli) (?:shortcuts?|abbreviations?|tips?)\b|\bip domain[- ]lookup\b|\bambiguous command\b|\bdo show\b",
    "packet_tracer_stp": r"\bspanning[- ]tree\b|\bstp\b|\bbroadcast storms?\b|\bswitching loops?\b|\bportfast\b|\broot bridge\b",
    "packet_tracer_acl": r"\baccess[- ]?(?:control )?lists?\b.*\b(?:router|cisco|packet tracer|extended|standard)\b|\b(?:extended|standard) (?:acl|access list)\b|\bwildcard masks?\b|\baccess-group\b",
    "wireshark_measure": r"\bwireshark\b.*\b(?:throughput|round trip|rtt|statistics|i/?o graphs?|measure)\b|\b(?:measure|calculate)\b.*\bwireshark\b",
    "gns3_mikrotik": r"\bgns-?3\b|\bmikro ?tik\b|\brouter ?os\b|\bvpcs\b",
    "lab_exam_plan": r"\b(?:lab|practical) (?:exam|final|midterm)\b",
    "stack_frame": r"\bstack (?:frames?|layout)\b|\bframe pointer\b|\breturn address\b|\blittle[- ]endian\b",
    "stack_protections": r"\baslr\b|\bcanar(?:y|ies)\b|\bstack ?guard\b|\bstack smashing\b|\bnx bit\b|\brandomi[sz]e_va_space\b",
    "env_variables": r"\benvironment variables?\b|\bld_(?:preload|library_path)\b|\bprintenv\b",
    "random_keys": r"\bsrand\b|\b(?:dev/)?u?random\b.*\bkeys?\b|\bseed\b.*\b(?:clock|time|key)\b",
    "csrf_lab": r"\b(?:csrf|xsrf)\b|\bcross[- ]site request forger\w*|\bsamesite\b",
    "lab_report": r"\blab reports?\b",
    "race_conditions": r"\brace conditions?\b|\btoctou\b",
    "sql_injection": r"\bsql injections?\b|\bprepared statements?\b",
    "snort_ids": r"\bsnort\b",
    "pki_lab": r"\b(?:own|create|make) (?:a |my |your )?(?:own )?(?:ca|certificate authority)\b|\bself[- ]signed\b",
    "sniffing_spoofing": r"\bsniff\w*|\btcpdump\b|\bpromiscuous\b",
    "icmp_redirect": r"\bicmp redirects?\b",
    "dnssec": r"\bdnssec\b",
    "log4shell": r"\blog4(?:j|shell)\b",
    "port_scanning": r"\bport scan\w*|\bnmap\b",
    "openssl_hash": r"\bopenssl\b.*\b(?:hash|sha\w*|dgst|hmac)\b|\bsha256sum\b|\b(?:hash|checksum) of (?:a|my|the) (?:file|download)\b",
    "openssl_aes": r"\bopenssl\b.*\b(?:aes|enc\w*)\b|\bencrypt (?:a|my|the) file\b|\bpbkdf2\b",
    "openssl_rsa": r"\bopenssl\b.*\b(?:rsa|keys?|sign\w*|certificates?|verify)\b|\bsign (?:a|my|the) file\b",
    "cryptool_practice": r"\bcryptool\w*",
    "gpg_practice": r"\bgpg\b|\bpgp\b|\bgnupg\b",
    "python_crypto": r"\bhashlib\b|\bpython\b.*\b(?:crypt\w*|encrypt\w*|aes|hash\w*|hmac)\b|\b(?:encrypt\w*|aes|hash\w*|hmac)\b.*\bpython\b|\bcompare_digest\b",
    "wifi_security": r"\b(?:wep|wpa[23]?)\b|\b(?:wi-?fi|wireless|wlan)\b.*\b(?:secur\w*|password|safe|encrypt\w*|capture|crack\w*)\b|\bfour[- ]way handshake\b|\bevil twin\b|(?:أمن|حماية|باسورد) (?:ال)?(?:واي ?فاي|شبكة لاسلكية)",
    "network_access_control": r"\b802\.1x\b|\bradius\b(?! of)|\beduroam\b|\bnetwork access control\b|\bwpa[23]?[- ]enterprise\b",
    "pfsense_vpn": r"\bpfsense\b|\bopenvpn\b",
    "security_policy": r"\bsecurity polic(?:y|ies)\b|\bacceptable use\b|\bsans\b.*\b(?:policy|template)\b",
}
_EVERYDAY = {k: re.compile(v, re.I) for k, v in EVERYDAY.items()}


def candidates(text):
    """[(score, topic entry)] of the topics a text is about, the best first. Exercises and topics
    without a lesson are left out."""
    text, found = str(text or ""), {}
    for score, t in course_map.matches(text):
        if score >= 6.4:                               # (a weak match of two common words is no match)
            found[t["id"]] = score
    for topic, pattern in _EVERYDAY.items():
        hits = [len(m[0]) for m in pattern.finditer(text)]
        if hits:
            found[topic] = max(found.get(topic, 0), 12 + min(24, max(hits)))
    out = []
    for topic, score in found.items():
        entry = course_map.by_id(topic)
        if entry and course_guide._plan(topic):        # (None for the course's own exercises)
            out.append((score, entry))
    return sorted(out, key=lambda x: (-x[0], x[1]["order"]))


# "What is QUIC?", "explain bluetooth": a question about something new, not about what was said before
_NEW_THING = re.compile(r"^\W*(?:what(?:'s| is| are| does)|explain|define|describe|tell me about)\s+(?:an?\s+)?(?!(?:it|this|that|these|those|the|them|your|my|an?|one|more|again|why|how|better|simpler|simply|easier|example|step|steps|happens?|wrong|next|"
                        r"in|with|to|me|please|like|last|first|second|third|number|each|every|all|here|there|slide|chapter|question|problem|part|picture)\b)[a-z][\w./+-]+(?:\s+(?:mean|do|work|protocol|attack|network))?\W*$", re.I)


def new_thing(text):
    return _NEW_THING.search(str(text or "")) is not None


def find(text, before=()):
    """The topic a message is about, or None. before: the messages it continues, newest last;
    they are asked only when the message names no topic itself, and no other thing ("What is QUIC?")."""
    for said in [text, *([] if new_thing(text) else reversed(list(before)))]:
        found = candidates(said)
        if found:
            return found[0][1]
    return None


def second(text, first):
    """The other topic of a comparison ("Go-Back-N or selective repeat?"), or None."""
    return next((t for score, t in candidates(text) if t["id"] != first["id"] and score >= 14), None)


@dataclass
class Pack:
    topic: str
    title: str
    text: str
    pictures: list = field(default_factory=list)      # [{"topic", "index", "title", "kind"}], number 1 first
    check: dict = field(default_factory=dict)         # {"question", "answer"}
    best: dict = None                                 # the picture that fits one slide best (slide_tour.py)


def _picture(topic, i, scene):
    """What a section can show: "film", "figure" or None."""
    if guide_films.of(topic, i, scene):
        return "film"
    return "figure" if course_guide._figure(scene) else None


def _says(film):
    return " ".join(b["say"] for s in film["scenes"] for b in s["beats"])


_EMPTY = set("the and for are was you your can how why what when does did this that with from into about show tell give explain please work works mean means example".split())


def _part(scene, words):
    """The text of one section: its steps, its explanation, and what to type."""
    code = "\n```\n" + "\n".join(c[2:] if c[:2] == "| " else c.strip("|") for c in scene.code) + "\n```" if scene.code else ""      # (and what the computer answers)
    return "".join(f"{n}. {step}\n" for n, step in enumerate(scene.steps, 1)) + words + code


def _fits(sections, about):
    """{section: how well it fits the words of a question or a slide}. A word that only one section has counts most."""
    has = {i: {w[:7] for w in re.findall(r"[a-z0-9]{3,}", text.lower())} for i, text in sections.items()}
    asked = {w[:7] for w in re.findall(r"[a-z0-9]{3,}", about.lower()) if w not in _EMPTY}
    count = {w: sum(w in words for words in has.values()) for w in asked}
    return {i: sum(1 / count[w] for w in sorted(asked & words)) for i, words in has.items()}


def pack(entry, most=MOST, first_picture=1, about=""):
    """The lesson of a topic as text for the AI, with the pictures that are ready. When it is longer than `most`, the
    sections that fit the words in `about` (the question, or a slide) stay, and the others are only named."""
    topic, plan = entry["id"], course_guide._plan(entry["id"])
    if plan is None:
        return None
    place = course_map.place(entry) or course_map.chapter_name(entry) if not course_map.from_book(entry["course"], entry["chapter"]) else \
        f"chapter {entry['chapter']}" + (f", textbook section {entry['section']}" if entry.get("section") else "")
    lines = [f'LESSON of the course about "{entry["title"]}" ({place}):']
    pictures, shown = [], []
    said = {i: words for i, s in enumerate(plan.scenes) if s is not course_guide._summary(plan) and (words := course_guide.readable(course_guide._clean(s.narration)))}
    parts = {i: _part(plan.scenes[i], words) for i, words in said.items()}
    fits = _fits({i: plan.scenes[i].title + " " + part for i, part in parts.items()}, about)
    keep, size = set(), 0
    for i in sorted(parts, key=lambda i: (-fits[i], i)):
        if size + len(parts[i]) <= most or not keep:
            keep.add(i)
            size += len(parts[i])
    kinds = {i: k for i in keep if (k := _picture(topic, i, plan.scenes[i]))}
    best = sorted(kinds, key=lambda i: (kinds[i] != "film", -fits[i], i))[:6]       # animations before figures, six at most
    for i in sorted(keep):
        s, mark, kind = plan.scenes[i], "", kinds.get(i)
        if i in best:
            number = first_picture + len(pictures)
            pictures.append({"topic": topic, "index": i, "title": s.title, "kind": kind})
            film = guide_films.of(topic, i, s) if kind == "film" else None
            shown.append(f"[[picture {number}]] {'an animation' if film else 'a figure'}: {s.title}." + (f" It shows: {_says(film)[:330]}" if film else ""))
            mark = f" (its picture: [[picture {number}]])"
        slides = [x for x in map(course_guide._slide, s.slides) if x]
        where = f" [chapter {slides[0]['chapter']}, slide {slides[0]['slide']}]" if slides else ""
        lines.append(f"## {s.title}{where}{mark}\n{parts[i]}")
    if len(keep) < len(parts):
        lines.append("(Not sent, because the lesson is long: " + "; ".join(plan.scenes[i].title for i in sorted(set(parts) - keep)) + ".)")
    live = lesson_player.written(topic)
    wrong = [f"{q['q']} Not: {w[0]}. {w[1]}" for q in practice.bank().get(topic, [])[:2] for w in q["wrong"][:2]]
    if live:
        wrong.insert(0, live["mistake"])
    if wrong:
        lines.append("Typical mistakes of students:\n" + "\n".join(f"- {w}" for w in wrong[:4]))
    if shown:
        lines.append("Pictures that are ready (write the marker where it helps):\n" + "\n".join(shown))
    q = {"question": live["check"]["question"], "answer": live["check"]["answer"]} if live else \
        {"question": plan.pause_question.question, "answer": plan.pause_question.answer} if plan.pause_question else {}
    if q:
        lines.append(f"A good check question: {q['question']} (Its answer, never to be shown: {q['answer']})")
    return Pack(topic, entry["title"], "\n\n".join(lines), pictures, q)


def for_question(question, before=(), compare=False, most=MOST):
    """The pack of a message: one lesson, or two for a comparison. None when no topic fits."""
    entry = find(question, before)
    if entry is None:
        return None
    first = pack(entry, most, about=question)
    other = second(question, entry) if compare else None
    if other:
        more = pack(other, MOST_SECOND, len(first.pictures) + 1, question)
        first.text += "\n\n" + more.text
        first.pictures += more.pictures
    return first


_MARK = re.compile(r"[ \t]*\[\[\s*picture\s*(\d+)\s*\]\][ \t]*", re.I)


def place(text, found, kind="", most=2):
    """(text, pictures): the markers of the answer renumbered from 1, each alone on its line, at most
    `most`; markers of pictures that do not exist go. When the AI placed none in an explanation of how
    something works, the first animation of the lesson goes after the first part. kind "draw": the student
    has asked for a drawing and no tool made one, so a ready picture of the lesson stands there."""
    pictures = found.pictures if found else []
    used = []

    def swap(m):
        k = int(m[1])
        if not 1 <= k <= len(pictures) or pictures[k - 1] in used or len(used) >= most:
            return " "
        used.append(pictures[k - 1])
        return f"\n\n[[picture {len(used)}]]\n\n"
    text = _MARK.sub(swap, text)
    if not used and (kind == "draw" or kind in ("how", "what", "more") and len(text) > 350):
        film = next((p for p in pictures if p["kind"] == "film"), pictures[0] if pictures and kind == "draw" else None)
        if film:
            at = _after_first_part(text)
            text = f"{text[:at].rstrip()}\n\n[[picture 1]]\n\n{text[at:].lstrip()}".rstrip()
            used.append(film)
    return re.sub(r"\n{3,}", "\n\n", text).strip(), used


_FILM = re.compile(r"[ \t]*\[\[\s*animation\s*(\d+)\s*\]\][ \t]*", re.I)


def place_films(text, pictures, films, best=None):
    """(text, pictures) with the animations that a tool made in this answer at their markers. One without a marker goes after
    the first part. best: the lesson's picture for a slide, when the answer has no picture at all."""
    pictures, used = list(pictures), set()

    def swap(m):
        k = int(m[1]) - 1
        if not 0 <= k < len(films) or k in used:
            return " "
        used.add(k)
        pictures.append({"film": films[k], "title": films[k]["scenes"][0]["title"]})
        return f"\n\n[[picture {len(pictures)}]]\n\n"
    text = _FILM.sub(swap, text)
    left = [{"film": f, "title": f["scenes"][0]["title"]} for k, f in enumerate(films) if k not in used]
    if not pictures and not left and best and len(text) > 250:
        left = [best]
    for p in left:
        pictures.append(p)
        example = re.search(r"^\W*\*\*Example\b", text, re.M | re.I) if p is best else None      # (a slide: the picture, then the example)
        at = example.start() if example else _after_first_part(text)
        text = f"{text[:at].rstrip()}\n\n[[picture {len(pictures)}]]\n\n{text[at:].lstrip()}".rstrip()
    return re.sub(r"\n{3,}", "\n\n", text).strip(), pictures


def _after_first_part(text):
    """Where the second part of an answer begins: after the first list, else after the second paragraph."""
    blocks = [m.end() for m in re.finditer(r"\n\s*\n", text)] + [len(text)]
    lists = [i for i, end in enumerate(blocks) if re.search(r"^\s*(?:[-*]|\d+[.)])\s", text[(blocks[i - 1] if i else 0):end], re.M)]
    if lists:
        i = lists[0]
        while i + 1 in lists:
            i += 1
        return blocks[i]
    return blocks[min(1, len(blocks) - 1)]
