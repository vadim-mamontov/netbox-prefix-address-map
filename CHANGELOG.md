# Changelog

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
