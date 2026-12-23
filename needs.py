"""What to read first: the way from a chapter of the book to a lab. The course guide shows it at the top of a topic
("Read this first"), and the other way round at its end ("You need this for").

A topic only names what a student would really miss, three at most.
"""
import courses

FIRST = {
    # cryptography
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
    "network_cables": ["packet_tracer_start"],
    "switch_ports": ["switches", "mac_and_arp"],
    "lab_ip_addresses": ["ip_subnetting"],
    "router_inside": ["packet_tracer_start"],
    "routing_table": ["packet_tracer_router", "longest_prefix_matching"],
    "static_route_kinds": ["packet_tracer_static", "routing_table"],
    "rip_details": ["packet_tracer_dynamic", "distance_vector"],
    "ospf_details": ["packet_tracer_dynamic", "dijkstra"],
    "dhcp_details": ["packet_tracer_dhcp_ftp"],
    "ftp_rights": ["packet_tracer_dhcp_ftp"],
    "trunk_rules": ["packet_tracer_vlans"],
    "nat_names": ["packet_tracer_nat"],
    "nat_lab": ["nat_names", "acl_wildcards", "static_route_kinds"],
    "acl_wildcards": ["packet_tracer_acl", "lab_ip_addresses"],
    "acl_standard": ["acl_wildcards"],
    "ipv6_kinds": ["ipv6"],
    "ipv6_ospf": ["packet_tracer_ipv6", "ospf_details"],
    "packet_tracer_acl": ["packet_tracer_router", "ip_subnetting"],
    "wireshark_measure": ["wireshark_tcp", "wireshark_filters"],
    "gns3_mikrotik": ["packet_tracer_router"],
    "lab_exam_plan": ["lab_addressing", "troubleshooting"],
    # the information security lab
    "linux_permissions": ["linux_basics", "access_control"],
    "openssl_modes": ["ecb_cbc", "cfb_ofb", "ctr_mode"],
    "random_keys": ["openssl_modes"],
    "hash_collisions": ["hash_attacks", "hmac"],
    "rsa_lab": ["rsa", "extended_euclid_inverse"],
    "setuid_programs": ["linux_permissions", "env_variables"],
    "env_variables": ["linux_basics"],
    "buffer_overflow": ["setuid_programs"],
    "stack_frame": ["buffer_overflow"],
    "stack_protections": ["buffer_overflow", "stack_frame"],
    "race_conditions": ["setuid_programs"],
    "sql_injection": ["http_messages"],
    "xss_lab": ["cookies"],
    "csrf_lab": ["cookies", "xss_lab"],
    "shellshock": ["setuid_programs", "http_messages"],
    # the crypto tools
    "openssl_hash": ["hash_functions", "hmac"],
    "openssl_aes": ["aes_structure", "ecb_cbc"],
    "openssl_rsa": ["rsa"],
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
    **courses.first(),
}


def first(topic):
    return FIRST.get(topic, [])


def leads_to(topic):
    """The topics that need this one, four at most."""
    return [t for t, needs in FIRST.items() if topic in needs][:4]
