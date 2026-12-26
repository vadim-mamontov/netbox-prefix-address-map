# Changelog

## 0.3.24

- Load prefix tree search from a separate, versioned script on root and subnet maps. An older cached map script can no longer prevent search from starting.
- Keep the field disabled and display a loading message until search is ready.

## 0.3.23

- Search the prefix tree on root and subnet maps. The tree expands matching branches, highlights results and shows a count without navigating away from the current map.
- Clear the search or press Esc to restore the previous tree state.

## 0.3.22

- Match Zabbix interface checks and ICMP targets to each IP. A failure on another address no longer affects the cell.
- Show one matching host in the tooltip and use its status for the LED. A dependent host takes precedence when it shares an address with the main host. Unmatched IPs have no LED.

## 0.3.21 (preview)

- Refresh subnet indicators and tooltips every 60 seconds without reloading the page.
- Include LED styles in the page template and add a status endpoint for troubleshooting.

## 0.3.20

- Show a right-aligned Zabbix status LED on subnet cells for linked devices. Hover or focus a cell to see individual host results.
- Batch requests by Zabbix server on page load. A failed lookup shows gray, and installations without the optional connector keep the usual address grid.

## 0.3.19

- Package tree layout styles with the page templates. The tree sits beside the map when at least 640 CSS pixels are available and stacks above it on narrower pages.

## 0.3.18

- Use container rows on the root map, with independent grouping by VRF and address family, tooltips and prefix actions.

## 0.3.17

- Collapse the desktop tree into a vertical strip and open the root address map from IPAM → Prefixes.

## 0.3.16

- Add a resizable tree with Site, VLAN and description labels, saved widths, and an icon-only NetBox sidebar option.

## 0.3.15

- Right-click an allocated prefix to clone, edit, or open the deletion confirmation page. Actions respect NetBox permissions.
- Include the navigation script in the Docker image.

## 0.3.14

- Open Address Map first and keep the original Prefix tab accessible.
- Prefill the CIDR when cloning. Add Clone Previous Prefix to free blocks.
- Remember Group Below per container in the session and default to the smallest block.

## 0.3.13

- Show prefix descriptions in container cells when space allows.

## 0.3.12

- Hide zero counts in container cells while retaining them in tooltips.

## 0.3.11

- Show assigned address and direct child prefix counts in container cells and tooltips.

## 0.3.10

- Show each container-map cell's Location alongside VLAN in the cell and tooltip; keep allocation type, address count, and description in the tooltip.

## 0.3.9

- Prefill VRF and Scope (including Site) from the parent prefix when adding a free block as a prefix.
- Show an Add child prefix button on an empty IP address map.

## 0.3.8

- Lighten hovered and focused address cells with a 25% white overlay while preserving each cell's normal text color.

## 0.3.7

- Use the styled tooltip for all address-map cells, remove native title tooltips, improve tooltip placement near viewport edges, and strengthen hovered-cell text contrast.

## 0.3.6

- Include each child prefix's VLAN ID, name, and group in its container-map row and tooltip.

## 0.3.5

- Reduce the responsive address-cell minimum width so small screens fit multiple useful columns, and keep empty grid tracks to prevent a partial row from stretching oversized cells.

## 0.3.4

- Use responsive address-cell columns sized to the map width, allowing more readable labels on narrow screens without oversized cells on wide screens.

## 0.3.3

- Change the DNS-only address color to high-contrast magenta so it stands apart from free addresses.

## 0.3.2

- Show a DNS hostname in unassigned IP cells when a DNS name is present, with the full name in the tooltip and a distinct DNS-only color.

## 0.3.1

- Prevent grouped container-map cells from overflowing their row by constraining the row and allowing cell widths to shrink for fractional pixel rounding.

## 0.3.0

- Add a collapsed prefix tree grouped by address family and VRF, with view-permission filtering, a selected-prefix path, node icons, and connector lines.
- Add a container-map dropdown that groups smaller blocks into aligned rows and updates on selection.
- Scale container rows by the selected prefix size: one line per selected-prefix unit, with broader blocks doubling in height for each fewer prefix bit.
- Compact labels in narrow cells, reduce their font size, and orient them vertically when needed; full block details remain available in tooltips.
- Update deployment notes and Docker image tags for the 0.3.0 release.

## 0.2.2

- Increase the visual height difference between child subnet blocks by scaling height logarithmically with address count, while still allowing wrapped text to expand the row.

## 0.2.1

- Use enough trailing IPv4 octets in address-cell labels to keep cells distinct for prefixes broader than /24.
- Let container-map rows grow so subnet details and descriptions remain visible when a prefix has many blocks.
- Keep /32 (and /128) child prefixes visible as individual blocks in a container map.

## 0.2.0

- Add prefix description, scope/location, and VLAN to Prefix details.
- Add parent navigation, immediate-child subnet maps, CIDR free blocks, and subnet descriptions.
- Add right-click actions for used addresses and rich device-name tooltips.
- Improve address-cell layout and include the JavaScript asset in Python distributions.
- Document Docker and native Debian deployment.
