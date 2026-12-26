# NetBox Prefix Address Map

Version **0.3.24** adds an **Address Map** tab to NetBox Prefix pages. It shows address usage as colored cells, or renders contained prefixes as proportional blocks when a prefix is used as a container.

See [COMPATIBILITY.md](COMPATIBILITY.md) for the version matrix and [CHANGELOG.md](CHANGELOG.md) for release notes.

## Features

- Open **IPAM → Prefixes** to browse top-level allocations by VRF and address family. **Prefix list** opens the standard table. The overview omits unallocated gaps and caps block height at 16 rows.
- Drag the tree divider or focus it and use the arrow keys. The browser remembers the width in a cookie. Click **Prefix tree** to collapse it. With less than 640 CSS pixels of available space, the tree sits above the map.
- Tree entries show the Site. When a child shares its parent’s Site or lacks a Site, the tree shows its description and VLAN when available.
- Type in **Search prefixes** to filter by prefix or by the site, description or VLAN shown in the tree. Matching branches expand and the tree highlights results as you type. Click a prefix to change the map. Clear the field or press **Esc** to restore the previous branches and scroll position.
- Use the button beside the NetBox logo to switch between the full desktop sidebar and icons. This browser preference applies across NetBox pages.

- Summary statistics: total, used or allocated, free or unallocated, utilization, usable range, network, netmask, and broadcast.
- Prefix details: description, scope/location, and VLAN.
- A resizable prefix tree beside the map, grouped by IP family and VRF. The selected prefix is highlighted, its branch is expanded when the tree is opened, and entries link to their Address Map. The tree includes prefixes the current user is allowed to view.
- Responsive address-cell columns adapt to map width, keeping labels readable without oversized cells. State colors for free, device-assigned, DNS-only, DHCP, SLAAC, reserved, deprecated, child subnet, and address range. Prefixes broader than `/24` use enough dotted trailing octets to make each cell label unique (for example, `0.0` through `1.255` in a `/23`).
- Click a used IP to edit it. Right-click a used IP for **Edit IP** and **Open device in new tab** actions. The device action is disabled when no device is assigned.
- Assigned device names are ellipsized in cells. For IPs without a device assignment, a DNS name is shown as its host label in magenta. Hover or keyboard-focus the cell to see the full device or DNS name and address details.
- Prefixes containing child subnets use a container map: each immediate child, including `/32` and `/128` child prefixes, is one block; free space is summarized as clickable CIDR prefixes. A dropdown groups blocks more specific than the selected prefix into aligned rows and updates the view immediately. A selected `/N` row is one text line tall; each broader prefix doubles in height for each fewer prefix bit. Narrow cells use a shortened address, progressively smaller text, and vertical text when needed; full details remain in a tooltip.
- Container cells show Location, VLAN, descriptions where space permits, and nonzero counts of assigned addresses and immediate child prefixes. The tooltip includes both counts even when zero, plus the allocation type, block size, and description.
- Click child blocks to open their maps; click free blocks to create a prefix with its CIDR, parent VRF, and scope prefilled. A parent button navigates one level upward.
- Right-click a child block for **Clone**, **Edit**, or **Delete**. Clone copies the original CIDR so you can adjust it before saving. Delete opens NetBox’s confirmation page.
- Right-click free space and select **Clone Previous Prefix** to reuse the preceding allocated prefix’s settings. Its prefix length is applied at the start of the free block when it fits. Otherwise, enter a CIDR manually. The action is disabled when there is no accessible preceding prefix.
- **Group Below** defaults to the smallest visible block and remembers your selection for each container during your session.
- No database models, migrations, or third-party runtime dependencies.

## Screenshots

These screenshots show an earlier layout with sample data. The current version places the tree beside the map on wider screens.

### Address map

Per-address allocation cells, device labels, prefix details, and utilization statistics:

![Address map with assigned and free IP cells](docs/images/address-map-cells.png)

### Container maps

The same container viewed with `/25` and `/28` grouping thresholds, followed by a nested subnet map. Block heights and widths scale with the address space they represent.

![Container address map grouped at /25](docs/images/container-view-25.png)

![Container address map grouped at /28](docs/images/container-view-grouping-28.png)

![Nested prefix address map](docs/images/nested-prefix-map.png)

### Prefix tree

Expanded prefix tree showing nested `/32` hosts and subnet prefixes:

![Expanded prefix tree](docs/images/expanded-prefix-tree.png)

## Compatibility

This release targets NetBox **4.7.x** and was deployed on NetBox **4.7.6**. It requires Python **3.12 or later** in the NetBox environment. Compatibility with other NetBox major/minor releases has not been verified.

The map renders at most 4,096 individual addresses by default. Larger prefixes still show summary details and stats. Container maps are also bounded. Set `max_map_addresses` in `PLUGINS_CONFIG` to change the cap.

## Build the distributable

Run this from the plugin directory on a machine with Python 3.12 or later:

```shell
python3 -m pip install --upgrade build
python3 -m build
```

The `dist/` directory will contain a universal Python wheel and a source archive. The wheel is the recommended artifact for a native Debian NetBox installation; install it inside NetBox's virtual environment, not into Debian's system Python.

## Deploy with Docker

The plugin must be installed in a custom NetBox image. Use the same base image tag as your current NetBox deployment. This repository's sample recipe defaults to `docker.io/netboxcommunity/netbox:v4.7-5.1.2` (the sample server runs NetBox 4.7.6).

1. Copy this plugin directory to the Docker deployment, for example `./plugins/netbox-prefix-address-map/`.
2. Copy `docker-compose.plugin.example.yml` into the deployment directory as `docker-compose.override.yml`. Adjust `build.context` if you chose another plugin path. Merge the override with your existing Compose file and preserve its other settings.
3. In the deployment's mounted `configuration/plugins.py`, add the plugin and optional size setting. Merge these keys with existing lists/dictionaries:

   ```python
   PLUGINS = [
       # Keep any plugins already enabled.
       "netbox_prefix_address_map",
   ]

   PLUGINS_CONFIG = {
       "netbox_prefix_address_map": {
           "max_map_addresses": 4096,
       },
   }
   ```

4. Build and recreate the NetBox application and worker services:

   ```shell
   docker compose build netbox netbox-worker
   docker compose up -d
   ```

   If your Compose deployment has additional services that execute NetBox code, configure them to use the same custom image.

5. Check startup and open a Prefix page. The plugin has no database models, so it adds no migrations. The Dockerfile installs the plugin into NetBox's virtual environment and places its CSS and JavaScript in the image's static tree.

The example Compose override configures both services to build the same tagged image. For a different NetBox release, update `NETBOX_IMAGE` in that file to the exact image already used by your deployment, then build a new custom image when upgrading NetBox.

## Deploy on Debian with a native NetBox installation

This is for the standard NetBox release-archive or Git installation under `/opt/netbox`, managed by NetBox's systemd services. NetBox plugins are Python packages, so this installs the wheel into NetBox's virtual environment. It does **not** install a Debian `.deb` into the system Python.

1. Build the plugin wheel as described above, then copy it to the NetBox host. On the host, keep it at a stable path, for example:

   ```shell
   sudo install -d -m 0755 /opt/netbox/plugins/wheels
   sudo install -m 0644 netbox_prefix_address_map-0.3.24-py3-none-any.whl \
       /opt/netbox/plugins/wheels/
   ```

2. Add this wheel path on its own line in `/opt/netbox/local_requirements.txt`:

   ```text
   /opt/netbox/plugins/wheels/netbox_prefix_address_map-0.3.24-py3-none-any.whl
   ```

   Keep the existing requirements. NetBox's upgrade script reinstalls packages from this file when it rebuilds the virtual environment.

3. Edit the active NetBox `configuration.py` (for a release-archive/Git installation, the default is `/opt/netbox/netbox/netbox/configuration.py`) and merge in:

   ```python
   PLUGINS = [
       # Keep any plugins already enabled.
       "netbox_prefix_address_map",
   ]

   PLUGINS_CONFIG = {
       "netbox_prefix_address_map": {
           "max_map_addresses": 4096,
       },
   }
   ```

   The `PLUGINS_CONFIG` block is optional; omit it to use the default address cap. Do not replace existing plugin entries or configuration dictionaries.

4. Apply the standard NetBox installation steps. The upgrade script installs the wheel, runs migrations, collects static files, and restarts services as appropriate:

   ```shell
   sudo /opt/netbox/upgrade.sh
   sudo systemctl restart netbox netbox-rq
   ```

5. Confirm the package imports:

   ```shell
   sudo /opt/netbox/venv/bin/python -c \
       'import netbox_prefix_address_map; print(netbox_prefix_address_map.__file__)'
   ```

If NetBox is installed using a different root or the newer Python-package installation method, use that installation's configured virtual environment, configuration path, and upgrade command. Keep the wheel path in the requirements source used to rebuild that environment.

### Refresh static files after a manual wheel upgrade

If **Waiting for tree search script…** stays visible, check the browser Network tab for `tree-search-0.3.24.js`. Confirm the web server serves the same static directory that NetBox populates with `collectstatic`. A browser refresh alone cannot replace an outdated server file.

For a standard native installation, run the following commands and reload the browser. The layout ships in the templates. The resize controls, navigation and map styling also require current static assets.

```shell
sudo /opt/netbox/venv/bin/python /opt/netbox/netbox/manage.py collectstatic --no-input
sudo systemctl restart netbox netbox-rq
```

## Use and permissions

Opening a prefix takes you to **Address Map**. Select **Prefix** for the standard details page, or append `?tab=prefix` to the original prefix URL. Users need `view_prefix` to see the tab and the usual NetBox object permissions to edit IP addresses, create prefixes, or view devices.

## Upgrade and remove

For Docker, rebuild the custom image with the new plugin source and deploy it to every NetBox application service. For a native installation, install the new wheel under a versioned filename, update its line in `local_requirements.txt`, and run the NetBox upgrade procedure. To remove the plugin, remove it from `PLUGINS`, remove its package requirement, and rebuild/restart using the normal procedure.

## Optional Zabbix indicators

With netbox-zabbix-connector installed, linked device IPs show polling status at page load and every 60 seconds without reloading the map. Green means available, red indicates a failed interface or ICMP check, amber means monitoring is disabled and gray means unknown. Hover or focus the cell for the matching host. Only checks for that IP contribute to the LED. If both main and dependent hosts match, the dependent takes precedence. Unmatched addresses have no LED. Viewing indicators requires access to the device and Zabbix server.

For missing LEDs, open the subnet Address Map URL with `?zabbix=status` as the query string while signed in. The JSON response lists IP record IDs and states or a reason for missing indicators. Check the IP assignment to a physical device interface, server visibility and the connector's ZabbixDeviceLink model. For connector_lookup_failed, check NetBox logs for "Zabbix connector lookup failed". After installing the wheel into the active NetBox virtual environment, run collectstatic and restart NetBox and its workers.

## License

MIT. See [LICENSE](LICENSE).
