"""What to read first: the way from a chapter of the book to a lab. The course guide shows it at the top of a topic
("Read this first"), and the other way round at its end ("You need this for").

A topic only names what a student would really miss, three at most.
"""
import courses

FIRST = {
    # the bridge: Network Security needs the cryptography course and the networks course
    "attack_surface": ["cia_triad", "security_attacks"],
    "blind_trust": ["mac_and_arp", "dns", "tcp_segments"],
    "diffie_hellman": ["discrete_logarithms", "public_key_principles"],
    "dh_man_in_the_middle": ["diffie_hellman"],
    "elliptic_curves": ["diffie_hellman"],
    "digital_signatures": ["rsa", "hash_uses", "mac_basics"],
    "signature_algorithms": ["digital_signatures", "diffie_hellman"],
    "key_distribution": ["symmetric_cipher_model"],
    "certificates_pki": ["digital_signatures"],
    "replay_nonces": ["mac_basics", "second_factor"],
    "kerberos": ["key_distribution", "replay_nonces"],
    "tls_handshake": ["dh_man_in_the_middle", "certificates_pki", "authenticated_encryption"],
    "tls_record": ["tls_handshake"],
    "ssh_protocol": ["diffie_hellman", "digital_signatures"],
    "web_sessions": ["http_overview", "cookies"],
    "email_security": ["digital_signatures", "email"],
    "email_senders": ["email", "dns", "digital_signatures"],
    "ipsec_basics": ["ipv4_datagram", "authenticated_encryption"],
    "vpn_ike": ["ipsec_basics", "diffie_hellman"],
    "firewall_types": ["tcp_3_way_handshake", "multiplexing"],
    "intrusion_detection": ["firewall_types"],
    "malware_ddos": ["networks_under_attack", "blind_trust"],
    "hash_attacks": ["hash_requirements"],
    "sha512_blocks": ["hash_structure"],
    "sha512_round": ["sha512_blocks"],
    "hmac": ["hash_structure"],
    "user_authentication": ["hash_functions"],
    "password_cracking": ["user_authentication"],
    "second_factor": ["authentication_factors", "hash_functions"],
    "access_control": ["authentication_factors"],
    # the networks lab
    "lab_addressing": ["ip_subnetting", "packet_tracer_start"],
    "cisco_shortcuts": ["packet_tracer_start"],
    "packet_tracer_stp": ["switches", "packet_tracer_vlans"],
    "packet_tracer_acl": ["packet_tracer_router", "ip_subnetting"],
    "wireshark_measure": ["wireshark_tcp", "wireshark_filters"],
    "gns3_mikrotik": ["packet_tracer_router"],
    "lab_exam_plan": ["lab_addressing", "troubleshooting"],
    # the information security lab
    "linux_permissions": ["linux_basics", "access_control"],
    "openssl_modes": ["ecb_cbc", "cfb_ofb", "ctr_mode"],
    "random_keys": ["openssl_modes"],
    "hash_collisions": ["hash_attacks", "digital_signatures", "hmac"],
    "rsa_lab": ["rsa", "extended_euclid_inverse"],
    "setuid_programs": ["linux_permissions", "env_variables"],
    "env_variables": ["linux_basics"],
    "buffer_overflow": ["setuid_programs"],
    "stack_frame": ["buffer_overflow"],
    "stack_protections": ["buffer_overflow", "stack_frame"],
    "race_conditions": ["setuid_programs"],
    "sql_injection": ["http_messages"],
    "xss_lab": ["web_sessions", "cookies"],
    "csrf_lab": ["cookies", "xss_lab"],
    "shellshock": ["setuid_programs", "http_messages"],
    # the network security lab
    "firewall_iptables": ["firewall_types", "tcp_3_way_handshake"],
    "snort_ids": ["intrusion_detection", "tcp_segments"],
    "pki_lab": ["certificates_pki", "digital_signatures"],
    "sniffing_spoofing": ["blind_trust", "wireshark_start"],
    "spoofing_arp_dns": ["blind_trust", "mac_and_arp", "dns"],
    "icmp_redirect": ["icmp", "blind_trust"],
    "tcp_attacks": ["tcp_3_way_handshake", "blind_trust"],
    "dns_attack": ["dns", "spoofing_arp_dns"],
    "dnssec": ["dns_attack", "digital_signatures"],
    "log4shell": ["shellshock", "sql_injection"],
    "port_scanning": ["tcp_3_way_handshake", "firewall_types"],
    "honeypot_scapy": ["port_scanning", "intrusion_detection"],
    "secure_tunnels": ["ssh_protocol", "tls_handshake"],
    # the crypto tools
    "openssl_hash": ["hash_functions", "hmac"],
    "openssl_aes": ["aes_structure", "ecb_cbc"],
    "openssl_rsa": ["rsa", "digital_signatures", "certificates_pki"],
    "gpg_practice": ["email_security", "digital_signatures"],
    # the networks lab
    "packet_tracer_simulation": ["packet_tracer_start", "mac_and_arp"],
    "packet_tracer_bgp": ["packet_tracer_dynamic", "bgp"],
    "real_routers": ["packet_tracer_static", "packet_tracer_dynamic"],
    "wireshark_udp": ["udp", "wireshark_filters"],
    "packet_tracer_static": ["packet_tracer_router", "longest_prefix_matching"],
    "packet_tracer_dynamic": ["packet_tracer_static", "rip_ospf"],
    "packet_tracer_dhcp_ftp": ["dhcp"],
    "packet_tracer_ipv6": ["ipv6"],
    "packet_tracer_vlans": ["vlans", "switches"],
    "packet_tracer_intervlan": ["packet_tracer_vlans", "routing_to_another_subnet"],
    "packet_tracer_nat": ["nat"],
    "wireshark_tcp": ["tcp_3_way_handshake", "tcp_segments"],
    "wireshark_web": ["dns", "http_messages"],
    "wireshark_lan": ["mac_and_arp", "dhcp"],
    "wifi_security": ["replay_nonces", "hash_uses"],
    "network_access_control": ["wifi_security", "certificates_pki"],
    "pfsense_vpn": ["vpn_ike", "certificates_pki", "firewall_iptables"],
    **courses.first(),
}


def first(topic):
    return FIRST.get(topic, [])


def leads_to(topic):
    """The topics that need this one, four at most."""
    return [t for t, needs in FIRST.items() if topic in needs][:4]
