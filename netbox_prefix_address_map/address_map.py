"""Build a bounded per-address view from NetBox IPAM objects."""

import ipaddress
import math
from bisect import bisect_left
from urllib.parse import urlencode

from django.contrib.contenttypes.models import ContentType
from django.urls import reverse
from django.urls.exceptions import NoReverseMatch

from ipam.models import IPAddress, Prefix
from utilities.querydict import prepare_cloned_fields


IP_STATUS_STYLES = {
    "active": ("used", "Assigned"),
    "dhcp": ("dhcp", "DHCP"),
    "slaac": ("slaac", "SLAAC"),
    "reserved": ("reserved", "Reserved"),
    "deprecated": ("deprecated", "Deprecated"),
}


def _merge_interval_size(intervals):
    """Return the size of the union of integer intervals (inclusive)."""
    if not intervals:
        return 0

    intervals = sorted(intervals)
    total = 0
    start, end = intervals[0]
    for next_start, next_end in intervals[1:]:
        if next_start <= end + 1:
            end = max(end, next_end)
        else:
            total += end - start + 1
            start, end = next_start, next_end
    return total + end - start + 1


def _ip_record_state(record):
    status = str(record.status)
    return IP_STATUS_STYLES.get(status, ("used", status.replace("_", " ").title()))


def _record_details(record, include_dns_name=True):
    details = [str(record.address)]
    status = _ip_record_state(record)[1]
    details.append(status)
    if include_dns_name and record.dns_name:
        details.append(record.dns_name)
    if record.description:
        details.append(record.description)
    assigned_object = record.assigned_object
    if assigned_object:
        details.append(f"Assigned to {assigned_object}")
    return " · ".join(details)


def _record_device_name(record):
    """Return the assigned device or virtual machine name, if present."""
    assigned_object = record.assigned_object
    if assigned_object is None:
        return ""

    parent_object = getattr(assigned_object, "parent_object", None)
    if parent_object is not None:
        return getattr(parent_object, "name", None) or str(parent_object)

    return ""


def _dns_host_label(dns_name):
    """Return the host label before the DNS zone portion of a DNS name."""
    name = (dns_name or "").strip().rstrip(".")
    return name.split(".", 1)[0] if name else ""


def _prefix_add_url(parent_prefix, child_prefix=None):
    """Build a Prefix add URL inheriting the parent's VRF and Scope."""
    params = {}
    if child_prefix is not None:
        params["prefix"] = str(child_prefix)
    if parent_prefix.vrf_id:
        params["vrf"] = parent_prefix.vrf_id

    scope = parent_prefix.scope
    if scope is not None:
        params["scope_content_type"] = ContentType.objects.get_for_model(scope).pk
        params["scope_object_id"] = scope.pk

    query = urlencode(params)
    url = reverse("ipam:prefix_add")
    return f"{url}?{query}" if query else url


def _record_device_url(record):
    """Return the detail URL for the device or VM assigned this IP, if any."""
    assigned_object = record.assigned_object
    parent_object = getattr(assigned_object, "parent_object", None) if assigned_object else None
    if parent_object is None:
        return ""

    model = parent_object._meta
    route_names = {
        ("dcim", "device"): "dcim:device",
        ("virtualization", "virtualmachine"): "virtualization:virtualmachine",
    }
    route_name = route_names.get((model.app_label, model.model_name))
    if route_name is None:
        return ""
    try:
        return reverse(route_name, kwargs={"pk": parent_object.pk})
    except NoReverseMatch:
        return ""


def build_address_map(prefix, max_addresses=4096, min_prefix_length=None, user=None):
    """Return summary data and, when small enough, the address cells."""
    network = ipaddress.ip_network(str(prefix.prefix), strict=False)
    total_addresses = network.num_addresses
    usable_first, usable_last = prefix.usable_ip_bounds
    usable_first_int = int(usable_first)
    usable_last_int = int(usable_last)
    usable_addresses = max(usable_last_int - usable_first_int + 1, 0)

    child_prefixes = list(prefix.get_child_prefixes())
    child_intervals = []
    for child in child_prefixes:
        child_network = ipaddress.ip_network(str(child.prefix), strict=False)
        child_intervals.append(
            (int(child_network.network_address), int(child_network.broadcast_address))
        )
    allocated_subnet_addresses = _merge_interval_size(child_intervals)
    has_subnets = bool(child_prefixes) or str(prefix.status) == "container"
    parent_prefix = max(
        prefix.get_parents(),
        key=lambda item: item.mask_length,
        default=None,
    )
    parent_map_url = (
        reverse("ipam:prefix_address_map", kwargs={"pk": parent_prefix.pk})
        if parent_prefix is not None
        else ""
    )
    child_map = []
    for start, end, child in sorted(
        (
            (start, end, child)
            for (start, end), child in zip(child_intervals, child_prefixes)
        ),
        key=lambda item: (item[2].mask_length, item[0]),
    ):
        # Keep only the immediate allocations; descendants appear on their own
        # parent page rather than as overlapping blocks in this view.
        if any(parent_start <= start and end <= parent_end for parent_start, parent_end, _ in child_map):
            continue
        child_map.append((start, end, child))
    child_map.sort(key=lambda item: item[0])
    container_map = bool(child_map) and len(child_map) <= max_addresses

    ip_queryset = prefix.get_child_ips()
    ip_records = []
    if not container_map and total_addresses <= max_addresses:
        ip_records = list(
            ip_queryset.only(
                "address",
                "status",
                "assigned_object_type",
                "assigned_object_id",
                "dns_name",
                "description",
            )
        )

    address_records = {}
    for record in ip_records:
        host_int = int(record.address.ip)
        existing = address_records.get(host_int)
        # Keep the strongest state if multiple IP records exist for one host.
        if existing is None or _ip_record_state(record)[0] == "reserved":
            address_records[host_int] = record

    if has_subnets:
        used_addresses = allocated_subnet_addresses
        available_addresses = max(total_addresses - used_addresses, 0)
        utilization = (used_addresses / total_addresses * 100) if total_addresses else 0
        used_label = "Allocated to subnets"
        available_label = "Unallocated addresses"
    else:
        available_addresses = prefix.get_available_ip_count()
        used_addresses = max(usable_addresses - available_addresses, 0)
        utilization = float(prefix.get_utilization())
        used_label = "Used addresses"
        available_label = "Free addresses"

    if prefix.mark_utilized and not has_subnets:
        used_addresses = usable_addresses
        available_addresses = 0
        utilization = 100.0

    boundary_addresses = set()
    if not prefix.is_pool:
        if network.version == 4 and network.prefixlen < 31:
            boundary_addresses = {
                int(network.network_address),
                int(network.broadcast_address),
            }
        elif network.version == 6 and network.prefixlen < 127:
            # NetBox excludes the IPv6 subnet-router anycast address from usable IPs.
            boundary_addresses = {int(network.network_address)}

    map_available = container_map or total_addresses <= max_addresses
    ip_ranges = list(prefix.get_child_ranges()) if map_available and not container_map else []
    range_intervals = []
    for ip_range in ip_ranges:
        start = int(ip_range.start_address.ip)
        end = int(ip_range.end_address.ip)
        range_intervals.append((start, end, ip_range))

    rows = []
    container_rows = []
    if container_map:
        hosts = sorted(
            int(address.ip)
            for address in ip_queryset.order_by().values_list("address", flat=True).iterator()
        )
        container_rows, valid_group_prefixes, selected_group_prefix = build_container_rows(
            prefix, network, child_map, hosts, min_prefix_length, user
        )
        if len(container_rows) > max_addresses:
            container_rows = []
            map_available = False

    elif map_available:
        from .zabbix import APP, apps, ip_statuses
        visible_ips = IPAddress.objects.restrict(user, "view").filter(
            pk__in=[r.pk for r in address_records.values()]
        ).only("address", "assigned_object_type", "assigned_object_id") if user and apps.is_installed(APP) else []
        indicators = ip_statuses(visible_ips, user)

        add_url = reverse("ipam:ipaddress_add")
        row = []
        row_start = int(network.network_address)
        label_octets = (
            max(1, (network.max_prefixlen - network.prefixlen + 7) // 8)
            if network.version == 4
            else 0
        )
        for offset in range(total_addresses):
            host_int = row_start + offset
            address = ipaddress.ip_address(host_int)
            state = "available"
            url = None
            label = (
                ".".join(str(octet) for octet in str(address).split(".")[-label_octets:])
                if network.version == 4
                else str(offset)
            )
            led = summary = ""
            cell_name = ""
            tooltip_name = ""
            device_url = ""
            used_ip = False
            details = f"{address} · Available"

            if host_int in boundary_addresses:
                state = "reserved"
                if network.version == 4:
                    label_text = "Network address" if host_int == int(network.network_address) else "Broadcast address"
                else:
                    label_text = "Subnet-router anycast"
                details = f"{address} · {label_text}"
            else:
                covering_child = next(
                    (child for low, high, child in child_map if low <= host_int <= high),
                    None,
                )
                record = address_records.get(host_int)
                matching_range = next(
                    (item for low, high, item in range_intervals if low <= host_int <= high),
                    None,
                )

                if record is not None:
                    used_ip = True
                    state, _ = _ip_record_state(record)
                    device_name = _record_device_name(record)
                    dns_name = (record.dns_name or "").strip()
                    include_dns_name = True
                    if device_name:
                        cell_name = device_name
                        tooltip_name = device_name
                    elif dns_name:
                        state = "dns-only"
                        cell_name = _dns_host_label(dns_name)
                        tooltip_name = dns_name
                        include_dns_name = False
                    details = (
                        f"{_record_details(record, include_dns_name=include_dns_name)}"
                        " · Click to edit this IP address"
                    )
                    url = reverse("ipam:ipaddress_edit", kwargs={"pk": record.pk})
                    device_url = _record_device_url(record)
                    if record.pk in indicators:
                        led, summary = indicators[record.pk]

                elif covering_child is not None:
                    state = "subnet"
                    details = f"{address} · Subnet {covering_child.prefix} ({covering_child.status})"
                elif matching_range is not None:
                    state = "range-reserved" if str(matching_range.status) == "reserved" else "range"
                    details = f"{address} · Address range {matching_range.start_address}–{matching_range.end_address}"

            if state == "available":
                query = urlencode({"address": f"{address}/{network.prefixlen}"})
                url = f"{add_url}?{query}"
                details = f"{address} · Available · Click to add this IP address"

            base_info = details
            if led:
                details += f" · Zabbix: {summary}"
            row.append(
                {
                    "label": label,
                    "address": str(address),
                    "state": state,
                    "details": details,
                    "url": url,
                    "cell_name": cell_name,
                    "ip_id": record.pk if used_ip else None,
                    "base_info": base_info,
                    "zabbix": led,
                    "device_url": device_url,
                    "tooltip_name": tooltip_name,
                    "used_ip": used_ip,
                    "tooltip_info": details,
                }
            )
            if len(row) == 16:
                rows.append(row)
                row = []
        if row:
            rows.append(row)

    if network.version == 4:
        netmask = str(network.netmask)
        broadcast = (
            str(network.broadcast_address)
            if network.prefixlen < 31 and not prefix.is_pool
            else "Not applicable for this prefix"
        )
    else:
        netmask = f"/{network.prefixlen}"
        broadcast = "Not applicable (IPv6)"

    tracked_addresses = max(used_addresses, 0)
    show_add_child_prefix = (
        map_available
        and not container_map
        and not child_prefixes
        and not ip_records
    )

    return {
        "network": str(network),
        "network_address": str(network.network_address),
        "netmask": netmask,
        "broadcast": broadcast,
        "first_usable": str(usable_first),
        "last_usable": str(usable_last),
        "total_addresses": total_addresses,
        "usable_addresses": usable_addresses,
        "used_addresses": used_addresses,
        "available_addresses": available_addresses,
        "utilization": min(max(utilization, 0), 100),
        "tracked_addresses": tracked_addresses,
        "used_label": used_label,
        "available_label": available_label,
        "has_subnets": has_subnets,
        "allocated_subnet_count": len(child_prefixes),
        "parent_prefix": str(parent_prefix.prefix) if parent_prefix else "",
        "parent_map_url": parent_map_url,
        "map_available": map_available,
        "container_map": container_map,
        "show_add_child_prefix": show_add_child_prefix,
        "child_prefix_add_url": _prefix_add_url(prefix) if show_add_child_prefix else "",
        "map_limit": max_addresses,
        "container_rows": container_rows,
        "group_prefix_options": valid_group_prefixes if container_map else [],
        "selected_group_prefix": selected_group_prefix if container_map else None,
        "rows": rows,
    }


def build_container_rows(prefix, network, child_map, hosts, min_prefix_length, user):
    """Lay out a prefix or a sparse family/VRF overview with no enclosing allocation."""
    cursor = int(network.network_address)
    network_end = int(network.broadcast_address)

    container_rows = []
    def append_container_row(state, label, block_size, details, description="", location="", vlan="", url="", start=None, child=None):
        block_prefixlen = network.max_prefixlen - int(math.log2(block_size))
        block_address = type(network.network_address)(start)
        if network.version == 4:
            variable_parts = max(1, (network.max_prefixlen - network.prefixlen + 7) // 8)
            compact_address = ".".join(str(block_address).split(".")[-variable_parts:])
        else:
            variable_parts = max(1, (network.max_prefixlen - network.prefixlen + 15) // 16)
            compact_address = ":".join(block_address.exploded.split(":")[-variable_parts:])
        assigned = bisect_left(hosts, start + block_size) - bisect_left(hosts, start)
        if child is not None and prefix is not None and child.vrf_id != prefix.vrf_id:
            assigned = child.get_child_ips().count()
        direct_children = child.get_children().filter(_depth=child.depth + 1).count() if child is not None else 0
        count_labels = [(assigned, f"Assigned addresses: {assigned:,}"), (direct_children, f"Direct child prefixes: {direct_children:,}")]
        counts = " · ".join(label for _, label in count_labels)
        container_rows.append(
            {
                "label": label,
                "compact_label": f"{compact_address}/{block_prefixlen}",
                "state": state,
                "details": f"{details} · {counts}",
                "counts": " · ".join(label for count, label in count_labels if count),
                "description": description,
                "location": location,
                "vlan": vlan,
                "url": url,
                "block_size": block_size,
                "start": start,
            }
        )

    previous = None
    clone_sources = set()
    if user and user.has_perm("ipam.add_prefix"):
        clone_sources = set(
            Prefix.objects.restrict(user, "view")
            .filter(pk__in=[child.pk for _, _, child in child_map])
            .values_list("pk", flat=True)
        )

    def permitted_prefixes(action):
        if not user or not user.has_perm(f"ipam.{action}_prefix"):
            return set()
        return set(
            Prefix.objects.restrict(user, action)
            .filter(pk__in=[child.pk for _, _, child in child_map])
            .values_list("pk", flat=True)
        )

    editable = permitted_prefixes("change")
    deletable = permitted_prefixes("delete")

    def append_free_prefixes(start, end):
        if start > end:
            return
        for free_prefix in ipaddress.summarize_address_range(
            type(network.network_address)(start),
            type(network.network_address)(end),
        ):
            block_size = free_prefix.num_addresses
            clone_url = ""
            if previous is not None and previous.pk in clone_sources:
                params = prepare_cloned_fields(previous)
                params.pop("prefix", None)
                if previous.mask_length >= free_prefix.prefixlen:
                    params["prefix"] = f"{free_prefix.network_address}/{previous.mask_length}"
                clone_url = reverse("ipam:prefix_add") + "?" + params.urlencode()
            append_container_row(
                "available",
                str(free_prefix),
                block_size,
                f"Free prefix · {block_size:,} addresses",
                location=str(prefix.scope) if prefix.scope else "",
                url=_prefix_add_url(prefix, free_prefix),
                start=int(free_prefix.network_address),
            )
            container_rows[-1]["clone_url"] = clone_url

    for start, end, child in child_map:
        if prefix is not None and cursor < start:
            append_free_prefixes(cursor, start - 1)

        block_size = end - start + 1
        child_details = f"Child subnet · {block_size:,} addresses · {child.status}"
        vlan_details = ""
        if child.vlan:
            vlan_details = f"VLAN {child.vlan.vid} · {child.vlan.name}"
            if child.vlan.group:
                vlan_details += f" ({child.vlan.group})"
            child_details += f" · {vlan_details}"
        append_container_row(
            "subnet",
            str(child.prefix),
            block_size,
            child_details,
            description=child.description or "",
            location=str(child.scope or (prefix.scope if prefix else None) or ""),
            vlan=vlan_details,
            child=child,
            url=reverse("ipam:prefix_address_map", kwargs={"pk": child.pk}),
            start=start,
        )
        cell = container_rows[-1]
        if child.pk in clone_sources:
            params = prepare_cloned_fields(child)
            params["prefix"] = str(child.prefix)
            cell["clone_url"] = reverse("ipam:prefix_add") + "?" + params.urlencode()
        if child.pk in editable:
            cell["edit_url"] = reverse("ipam:prefix_edit", kwargs={"pk": child.pk})
        if child.pk in deletable:
            cell["delete_url"] = reverse("ipam:prefix_delete", kwargs={"pk": child.pk})
        previous = child
        cursor = end + 1

    if prefix is not None and cursor <= network_end:
        append_free_prefixes(cursor, network_end)

    host_prefix_length = network.max_prefixlen
    default_group_prefix = host_prefix_length - (min(cell["block_size"] for cell in container_rows).bit_length() - 1)
    valid_group_prefixes = list(range(network.prefixlen, host_prefix_length + 1))
    try:
        selected_group_prefix = int(min_prefix_length)
    except (TypeError, ValueError):
        selected_group_prefix = default_group_prefix
    if selected_group_prefix not in valid_group_prefixes:
        selected_group_prefix = default_group_prefix

    # Large blocks keep their own row. Smaller blocks are grouped by the
    # aligned address bucket of the selected prefix (e.g. /30-/32 into /29).
    group_size = 1 << (host_prefix_length - selected_group_prefix)
    line_height_px = 26
    grouped = {}
    standalone = []
    for cell in container_rows:
        cell_prefixlen = host_prefix_length - int(math.log2(cell["block_size"]))
        if cell_prefixlen <= selected_group_prefix:
            cell["width_percent"] = 100
            cell["height_px"] = line_height_px * (1 << min(12 if prefix else 4, selected_group_prefix - cell_prefixlen))
            standalone.append((cell["start"], {"cells": [cell], "height_px": cell["height_px"]}))
        else:
            bucket_start = int(network.network_address) + (
                (cell["start"] - int(network.network_address)) // group_size
            ) * group_size
            grouped.setdefault(bucket_start, []).append(cell)

    container_rows = []
    for bucket_start, cells in grouped.items():
        row_size = min(group_size, int(network.broadcast_address) - bucket_start + 1)
        position = bucket_start
        for cell in cells:
            cell["offset"] = 100 * max(0, cell["start"] - position) / row_size
            position = cell["start"] + cell["block_size"]
            cell["width_percent"] = 100 * cell["block_size"] / row_size
        row = {
            "cells": cells,
            # Every selected-prefix bucket is one line tall, even when only
            # a small part of it is occupied.
            "height_px": line_height_px,
        }
        standalone.append((bucket_start, row))
    container_rows = [row for _, row in sorted(standalone, key=lambda item: item[0])]

    return container_rows, valid_group_prefixes, selected_group_prefix
