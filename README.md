# Network Infrastructure Design

Calculation scripts for the article series *Data Center Network Design*, by Francisco Sencion.

The series walks through the design of a data center fabric for organizations that are not hyperscalers, step by step, from requirements to capacity, failure analysis and automation. These scripts let you check the numbers in each article and run them again with your own values.

All results are theoretical calculations based on the values you enter. Units are decimal (1 Gbps = 10^9 bit/s), and capacity is always per direction.

## Requirements

Python 3.8 or later. No extra packages are needed.

Downtime is calculated with a 365.25-day year.

## Part 1: Design approach, principles and naming

`netdesign_calc.py` covers the calculations from Section 4 of Part 1.

Run it with no options to reproduce every example in the article:

```
python3 netdesign_calc.py
```

Then try it with your own numbers:

| Command | What it calculates | Article reference |
| --- | --- | --- |
| `oversub` | Oversubscription ratio of a switch | Equation (1) |
| `utilization` | Expected traffic compared with capacity | Equation (2) |
| `failure` | Oversubscription after uplink or spine failures | Equation (3) |
| `twotier` | Size limits and bisection of a two-tier spine-leaf fabric | Equations (4) to (6) |
| `ecmp` | How large flows land on equal-cost paths | Equations (7) and (8) |
| `availability` | Parallel paths, with and without a shared component | Equations (9) and (10) |
| `mtu` | Minimum underlay IP MTU for VXLAN | Section 4.7 |

Examples:

```
python3 netdesign_calc.py oversub --server-ports 48 --server-speed 100 --uplinks 8 --uplink-speed 400
python3 netdesign_calc.py failure --uplinks 8 --uplink-speed 400 --failed 3
python3 netdesign_calc.py twotier --spine-ports 128 --reserved-leaves 4 --servers-per-pair 32
python3 netdesign_calc.py ecmp --paths 8 --flows 2 4 8 16
python3 netdesign_calc.py availability --path 0.999 --shared 0.9995
python3 netdesign_calc.py utilization --demand 960 --capacity 3200
python3 netdesign_calc.py mtu --server-mtu 9000
```

Add `--help` after any command to see all of its options. Invalid input, such as more failed uplinks than uplinks, is rejected with a message.

The tests check every example from the article and the edge cases:

```
python3 -m unittest discover -s tests
```

## Part 1: Fabric automation example

The `automation` folder is the Ansible example from Section 6 of Part 1. It builds the same small spine-leaf fabric in Dublin and San Jose from one set of templates. The cabling, addressing and BGP sessions all come from the device names and the site pools. It validates the source of truth, generates the configurations and deploys them side A first. See [automation/README.md](automation/README.md).

## Branch and campus example

The `campus` folder is a companion example for branch and campus sites: the medium branch template for Cork and Dallas, the Dublin campus, an Arista EOS version of the templates and a cEOS lab topology. See [campus/README.md](campus/README.md).

## Coming next

New calculations will be added here as each part of the series is published.

## License

MIT. See [LICENSE](LICENSE).
