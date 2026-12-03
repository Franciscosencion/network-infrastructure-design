"""Small IPv4 address filters used by the templates and checks.

They only use the Python standard library, so nothing extra needs
to be installed on the Ansible control node.
"""

import ipaddress

from ansible.errors import AnsibleFilterError


def _network(subnet):
    try:
        net = ipaddress.ip_network(str(subnet), strict=True)
    except ValueError as err:
        raise AnsibleFilterError(f"'{subnet}' is not a valid subnet: {err}")
    if net.version != 4:
        raise AnsibleFilterError(f"'{subnet}' is not IPv4; this example only handles IPv4 subnets")
    return net


def _usable_host(subnet, n):
    """Host number n of a subnet, refusing the network and broadcast addresses
    and anything outside the subnet."""
    net = _network(subnet)
    if int(n) != n:
        raise AnsibleFilterError(f"Host number must be a whole number, got {n}")
    n = int(n)
    if not 1 <= n <= net.num_addresses - 2:
        raise AnsibleFilterError(
            f"Host {n} is not a usable address in {net} (usable 1 to {net.num_addresses - 2})")
    return net, net.network_address + n


def nth_host(subnet, n):
    """nth_host('10.64.16.0/23', 1) -> '10.64.16.1/23'"""
    net, addr = _usable_host(subnet, n)
    return f"{addr}/{net.prefixlen}"


def nth_address(subnet, n):
    """nth_address('10.64.16.0/23', 1) -> '10.64.16.1'"""
    return str(_usable_host(subnet, n)[1])


def subnet_within(subnet, block):
    """True if subnet sits inside block."""
    return _network(subnet).subnet_of(_network(block))


def subnets_overlap(subnets):
    """True if any two subnets in the list overlap."""
    nets = [_network(s) for s in subnets]
    for i, a in enumerate(nets):
        for b in nets[i + 1:]:
            if a.overlaps(b):
                return True
    return False


def address_in(address, subnet):
    """True if an address, with or without prefix length, sits inside subnet."""
    try:
        addr = ipaddress.ip_interface(str(address)).ip
    except ValueError as err:
        raise AnsibleFilterError(f"'{address}' is not a valid address: {err}")
    return addr in _network(subnet)


class FilterModule(object):
    def filters(self):
        return {
            "nth_host": nth_host,
            "nth_address": nth_address,
            "subnet_within": subnet_within,
            "subnets_overlap": subnets_overlap,
            "address_in": address_in,
        }
