# Branch automation example

This folder is the Ansible example from Part 1, Section 6 of the series. It builds the medium branch template for two sites, Cork (ieork01) and Dallas (usdal01), from one set of templates and a small amount of site data.

The templates use a generic configuration syntax so the example stays vendor neutral. Before deploying to real devices, adapt the two templates to your platform and set `ansible_network_os` in `inventory/group_vars/wan_router.yml` and `access_switch.yml`.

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
    wan_router.yml           settings for every WAN router
    access_switch.yml        settings for every access switch
  host_vars/
    <hostname>.yml           only what is unique to one device
templates/
  wan_router.j2
  access_switch.j2
filter_plugins/
  netcalc.py                 small IP address filters, standard library only
playbooks/
  validate.yml               check names, cabling and addressing
  build.yml                  generate every configuration into build/
  deploy.yml                 push configurations, side A first, then side B
  drift.yml                  show where devices differ from the source of truth
```

## Requirements

- Ansible 2.15 or later
- The `ansible.netcommon` collection, for deploy.yml and drift.yml only

```
ansible-galaxy collection install ansible.netcommon
```

validate.yml and build.yml run on your laptop and do not contact any device.

## Usage

```
cd automation
ansible-playbook playbooks/validate.yml
ansible-playbook playbooks/build.yml
ansible-playbook playbooks/deploy.yml --limit site_ieork01 --check --diff
ansible-playbook playbooks/deploy.yml --limit site_ieork01
ansible-playbook playbooks/drift.yml --limit site_ieork01
```

## Adding a new medium branch

1. Add the site and its devices to `inventory/hosts.yml`.
2. Create `inventory/group_vars/site_<code>.yml` with the site block and subnets.
3. Create one `host_vars` file per device with its management address.
4. Run validate.yml and build.yml, and review the generated files in build/.

Nothing in the templates or in `branch_medium.yml` changes.
