from collections import defaultdict
import logging
from ipaddress import ip_address

from django.apps import apps

APP = "netbox_zabbix_connector"
logger = logging.getLogger(__name__)


def _read_hosts(server, links):
    from netbox_zabbix_connector.utils import ZabbixConnection

    with ZabbixConnection(server) as api:
        hosts = api.host.get(
            hostids=list({link.hostid for link in links}),
            output=["hostid", "status"], selectInterfaces=["interfaceid", "ip", "available", "useip"],
        )
        ping_ids = [link.hostid for link in links if getattr(link, "is_icmp", False)]
        items = api.item.get(
            hostids=ping_ids, output=["hostid", "interfaceid", "key_", "lastvalue", "lastclock", "state"],
            search={"key_": "icmpping"}, monitored=True,
        ) if ping_ids else []

    return _address_states(hosts, items)


def _ip(value):
    try:
        return str(ip_address(value))
    except ValueError:
        return None


def _address_states(hosts, items):
    """Keep interface checks and ICMP targets isolated by host and address."""
    by_host = defaultdict(list)
    for item in items:
        by_host[str(item["hostid"])].append(item)
    states = {}
    for host in hosts:
        key = str(host["hostid"])
        checks = defaultdict(set)
        targets = {}
        interfaces = host.get("interfaces", [])
        for interface in interfaces:
            address = _ip(interface.get("ip"))
            if address and str(interface.get("useip", 1)) == "1":
                targets[str(interface["interfaceid"])] = address
                checks[address].add(str(interface["available"]))
        for item in by_host[key]:
            name, _, params = item["key_"].partition("[")
            if name != "icmpping":
                continue
            target = params.rstrip("]").split(",")[0].strip().strip('"')
            if target:
                address = _ip(target)
            else:
                interface_id = str(item.get("interfaceid", 0))
                address = targets.get(interface_id)
                if interface_id == "0" and len(interfaces) == 1:
                    address = next(iter(targets.values()), None)
            if not address:
                continue
            values = checks[address]
            if int(item["lastclock"]) and str(item["state"]) == "0":
                values.add({"0": "2", "1": "1"}.get(str(item["lastvalue"]), "0"))
        states[key] = {}
        for address, values in checks.items():
            if str(host["status"]) == "1":
                state = "disabled"
            elif "2" in values:
                state = "unreachable"
            elif "1" in values:
                state = "available"
            else:
                state = "unknown"
            states[key][address] = state
    return states


def ip_statuses(records, user, diagnostic=None):
    """Return LED state and tooltip per IP, without requiring the connector."""
    def empty(reason):
        if diagnostic is not None:
            diagnostic["reason"] = reason
        return {}

    if not apps.is_installed(APP):
        return empty("connector_not_installed")
    if not records or not user:
        return empty("no_visible_ips")
    try:
        if not user.has_perm(f"{APP}.view_zabbixserver"):
            return empty("missing_view_zabbixserver")
        from dcim.models import Device, Interface

        from django.contrib.contenttypes.models import ContentType

        interface_type = ContentType.objects.get_for_model(Interface).pk
        interfaces = {r.pk: r.assigned_object_id for r in records
                      if r.assigned_object_type_id == interface_type}
        if not interfaces:
            return empty("no_interface_assignments")
        devices = dict(Interface.objects.filter(
            pk__in=interfaces.values(), device__in=Device.objects.restrict(user, "view")
        ).values_list("pk", "device_id"))
        if not devices:
            return empty("no_visible_devices")
        servers = apps.get_model(APP, "ZabbixServer").objects.restrict(user, "view")
        if not servers.exists():
            return empty("no_visible_servers")
        links = apps.get_model(APP, "ZabbixDeviceLink").objects.filter(
            device_id__in=devices.values(), zabbixserver__in=servers
        ).select_related("zabbixserver")
        groups = defaultdict(list)
        for link in links:
            groups[link.zabbixserver].append(link)
        if not groups:
            return empty("no_visible_host_links")
        results = {}
        for server, group in groups.items():
            try:
                states = _read_hosts(server, group)
            except Exception:
                logger.warning("Cannot read Zabbix status for server %s", server.pk)
                return empty("connector_lookup_failed")
            for link in group:
                name = getattr(link, "host", None) or str(link.hostid)
                # Prefer an interface-specific dependent over a duplicate main host.
                rank = (getattr(link, "parent_id", None) is None, link.pk)
                for address, state in states.get(str(link.hostid), {}).items():
                    key = (link.device_id, address)
                    if key not in results or rank < results[key][0]:
                        results[key] = (rank, state, f"{name}: {state}")
        output = {}
        for record in records:
            device = devices.get(interfaces.get(record.pk))
            match = results.get((device, str(record.address.ip)))
            if match:
                output[record.pk] = match[1:]
        return output
    except Exception:
        logger.warning("Zabbix connector lookup failed", exc_info=True)
        return empty("connector_lookup_failed")
