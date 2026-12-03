#!/usr/bin/env python3
"""
netdesign_calc.py - Calculations used in the series
"Network Infrastructure Design for Enterprise and Data Center Environments", Part 1.

Author: Francisco Sencion
Requires: Python 3.8 or later, standard library only.

Every result is a theoretical calculation based on the values you enter.
Units are decimal (1 Gbps = 10^9 bit/s) and capacity is per direction.

Run with no arguments to reproduce every example from Part 1:

    python3 netdesign_calc.py

Or run one calculation with your own numbers, for example:

    python3 netdesign_calc.py oversub --server-ports 48 --server-speed 100 --uplinks 8 --uplink-speed 400
    python3 netdesign_calc.py failure --server-ports 48 --server-speed 100 --uplinks 8 --uplink-speed 400 --failed 2
    python3 netdesign_calc.py twotier --spine-ports 128 --reserved-leaves 4 --servers-per-pair 48 --uplinks 8 --uplink-speed 400
    python3 netdesign_calc.py ecmp --paths 8 --flows 2 3 4 8
    python3 netdesign_calc.py availability --path 0.999 --shared 0.9995
    python3 netdesign_calc.py utilization --demand 8 --capacity 400
    python3 netdesign_calc.py mtu --server-mtu 9000

Use --help after any command to see its options.
"""

import argparse
from decimal import Decimal, ROUND_HALF_UP
from math import factorial, floor

MINUTES_PER_YEAR = 365.25 * 24 * 60


# ---------------------------------------------------------------------------
# Equations from Part 1, Section 4
# ---------------------------------------------------------------------------

def oversubscription(n_s, b_s, n_u, b_u):
    """Equation (1): R = (n_s * b_s) / (n_u * b_u)."""
    return (n_s * b_s) / (n_u * b_u)


def utilization(demand, capacity):
    """Equation (2): rho = D / C."""
    return demand / capacity


def oversubscription_after_failure(n_s, b_s, n_u, b_u, f):
    """Equation (3): R_f = (n_s * b_s) / ((n_u - f) * b_u).
    Assumes ECMP spreads traffic evenly over the remaining uplinks."""
    if f >= n_u:
        raise ValueError("All uplinks have failed, the leaf is isolated.")
    return (n_s * b_s) / ((n_u - f) * b_u)


def max_servers_two_tier(p_s, l_x, s):
    """Equations (4) and (5): N_leaf <= P_s and
    N_servers,max = floor((P_s - L_x) / 2) * s, for dual-homed servers."""
    pairs = floor((p_s - l_x) / 2)
    return pairs, pairs * s


def bisection(n_leaves, n_u, b_u):
    """Equation (6): B = (N / 2) * n_u * b_u."""
    return (n_leaves / 2) * n_u * b_u


def ecmp_collision(k, m):
    """Equation (7): probability that at least two of m flows hash
    onto the same one of k paths (uniform, independent hashing)."""
    if m > k:
        return 1.0
    return 1 - factorial(k) / (factorial(k - m) * k ** m)


def ecmp_expected_paths(k, m):
    """Equation (8): expected paths with no flow (E_0), with one flow (E_1),
    and with two or more flows (k - E_0 - E_1)."""
    e0 = k * (1 - 1 / k) ** m
    e1 = m * (1 - 1 / k) ** (m - 1)
    return e0, e1, k - e0 - e1


def availability_parallel(a):
    """Equation (9): A = 1 - (1 - a)^2, two independent paths."""
    return 1 - (1 - a) ** 2


def availability_shared(a, a_c):
    """Equation (10): A = a_c * [1 - (1 - a)^2], two paths sharing a component."""
    return a_c * availability_parallel(a)


def downtime_minutes(a):
    return (1 - a) * MINUTES_PER_YEAR


def vxlan_fabric_mtu(server_mtu):
    """Minimum fabric MTU for VXLAN: +50 bytes (IPv4 outer), +70 bytes (IPv6 outer)."""
    return server_mtu + 50, server_mtu + 70


# ---------------------------------------------------------------------------
# Output
# ---------------------------------------------------------------------------

def r2(x):
    """Round half up to two decimals, so 6.125 shows as 6.13."""
    return Decimal(str(x)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def ratio(r):
    return f"{r:.2f}:1"


def run_oversub(a):
    down = a.server_ports * a.server_speed
    up = a.uplinks * a.uplink_speed
    r = oversubscription(a.server_ports, a.server_speed, a.uplinks, a.uplink_speed)
    print("Oversubscription, Equation (1)")
    print(f"  Server-facing capacity : {down:,.0f} Gbps")
    print(f"  Uplink capacity        : {up:,.0f} Gbps")
    print(f"  Oversubscription       : {ratio(r)}")
    print()


def run_failure(a):
    print("Oversubscription after failures, Equation (3)")
    print(f"  {'Failed':>6}  {'Uplink capacity':>16}  {'Ratio':>8}  {'Capacity lost':>13}")
    for f in range(0, a.failed + 1):
        r = oversubscription_after_failure(a.server_ports, a.server_speed, a.uplinks, a.uplink_speed, f)
        cap = (a.uplinks - f) * a.uplink_speed
        lost = f / a.uplinks * 100
        print(f"  {f:>6}  {cap:>11,.0f} Gbps  {ratio(r):>8}  {lost:>12.1f}%")
    print("  Assumes ECMP spreads traffic evenly over the remaining uplinks.")
    print()


def run_twotier(a):
    pairs, servers = max_servers_two_tier(a.spine_ports, a.reserved_leaves, a.servers_per_pair)
    leaves = pairs * 2
    print("Two-tier fabric limits, Equations (4), (5) and (6)")
    print(f"  Maximum leaves (spine ports)  : {a.spine_ports}")
    print(f"  Leaves kept for border/service: {a.reserved_leaves}")
    print(f"  Maximum leaf pairs            : {pairs}")
    print(f"  Maximum dual-homed servers    : {servers:,}")
    if a.uplinks and a.uplink_speed:
        b = bisection(leaves, a.uplinks, a.uplink_speed)
        print(f"  Spines (one per leaf uplink)  : {a.uplinks}")
        print(f"  Bisection, {leaves} compute leaves: {b / 1000:,.1f} Tbps per direction")
    print("  Valid only if every leaf has the same uplinks, connects once to each spine,")
    print("  and all fabric links run at the same speed.")
    print()


def run_ecmp(a):
    k = a.paths
    print(f"Large flows hashed onto {k} paths, Equations (7) and (8)")
    print(f"  {'Flows':>5}  {'P(two share)':>12}  {'No flow':>8}  {'One flow':>9}  {'Two or more':>11}")
    for m in a.flows:
        p = ecmp_collision(k, m)
        e0, e1, e2 = ecmp_expected_paths(k, m)
        print(f"  {m:>5}  {p:>12.3f}  {r2(e0):>8}  {r2(e1):>9}  {r2(e2):>11}")
    print("  Assumes every flow is the same size and is hashed independently.")
    print()


def run_availability(a):
    single = a.path
    indep = availability_parallel(a.path)
    shared = availability_shared(a.path, a.shared)
    print("Availability, Equations (9) and (10)")
    print(f"  One path                        : {single:.6f}  ({downtime_minutes(single):,.1f} min/year)")
    print(f"  Two independent paths           : {indep:.6f}  ({downtime_minutes(indep):,.1f} min/year)")
    print(f"  Two paths, shared component {a.shared}: {shared:.6f}  ({downtime_minutes(shared):,.1f} min/year)")
    print("  Illustrative values only. Valid only for components that fail independently.")
    print()


def run_utilization(a):
    rho = utilization(a.demand, a.capacity)
    print("Utilization, Equation (2)")
    print(f"  Demand {a.demand:,} Gbps on {a.capacity:,} Gbps = {rho * 100:.1f}%")
    print()


def run_mtu(a):
    v4, v6 = vxlan_fabric_mtu(a.server_mtu)
    print("VXLAN fabric MTU")
    print(f"  Server MTU {a.server_mtu} bytes -> fabric MTU at least {v4} (IPv4 outer) or {v6} (IPv6 outer)")
    print()


def run_all(_):
    """Reproduce every example from Part 1."""
    leaf = dict(server_ports=48, server_speed=100, uplinks=8, uplink_speed=400)
    run_oversub(argparse.Namespace(**leaf))
    run_failure(argparse.Namespace(**leaf, failed=2))
    run_twotier(argparse.Namespace(spine_ports=128, reserved_leaves=4, servers_per_pair=48,
                                   uplinks=8, uplink_speed=400))
    run_ecmp(argparse.Namespace(paths=8, flows=[2, 3, 4, 8]))
    run_availability(argparse.Namespace(path=0.999, shared=0.9995))
    run_mtu(argparse.Namespace(server_mtu=9000))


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
        description="Network design calculations from Part 1 of the series. "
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

    p = sub.add_parser("mtu", help="minimum fabric MTU for VXLAN")
    p.add_argument("--server-mtu", type=int, default=9000, help="server MTU in bytes (default 9000)")
    p.set_defaults(func=run_mtu)

    args = parser.parse_args()
    if args.command is None:
        run_all(args)
    else:
        args.func(args)


if __name__ == "__main__":
    main()
