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


def _whole(n, what):
    if int(n) != n or int(n) < 0:
        raise AnsibleFilterError(f"{what} must be a whole number of 0 or more, got {n}")
    return int(n)


def nth_address(subnet, n):
    """nth_address('10.32.0.0/24', 101) -> '10.32.0.101'
    Refuses the network and broadcast addresses and anything outside the subnet."""
    net = _network(subnet)
    n = _whole(n, "Host number")
    if not 1 <= n <= net.num_addresses - 2:
        raise AnsibleFilterError(
            f"Host {n} is not a usable address in {net} (usable 1 to {net.num_addresses - 2})")
    return str(net.network_address + n)


def p2p_link(pool, index):
    """The /31 number `index` of a pool, as [first address, second address].
    p2p_link('10.32.1.0/24', 1) -> ['10.32.1.2/31', '10.32.1.3/31']
    The spine takes the first address and the leaf the second."""
    net = _network(pool)
    index = _whole(index, "Link number")
    if net.prefixlen > 31 or (index + 1) * 2 > net.num_addresses:
        raise AnsibleFilterError(f"Link {index} does not fit in {net}")
    first = net.network_address + 2 * index
    return [f"{first}/31", f"{first + 1}/31"]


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


def subnet_size(subnet):
    """Number of addresses in a subnet."""
    return _network(subnet).num_addresses


class FilterModule(object):
    def filters(self):
        return {
            "nth_address": nth_address,
            "p2p_link": p2p_link,
            "subnet_within": subnet_within,
            "subnets_overlap": subnets_overlap,
            "address_in": address_in,
            "subnet_size": subnet_size,
        }
