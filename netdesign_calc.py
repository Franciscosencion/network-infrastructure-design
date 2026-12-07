#!/usr/bin/env python3
"""
netdesign_calc.py - Calculations used in the article
"Data Center Network Design: Design Method, Principles, Naming and Automation".

Author: Francisco Sencion
Requires: Python 3.8 or later, standard library only.

Every result is a theoretical calculation based on the values you enter.
Units are decimal (1 Gbps = 10^9 bit/s) and capacity is per direction.

Run with no arguments to reproduce every example from the article:

    python3 netdesign_calc.py

Or run one calculation with your own numbers, for example:

    python3 netdesign_calc.py oversub --server-ports 48 --server-speed 100 --uplinks 8 --uplink-speed 400
    python3 netdesign_calc.py failure --server-ports 48 --server-speed 100 --uplinks 8 --uplink-speed 400 --failed 2
    python3 netdesign_calc.py twotier --spine-ports 128 --reserved-leaves 4 --servers-per-pair 48 --uplinks 8 --uplink-speed 400
    python3 netdesign_calc.py ecmp --paths 8 --flows 2 3 4 8
    python3 netdesign_calc.py availability --path 0.999 --shared 0.9995
    python3 netdesign_calc.py utilization --demand 960 --capacity 3200
    python3 netdesign_calc.py mtu --server-mtu 9000

Use --help after any command to see its options.
"""

import argparse
from decimal import Decimal, ROUND_HALF_UP
from math import floor, isfinite

# Downtime uses a 365.25-day year (525,960 minutes).
MINUTES_PER_YEAR = 365.25 * 24 * 60


# ---------------------------------------------------------------------------
# Input checks
# ---------------------------------------------------------------------------

def _positive(name, value):
    if not isfinite(value) or value <= 0:
        raise ValueError(f"{name} must be greater than zero, got {value}")


def _non_negative(name, value):
    if not isfinite(value) or value < 0:
        raise ValueError(f"{name} cannot be negative, got {value}")


def _count(name, value, minimum=0):
    if int(value) != value or value < minimum:
        raise ValueError(f"{name} must be a whole number of at least {minimum}, got {value}")


def _probability(name, value):
    if not isfinite(value) or not 0 <= value <= 1:
        raise ValueError(f"{name} must be between 0 and 1, got {value}")


# ---------------------------------------------------------------------------
# Equations from Section 4 of the article
# ---------------------------------------------------------------------------

def oversubscription(n_s, b_s, n_u, b_u):
    """Equation (1): R = (n_s * b_s) / (n_u * b_u)."""
    _count("Server-facing ports", n_s)
    _positive("Server port speed", b_s)
    _count("Uplinks", n_u, minimum=1)
    _positive("Uplink speed", b_u)
    return (n_s * b_s) / (n_u * b_u)


def utilization(demand, capacity):
    """Equation (2): expected offered load relative to capacity, D / C.
    A value above 1.0 means more traffic is offered than the capacity can carry."""
    _non_negative("Demand", demand)
    _positive("Capacity", capacity)
    return demand / capacity


def oversubscription_after_failure(n_s, b_s, n_u, b_u, f):
    """Equation (3): R_f = (n_s * b_s) / ((n_u - f) * b_u), for 0 <= f < n_u.
    Returns None when every uplink has failed (f = n_u): the leaf is isolated."""
    oversubscription(n_s, b_s, n_u, b_u)
    _count("Failed uplinks", f)
    if f > n_u:
        raise ValueError(f"Failed uplinks ({f}) cannot be more than uplinks ({n_u})")
    if f == n_u:
        return None
    return (n_s * b_s) / ((n_u - f) * b_u)


def max_servers_two_tier(p_s, l_x, s):
    """Equations (4) and (5): N_leaf <= P_s and
    N_servers,max = floor((P_s - L_x) / 2) * s, for dual-homed servers,
    one link from each leaf to each spine. A port-count bound only."""
    _count("Spine ports", p_s, minimum=1)
    _count("Reserved leaves", l_x)
    _count("Servers per leaf pair", s)
    if l_x > p_s:
        raise ValueError(f"Reserved leaves ({l_x}) cannot be more than spine ports ({p_s})")
    pairs = floor((p_s - l_x) / 2)
    return pairs, pairs * s


def bisection(n_leaves, n_u, b_u):
    """Equation (6): B = (N / 2) * n_u * b_u, for an even number of identical leaves.
    An odd count is rounded down to the largest even number of leaves."""
    _count("Leaves", n_leaves)
    _count("Uplinks", n_u, minimum=1)
    _positive("Uplink speed", b_u)
    return (n_leaves // 2) * n_u * b_u


def ecmp_collision(k, m):
    """Equation (7): probability that at least two of m flows land on the same
    one of k paths, with each flow placed on a path uniformly and independently.
    Defined for 0 <= m <= k; the result is 1 when m > k."""
    _count("Paths", k, minimum=1)
    _count("Flows", m)
    if m > k:
        return 1.0
    no_collision = 1.0
    for i in range(m):
        no_collision *= (k - i) / k
    return 1 - no_collision


def ecmp_expected_paths(k, m):
    """Equation (8): expected paths with no flow (E_0), with exactly one flow (E_1),
    and with two or more flows (k - E_0 - E_1)."""
    _count("Paths", k, minimum=1)
    _count("Flows", m)
    if m == 0:
        return float(k), 0.0, 0.0
    e0 = k * (1 - 1 / k) ** m
    e1 = m * (1 - 1 / k) ** (m - 1)
    return e0, e1, k - e0 - e1


def availability_parallel(a):
    """Equation (9): A = 1 - (1 - a)^2, two paths that fail independently."""
    _probability("Path availability", a)
    return 1 - (1 - a) ** 2


def availability_shared(a, a_c):
    """Equation (10): A = a_c * [1 - (1 - a)^2].
    a is the availability of the part of each path that is not shared,
    a_c the availability of the shared component."""
    _probability("Shared component availability", a_c)
    return a_c * availability_parallel(a)


def downtime_minutes(a):
    _probability("Availability", a)
    return (1 - a) * MINUTES_PER_YEAR


def vxlan_underlay_mtu(inner_ip_mtu, inner_vlan_tags=0):
    """Minimum underlay IP MTU for VXLAN: inner IP packet + inner Ethernet header (14)
    + 4 per inner VLAN tag kept + VXLAN (8) + UDP (8) + outer IPv4 (20) or IPv6 (40)."""
    _count("Inner IP MTU", inner_ip_mtu, minimum=1)
    _count("Inner VLAN tags", inner_vlan_tags)
    base = inner_ip_mtu + 14 + 4 * inner_vlan_tags + 8 + 8
    return base + 20, base + 40


# ---------------------------------------------------------------------------
# Output
# ---------------------------------------------------------------------------

def r2(x):
    """Round half up to two decimals, so 6.125 shows as 6.13."""
    return Decimal(str(x)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def ratio(r):
    return "isolated" if r is None else f"{r:.2f}:1"


def gbps(x):
    return f"{x:,.0f}" if x == int(x) else f"{x:,.3f}".rstrip("0")


def run_oversub(a):
    r = oversubscription(a.server_ports, a.server_speed, a.uplinks, a.uplink_speed)
    print("Oversubscription, Equation (1)")
    print(f"  Server-facing capacity : {gbps(a.server_ports * a.server_speed)} Gbps")
    print(f"  Uplink capacity        : {gbps(a.uplinks * a.uplink_speed)} Gbps")
    print(f"  Oversubscription       : {ratio(r)}")
    print("  Port capacity only. Whether a link congests depends on the traffic.")
    print()


def run_failure(a):
    if a.failed > a.uplinks:
        raise ValueError(f"--failed ({a.failed}) cannot be more than --uplinks ({a.uplinks})")
    print("Oversubscription after failures, Equation (3)")
    print(f"  {'Failed':>6}  {'Uplink capacity':>16}  {'Ratio':>8}  {'Capacity lost':>13}")
    for f in range(0, a.failed + 1):
        r = oversubscription_after_failure(a.server_ports, a.server_speed, a.uplinks, a.uplink_speed, f)
        cap = (a.uplinks - f) * a.uplink_speed
        lost = f / a.uplinks * 100
        print(f"  {f:>6}  {gbps(cap):>11} Gbps  {ratio(r):>8}  {lost:>12.1f}%")
    print("  Port capacity only. Uneven hashing can still congest a surviving uplink.")
    print()


def run_twotier(a):
    pairs, servers = max_servers_two_tier(a.spine_ports, a.reserved_leaves, a.servers_per_pair)
    leaves = pairs * 2
    print("Two-tier fabric limits, Equations (4), (5) and (6)")
    print(f"  Maximum leaves (spine ports)  : {a.spine_ports}")
    print(f"  Leaves kept for border/service: {a.reserved_leaves}")
    print(f"  Maximum leaf pairs            : {pairs}")
    print(f"  Maximum dual-homed servers    : {servers:,}")
    b = bisection(leaves, a.uplinks, a.uplink_speed)
    print(f"  Spines (one per leaf uplink)  : {a.uplinks}")
    print(f"  Bisection, {leaves} compute leaves: {b / 1000:,.1f} Tbps per direction")
    print("  Port-count bound only. Valid if every leaf has the same uplinks, connects once")
    print("  to each spine, and all fabric links run at the same speed.")
    print()


def run_ecmp(a):
    k = a.paths
    print(f"Large flows placed on {k} paths, Equations (7) and (8)")
    print(f"  {'Flows':>5}  {'P(two share)':>12}  {'No flow':>8}  {'One flow':>9}  {'Two or more':>11}")
    for m in a.flows:
        p = ecmp_collision(k, m)
        e0, e1, e2 = ecmp_expected_paths(k, m)
        print(f"  {m:>5}  {p:>12.3f}  {r2(e0):>8}  {r2(e1):>9}  {r2(e2):>11}")
    print("  Assumes each flow picks a path uniformly and independently. Values are averages,")
    print("  rounded separately, so a row may not add up exactly to the number of paths.")
    print()


def run_availability(a):
    single = a.path
    indep = availability_parallel(a.path)
    shared = availability_shared(a.path, a.shared)
    print("Availability, Equations (9) and (10)")
    print(f"  One path                        : {single:.6f}  ({downtime_minutes(single):,.1f} min/year)")
    print(f"  Two independent paths           : {indep:.6f}  ({downtime_minutes(indep):,.1f} min/year)")
    print(f"  Two paths, shared component {a.shared}: {shared:.6f}  ({downtime_minutes(shared):,.1f} min/year)")
    print("  Illustrative values, 365.25-day year. Only for components that fail independently.")
    print()


def run_utilization(a):
    rho = utilization(a.demand, a.capacity)
    print("Utilization, Equation (2)")
    print(f"  Expected load {gbps(a.demand)} Gbps on {gbps(a.capacity)} Gbps = {rho * 100:.1f}%")
    if rho > 1:
        print("  More traffic is offered than the capacity can carry: expect queuing and loss.")
    print()


def run_mtu(a):
    v4, v6 = vxlan_underlay_mtu(a.server_mtu, a.inner_vlan_tags)
    print("VXLAN underlay MTU, Section 4.7")
    print(f"  Inner IP MTU {a.server_mtu} bytes, {a.inner_vlan_tags} inner VLAN tag(s)")
    print(f"  Underlay IP MTU at least {v4} (IPv4 outer) or {v6} (IPv6 outer)")
    print()


def run_all(_):
    """Reproduce every example from the article."""
    leaf = dict(server_ports=48, server_speed=100, uplinks=8, uplink_speed=400)
    run_oversub(argparse.Namespace(**leaf))
    run_utilization(argparse.Namespace(demand=960, capacity=3200))
    run_utilization(argparse.Namespace(demand=960, capacity=2800))
    run_failure(argparse.Namespace(**leaf, failed=2))
    run_twotier(argparse.Namespace(spine_ports=128, reserved_leaves=4, servers_per_pair=48,
                                   uplinks=8, uplink_speed=400))
    run_ecmp(argparse.Namespace(paths=8, flows=[2, 3, 4, 8]))
    run_availability(argparse.Namespace(path=0.999, shared=0.9995))
    run_mtu(argparse.Namespace(server_mtu=9000, inner_vlan_tags=0))


# ---------------------------------------------------------------------------
# Command line
# ---------------------------------------------------------------------------

def leaf_args(p):
    p.add_argument("--server-ports", type=int, default=48, help="server-facing ports in use (default 48)")
    p.add_argument("--server-speed", type=float, default=100, help="server port speed in Gbps (default 100)")
    p.add_argument("--uplinks", type=int, default=8, help="number of uplinks (default 8)")
    p.add_argument("--uplink-speed", type=float, default=400, help="uplink speed in Gbps (default 400)")


def main():
    parser = argparse.ArgumentParser(
        description="Network design calculations from the article. "
                    "Run with no command to reproduce the article examples.")
    sub = parser.add_subparsers(dest="command")

    p = sub.add_parser("oversub", help="oversubscription ratio, Equation (1)")
    leaf_args(p)
    p.set_defaults(func=run_oversub)

    p = sub.add_parser("failure", help="ratio after uplink or spine failures, Equation (3)")
    leaf_args(p)
    p.add_argument("--failed", type=int, default=2, help="show results up to this many failures (default 2)")
    p.set_defaults(func=run_failure)

    p = sub.add_parser("twotier", help="two-tier fabric limits, Equations (4) to (6)")
    p.add_argument("--spine-ports", type=int, default=128, help="spine ports at fabric link speed (default 128)")
    p.add_argument("--reserved-leaves", type=int, default=4, help="leaves for border and services (default 4)")
    p.add_argument("--servers-per-pair", type=int, default=48, help="dual-homed servers per leaf pair (default 48)")
    p.add_argument("--uplinks", type=int, default=8, help="uplinks per leaf, used for bisection (default 8)")
    p.add_argument("--uplink-speed", type=float, default=400, help="uplink speed in Gbps (default 400)")
    p.set_defaults(func=run_twotier)

    p = sub.add_parser("ecmp", help="large flows on equal-cost paths, Equations (7) and (8)")
    p.add_argument("--paths", type=int, default=8, help="number of equal-cost paths (default 8)")
    p.add_argument("--flows", type=int, nargs="+", default=[2, 3, 4, 8], help="flow counts to test (default 2 3 4 8)")
    p.set_defaults(func=run_ecmp)

    p = sub.add_parser("availability", help="parallel paths and shared risk, Equations (9) and (10)")
    p.add_argument("--path", type=float, default=0.999, help="availability of one path (default 0.999)")
    p.add_argument("--shared", type=float, default=0.9995, help="availability of the shared component (default 0.9995)")
    p.set_defaults(func=run_availability)

    p = sub.add_parser("utilization", help="demand compared with capacity, Equation (2)")
    p.add_argument("--demand", type=float, required=True, help="expected traffic in Gbps")
    p.add_argument("--capacity", type=float, required=True, help="capacity in Gbps")
    p.set_defaults(func=run_utilization)

    p = sub.add_parser("mtu", help="minimum underlay IP MTU for VXLAN")
    p.add_argument("--server-mtu", type=int, default=9000, help="inner IP MTU in bytes (default 9000)")
    p.add_argument("--inner-vlan-tags", type=int, default=0, help="inner VLAN tags kept in the frame (default 0)")
    p.set_defaults(func=run_mtu)

    args = parser.parse_args()
    try:
        if args.command is None:
            run_all(args)
        else:
            args.func(args)
    except ValueError as err:
        parser.error(str(err))


if __name__ == "__main__":
    main()
