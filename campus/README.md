# Branch and campus automation example

This folder is a branch and campus companion to the series, which now focuses on data center fabrics (the fabric example is in `../automation`). It builds the medium branch template for two sites, Cork (ieork01) and Dallas (usdal01), from one set of templates and a small amount of site data.

What it covers: the LAN side of the two WAN routers and the two access switches at each site. The WAN side (Part 3), the wireless controller and the out-of-band management switch belong to the full branch but are not generated here.

The templates use a generic configuration syntax so the example stays vendor neutral. validate.yml and build.yml run as they are. Before deploy.yml or drift.yml can run against real devices you need to:

1. Adapt the two templates to the syntax of your platform.
2. Set `ansible_network_os` and the connection settings for your platform in `inventory/group_vars/wan_router.yml` and `access_switch.yml`.
3. Define `health_checks` for each role, with commands and expected output for your platform.
4. Add the device SSH host keys to known_hosts from a trusted source, and provide credentials outside Git (for example with Ansible Vault).
5. Test the whole workflow in a lab, including `--check --diff` support on your platform.

deploy.yml refuses to run until steps 2 and 3 are done.

An Arista EOS version is included, so you can see the whole workflow on a real platform. See [Running it on Arista EOS](#running-it-on-arista-eos).

The same playbooks also build a campus: Dublin (iedub01), a single building with a collapsed core, from Part 2. For now the campus has an Arista EOS template only. See [The campus example](#the-campus-example).

## Layout

```
ansible.cfg
inventory/
  hosts.yml                  devices, grouped by site type, site and role
  group_vars/
    all.yml                  organization-wide settings, values taken from the hostname
    branch_medium.yml        the medium branch template: VLANs, cabling plan, ports
    site_ieork01.yml         Cork: only what is unique to the site
    site_usdal01.yml         Dallas: only what is unique to the site
    campus.yml               the campus template: VLANs, access ports, WAN summary, internet edge
    site_iedub01.yml         Dublin campus: subnets and ASNs
    wan_router.yml           settings for every WAN router
    access_switch.yml        settings for every access switch, including health checks
  host_vars/
    <hostname>.yml           only what is unique to one device
templates/
  wan_router.j2
  access_switch.j2
  eos/                       the same two templates in Arista EOS syntax, and campus.j2
platforms/
  eos.yml                    EOS settings, templates and health checks
lab/
  ceos-lab.yml               overrides for a lab of Arista cEOS containers
filter_plugins/
  netcalc.py                 small IP address filters, standard library only
playbooks/
  validate.yml               check names, cabling and addressing
  build.yml                  validate, then generate every configuration into build/
  deploy.yml                 validate, build, then push side A, confirm, push side B
  drift.yml                  build, then fail if a device differs from the source of truth
  tasks/health_check.yml     health checks run before and after each change
requirements.yml             collections for deploy.yml and drift.yml
```

## Requirements

- ansible-core 2.15 or later. validate.yml and build.yml need nothing else, and run on your laptop with the connection forced to local, so no device is contacted.
- For deploy.yml and drift.yml, the collections in requirements.yml:

```
ansible-galaxy collection install -r requirements.yml
```

## Usage

```
cd campus
ansible-playbook playbooks/validate.yml
ansible-playbook playbooks/build.yml
ansible-playbook playbooks/deploy.yml --limit site_ieork01 --check --diff
ansible-playbook playbooks/deploy.yml --limit site_ieork01
ansible-playbook playbooks/drift.yml --limit site_ieork01
```

Deploy one site at a time. deploy.yml stops when a task fails, including a failed health check, and asks you to confirm before it moves from side A to side B. Health checks only catch what they test. `backup: true` keeps a copy of the previous configuration; restoring it, and saving the change to startup, depends on the platform.

Emergency changes made directly on a device should be rare, recorded, and copied back into Git straight after. drift.yml shows any device that still differs.

## Adding a new medium branch

1. In `inventory/hosts.yml`, add the site group under `branch_medium` with its devices, and add each device to its role group (`wan_router` or `access_switch`).
2. Create `inventory/group_vars/site_<code>.yml` with the site block, the subnets and the management subnet.
3. Create one `host_vars` file per device with its management address.
4. Run validate.yml and build.yml, and review the generated files in build/.

Nothing in the templates or in `branch_medium.yml` changes. To add a device to one site only, such as a third access switch, add it to the site and role groups, give it a host_vars file, and add its links to the site file as `site_links`. Check the router ports you use are free.

## The campus example

The Dublin campus has twelve devices: two core switches (cs) as an MLAG pair and the anycast gateway of every VLAN, two access switches (as) with one port-channel to both cores, two WAN routers (wr) on their own MPLS provider each, and an internet edge of two firewalls (ef), two external switches (es) and two external routers (er), each router on its own ISP.

Routing follows the design in Part 2:

- OSPF area 0 joins the core, the WAN routers and the firewalls.
- The WAN routers summarize in both directions: everything learned from the WAN goes into OSPF as one summary (`wan_summary`), and the campus goes to the WAN as one BGP summary (the site block). Nothing else is summarized.
- The external routers learn the default route from their ISPs and pass it to the primary firewall over iBGP. The firewall puts it into OSPF as a type 5 external route.

The data is split the same way as for the branch:

- `campus.yml` holds what every campus shares.
- `site_iedub01.yml` holds Dublin's subnets and ASNs.
- Each host file holds what is unique to the device: its loopback, routed ports, port-channels and BGP neighbors.

One template, `templates/eos/campus.j2`, has a section per role.

```
ansible-playbook playbooks/build.yml -e @platforms/eos.yml --limit site_iedub01
```

The MPLS providers and ISPs are not part of the campus, so they are not in the inventory. In a lab they are stand-in routers. Their side of each session is shown in the host files' BGP neighbors.

## Running it on Arista EOS

`platforms/eos.yml` switches every device to EOS without touching the vendor-neutral files. Pass it as extra variables, which take precedence over the inventory:

```
ansible-playbook playbooks/build.yml -e @platforms/eos.yml
ansible-playbook playbooks/deploy.yml -e @platforms/eos.yml --limit site_ieork01 --check --diff
```

It sets `ansible_network_os` to `arista.eos.eos`, picks the templates in `templates/eos/`, and defines the health checks. The EOS templates use the same data as the generic ones, so the inventory and `branch_medium.yml` stay as they are. Two differences in syntax are worth knowing:

- A user port that carries data and voice is a phone trunk on EOS: data untagged as the native VLAN, voice tagged as the phone VLAN.
- `spanning-tree mode rapid` becomes rapid-pvst, and the root bridge priority is set per VLAN.

The health checks confirm that each device sees its neighbors over LLDP, which holds before and after every change and proves the cabling plan. Checks of state the change creates, such as side A being the VRRP master, only pass once the site is built, so add them after the first deployment.

requirements.yml includes the EOS collection:

```
ansible-galaxy collection install -r requirements.yml
```

## Trying it in a lab

You can run the whole workflow against Arista cEOS containers before touching a real site. Build the Cork branch in your lab tool with the same names and cabling as `branch_medium.yml`: two WAN routers, two access switches, the four links between them, and a test host on Ethernet1 of each access switch. Give the devices only management access, not a configuration, and export an Ansible inventory from the lab tool that sets each device's address, port and credentials.

Then pass both inventories, the EOS settings and the lab overrides:

```
LAB="-i inventory/hosts.yml -i ~/ieork01-inventory.yml -e @platforms/eos.yml -e @lab/ceos-lab.yml"
ansible-playbook playbooks/validate.yml $LAB --limit site_ieork01
ansible-playbook playbooks/deploy.yml $LAB --limit site_ieork01 --check --diff
ansible-playbook playbooks/deploy.yml $LAB --limit site_ieork01
ansible-playbook playbooks/drift.yml $LAB --limit site_ieork01
```

The lab inventory's per-device address and port take precedence over the management address in `host_vars`, so Ansible reaches the containers without changing the source of truth. `lab/ceos-lab.yml` leaves the management interface to the lab tool and applies the user access profile to Ethernet1 only, because a container only has the ports that are cabled. Always pass `--limit site_ieork01`: the lab inventory can also list the test hosts, which are not part of the branch.

To see the result, give the test host behind ieork01-as01 an address in corp-users and ping the gateway:

```
ip addr add 10.64.16.101/23 dev eth1
ping -c 3 10.64.16.1
```

Then make a change by hand on a device and run drift.yml again: it fails and shows the difference.

The campus works the same way with `--limit site_iedub01`. Build it in your lab with the names and cabling of the host files, plus one stand-in router per MPLS provider and per ISP. The configuration of the stand-ins is up to your lab tool.
