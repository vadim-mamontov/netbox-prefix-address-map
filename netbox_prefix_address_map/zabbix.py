from collections import defaultdict
import logging

from django.apps import apps

APP = "netbox_zabbix_connector"
logger = logging.getLogger(__name__)


def _read_hosts(server, links):
    from netbox_zabbix_connector.utils import ZabbixConnection

    with ZabbixConnection(server) as api:
        hosts = api.host.get(
            hostids=list({link.hostid for link in links}),
            output=["hostid", "status"], selectInterfaces=["available"],
        )
        ping_ids = [link.hostid for link in links if link.is_icmp]
        items = api.item.get(
            hostids=ping_ids, output=["hostid", "key_", "lastvalue", "lastclock", "state"],
            search={"key_": "icmpping"}, monitored=True,
        ) if ping_ids else []

    ping = defaultdict(set)
    for item in items:
        if (item["key_"].split("[")[0] == "icmpping" and int(item["lastclock"])
                and str(item["state"]) == "0"):
            ping[str(item["hostid"])].add(str(item["lastvalue"]))
    states = {}
    for host in hosts:
        key = str(host["hostid"])
        checks = {str(i["available"]) for i in host.get("interfaces", [])}
        if str(host["status"]) == "1":
            states[key] = "disabled"
        elif "2" in checks or "0" in ping[key]:
            states[key] = "unreachable"
        elif "1" in checks or "1" in ping[key]:
            states[key] = "available"
        else:
            states[key] = "unknown"
    return states


def ip_statuses(records, user):
    """Return LED state and tooltip per IP, without requiring the connector."""
    if not records or not apps.is_installed(APP) or not user:
        return {}
    try:
        if not user.has_perm(f"{APP}.view_zabbixserver"):
            return {}
        from dcim.models import Device, Interface

        interfaces = {r.pk: r.assigned_object_id for r in records
                      if isinstance(r.assigned_object, Interface)}
        if not interfaces:
            return {}
        devices = dict(Interface.objects.filter(
            pk__in=interfaces.values(), device__in=Device.objects.restrict(user, "view")
        ).values_list("pk", "device_id"))
        servers = apps.get_model(APP, "ZabbixServer").objects.restrict(user, "view")
        links = apps.get_model(APP, "ZabbixDeviceLink").objects.filter(
            device_id__in=devices.values(), zabbixserver__in=servers
        ).select_related("zabbixserver")
        groups = defaultdict(list)
        for link in links:
            groups[link.zabbixserver].append(link)
        results = defaultdict(list)
        for server, group in groups.items():
            try:
                states = _read_hosts(server, group)
            except Exception:
                logger.warning("Cannot read Zabbix status for server %s", server.pk)
                states = {}
            for link in group:
                results[link.device_id].append((link.host, states.get(str(link.hostid), "unknown")))
        output = {}
        for pk, interface in interfaces.items():
            statuses = results.get(devices.get(interface))
            if statuses:
                priority = ("unreachable", "unknown", "available", "disabled")
                state = min((value for _, value in statuses), key=priority.index)
                output[pk] = state, ", ".join(f"{name}: {value}" for name, value in statuses)
        return output
    except Exception:
        logger.warning("Zabbix connector lookup failed", exc_info=True)
        return {}
