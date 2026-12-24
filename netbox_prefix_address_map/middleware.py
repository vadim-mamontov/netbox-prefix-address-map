from django.http import HttpResponseRedirect
from django.urls import reverse
from django.utils.deprecation import MiddlewareMixin


class PrefixLanding(MiddlewareMixin):
    def process_view(self, request, view_func, view_args, view_kwargs):
        if (
            request.method == "GET"
            and request.resolver_match.view_name == "ipam:prefix"
            and request.GET.get("tab") != "prefix"
            and not request.headers.get("HX-Request")
            and request.user.has_perm("ipam.view_prefix")
        ):
            url = reverse("ipam:prefix_address_map", kwargs={"pk": view_kwargs["pk"]})
            query = request.GET.urlencode()
            return HttpResponseRedirect(f"{url}?{query}" if query else url)
