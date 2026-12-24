import ipaddress

from django.conf import settings
from django.urls import reverse

from ipam.models import Prefix
from netbox.plugins import get_plugin_config
from netbox.views import generic
from utilities.views import ViewTab, register_model_view

from .address_map import build_address_map


def _build_prefix_tree(current_prefix, user):
    """Build a containment tree for all prefixes, grouped by VRF and family."""
    groups = {}
    prefixes = Prefix.objects.restrict(user, "view").select_related("vrf")
    for prefix in prefixes:
        network = ipaddress.ip_network(str(prefix.prefix), strict=False)
        key = (prefix.vrf_id, network.version)
        group = groups.setdefault(
            key,
            {
                "label": f"IPv{network.version} · {prefix.vrf.name if prefix.vrf_id else 'Global'}",
                "roots": [],
                "nodes": [],
            },
        )
        group["nodes"].append(
            {
                "id": prefix.pk,
                "prefix": str(network),
                "description": prefix.description or "",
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
            while stack and int(stack[-1]["network"].broadcast_address) < int(network.broadcast_address):
                stack.pop()
            node.update(
                {
                    "url": reverse("ipam:prefix_address_map", kwargs={"pk": node["id"]}),
                    "selected": node["id"] == current_prefix.pk,
                    "children": [],
                    "contains_selected": node["id"] == current_prefix.pk,
                }
            )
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
