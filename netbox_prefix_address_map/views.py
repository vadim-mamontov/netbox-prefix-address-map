import ipaddress

from django.apps import apps
from django.conf import settings
from django.urls import reverse
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.views.decorators.cache import never_cache
from django.utils.decorators import method_decorator

from ipam.models import IPAddress, Prefix
from netbox.plugins import get_plugin_config
from netbox.views import generic
from utilities.views import ViewTab, register_model_view

from .address_map import build_address_map, build_container_rows


def _build_prefix_tree(current_prefix, user):
    """Build a containment tree for all prefixes, grouped by VRF and family."""
    selected_id = current_prefix.pk if current_prefix else None
    groups = {}
    prefixes = Prefix.objects.restrict(user, "view").select_related("vrf", "_site", "vlan")
    for prefix in prefixes:
        network = ipaddress.ip_network(str(prefix.prefix), strict=False)
        key = (prefix.vrf_id, network.version)
        group = groups.setdefault(
            key,
            {
                "label": f"IPv{network.version} · {prefix.vrf.name if prefix.vrf_id else 'Global'}",
                "roots": [],
                "key": f"group_{network.version}_{prefix.vrf_id or 0}",
                "family": network.version,
                "vrf": prefix.vrf_id,
                "nodes": [],
            },
        )
        group["nodes"].append(
            {
                "id": prefix.pk,
                "instance": prefix,
                "prefix": str(network),
                "description": prefix.description or "",
                "site": prefix._site,
                "vlan": f"VLAN {prefix.vlan.vid} · {prefix.vlan.name}" if prefix.vlan_id else "",
                "network": network,
            }
        )

    tree = []
    for group in groups.values():
        stack = []
        nodes = sorted(
            group["nodes"],
            key=lambda item: (int(item["network"].network_address), item["network"].prefixlen),
        )
        for node in nodes:
            network = node["network"]
            while stack and (network == stack[-1]["network"] or not network.subnet_of(stack[-1]["network"])):
                stack.pop()
            node.update(
                {
                    "url": reverse("ipam:prefix_address_map", kwargs={"pk": node["id"]}),
                    "selected": node["id"] == selected_id,
                    "children": [],
                    "contains_selected": node["id"] == selected_id,
                }
            )
            site = node["site"]
            if site and (not stack or site != stack[-1]["site"]):
                node["info"] = site.name
            else:
                node["info"] = " · ".join(filter(None, (node["description"], node["vlan"])))
            if stack:
                stack[-1]["children"].append(node)
            else:
                group["roots"].append(node)
            stack.append(node)

        def mark_selected(node):
            has_selected = node["selected"]
            for child in node["children"]:
                has_selected = mark_selected(child) or has_selected
            node["contains_selected"] = has_selected
            node.pop("network", None)
            return node["contains_selected"]

        for root in group["roots"]:
            mark_selected(root)
        if group["roots"]:
            group.pop("nodes", None)
            tree.append(group)

    tree.sort(key=lambda group: (group["label"].split(" · ")[0], group["label"]))
    return tree


@register_model_view(Prefix, name="address_map", path="address-map")
class PrefixAddressMapView(generic.ObjectView):
    """Display a color-coded map of the addresses in one Prefix."""

    queryset = Prefix.objects.all()
    template_name = "netbox_prefix_address_map/prefix_address_map.html"
    tab = ViewTab(
        label="Address Map",
        permission="ipam.view_prefix",
    )

    def get(self, request, *args, **kwargs):
        if request.GET.get("zabbix") == "status":
            return self.zabbix_status(request, kwargs["pk"])
        return super().get(request, *args, **kwargs)

    @method_decorator(never_cache)
    def zabbix_status(self, request, pk):
        from .zabbix import ip_statuses

        prefix = get_object_or_404(Prefix.objects.restrict(request.user, "view"), pk=pk)
        limit = get_plugin_config("netbox_prefix_address_map", "max_map_addresses") or 4096
        if ipaddress.ip_network(str(prefix.prefix)).num_addresses > limit:
            return JsonResponse({"error": "map_limit"}, status=400)
        records = list(prefix.get_child_ips().restrict(request.user, "view").only(
            "address", "assigned_object_type", "assigned_object_id"
        ))
        data = {}
        data["statuses"] = ip_statuses(records, request.user, data)
        return JsonResponse(data)

    def get_extra_context(self, request, instance):
        max_addresses = get_plugin_config(
            "netbox_prefix_address_map",
            "max_map_addresses",
        ) or 4096
        key = f"prefix_map_group_{instance.pk}"
        selection = request.GET.get("min_prefix_length", request.session.get(key))
        if "min_prefix_length" in request.GET and selection.isdecimal() and len(selection) <= 3:
            if instance.mask_length <= int(selection) <= (32 if instance.family == 4 else 128):
                request.session[key] = selection
        return {
            "object": instance,
            "poll_zabbix": apps.is_installed("netbox_zabbix_connector") and request.user.has_perm("netbox_zabbix_connector.view_zabbixserver"),
            "tab": self.tab,
            "prefix_tree": _build_prefix_tree(instance, request.user),
            "address_map": build_address_map(
                instance,
                max_addresses=max_addresses,
                min_prefix_length=selection,
                user=request.user,
            ),
            "netbox_version": settings.VERSION,
        }

def root_map_context(request):
    groups = _build_prefix_tree(None, request.user)
    hosts = {(g["family"], g["vrf"]): [] for g in groups}
    addresses = IPAddress.objects.restrict(request.user, "view").order_by()
    for vrf, address in addresses.values_list("vrf_id", "address").iterator():
        key = (address.version, vrf)
        if key in hosts:
            hosts[key].append(int(address.ip))

    for group in groups:
        family = group["family"]
        network = ipaddress.ip_network("0.0.0.0/0" if family == 4 else "::/0")
        blocks = []
        for node in group["roots"]:
            child = node["instance"]
            blocks.append((child.prefix.first, child.prefix.last, child))
        key = group["key"]
        session_key = "pam_root_" + key
        selection = request.GET.get(key, request.session.get(session_key))
        rows, options, selected = build_container_rows(
            None, network, blocks, sorted(hosts[family, group["vrf"]]), selection, request.user
        )
        if key in request.GET:
            request.session[session_key] = selected
        group.update(container_rows=rows, group_prefix_options=options, selected_group_prefix=selected)
    return {"prefix_tree": groups}
