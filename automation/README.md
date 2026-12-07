# Data center fabric automation example

This folder is the Ansible example from Section 6 of the article. It builds the same small spine-leaf fabric at two sites, Dublin (iedub02) and San Jose (ussjc01), from one set of templates and a small amount of site data.

What it covers: the routed underlay of two spines and two leaf pairs per site. Loopbacks, point-to-point links, BGP sessions and MTU are all generated. Server ports, the EVPN-VXLAN overlay and external connectivity are not part of this example.

Nobody writes a cabling list or an address plan by hand. The leaf and spine ports, the /31 on each link, the loopbacks and the AS numbers all come from the device numbers in the hostnames and the pools in the site file.

The templates use a generic configuration syntax so the example stays vendor neutral. validate.yml and build.yml run as they are. Before deploy.yml or drift.yml can run against real devices you need to:

1. Adapt the two templates to the syntax of your platform.
2. Set `ansible_network_os` and the connection settings for your platform in `inventory/group_vars/spine.yml` and `leaf.yml`.
3. Define `health_checks` for each role, with commands and expected output for your platform.
4. Add the device SSH host keys to known_hosts from a trusted source, and provide credentials outside Git (for example with Ansible Vault).
5. Test the whole workflow in a lab, including `--check --diff` support on your platform.

deploy.yml refuses to run until steps 2 and 3 are done.

## Layout

```
ansible.cfg
inventory/
  hosts.yml                  devices, grouped by site type, site and role
  group_vars/
    all.yml                  organization-wide settings, values read from the hostname
    dc_small.yml             the small fabric template: port rules, addressing rules, MTU
    site_iedub02.yml         Dublin: only what is unique to the site
    site_ussjc01.yml         San Jose: only what is unique to the site
    spine.yml                settings for every spine, including health checks
    leaf.yml                 settings for every leaf, including health checks
  host_vars/
    <hostname>.yml           only what is unique to one device: its management address
templates/
  spine.j2
  leaf.j2
filter_plugins/
  netcalc.py                 small IP address filters, standard library only
playbooks/
  validate.yml               check names, pairs, port limits, pools, MTU and AS numbers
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
cd automation
ansible-playbook playbooks/validate.yml
ansible-playbook playbooks/build.yml
ansible-playbook playbooks/deploy.yml --limit site_iedub02 --check --diff
ansible-playbook playbooks/deploy.yml --limit site_iedub02
ansible-playbook playbooks/drift.yml --limit site_iedub02
```

Deploy one site at a time. Side A is every odd-numbered device (spn01, lef01, lef03), side B every even one. deploy.yml stops when a task fails, including a failed health check, and asks you to confirm before it moves from side A to side B. Health checks only catch what they test. `backup: true` keeps a copy of the previous configuration; restoring it, and saving the change to startup, depends on the platform.

Emergency changes made directly on a device should be rare, recorded, and copied back into Git straight after. drift.yml shows any device that still differs.

## Adding a leaf pair

1. In `inventory/hosts.yml`, add both leaves to the site group and to the `leaf` group, with the next two numbers and the same rack, for example `iedub02-h1r09-lef05` and `iedub02-h1r09-lef06`.
2. Create one `host_vars` file per leaf with its management address.
3. Run validate.yml and build.yml, and review the generated files in build/. The spines get the new links and BGP sessions without any other change.

## Adding a new site

1. In `inventory/hosts.yml`, add the site group under `dc_small` with its devices, and add each device to its role group.
2. Create `inventory/group_vars/site_<code>.yml` with the site block, the loopback and point-to-point pools, the management subnet and the AS base.
3. Create one `host_vars` file per device with its management address.
4. Run validate.yml and build.yml.

Nothing in the templates or in `dc_small.yml` changes.
