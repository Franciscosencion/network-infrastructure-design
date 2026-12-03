"""Small IP address filters used by the templates and checks.

They only use the Python standard library, so nothing extra needs
to be installed on the Ansible control node.
"""

import ipaddress


def nth_host(subnet, n):
    """Return host n of a subnet with its prefix length.
    nth_host('10.64.16.0/23', 1) -> '10.64.16.1/23'"""
    net = ipaddress.ip_network(subnet, strict=True)
    return f"{net.network_address + int(n)}/{net.prefixlen}"


def nth_address(subnet, n):
    """Return host n of a subnet without the prefix length.
    nth_address('10.64.16.0/23', 1) -> '10.64.16.1'"""
    net = ipaddress.ip_network(subnet, strict=True)
    return str(net.network_address + int(n))


def subnet_within(subnet, block):
    """True if subnet sits inside block."""
    return ipaddress.ip_network(subnet).subnet_of(ipaddress.ip_network(block))


def subnets_overlap(subnets):
    """True if any two subnets in the list overlap."""
    nets = [ipaddress.ip_network(s) for s in subnets]
    for i, a in enumerate(nets):
        for b in nets[i + 1:]:
            if a.overlaps(b):
                return True
    return False


class FilterModule(object):
    def filters(self):
        return {
            "nth_host": nth_host,
            "nth_address": nth_address,
            "subnet_within": subnet_within,
            "subnets_overlap": subnets_overlap,
        }
