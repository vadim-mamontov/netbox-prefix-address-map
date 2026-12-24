from netbox.plugins import PluginTemplateExtension


class PrefixNavigation(PluginTemplateExtension):
    models = ["ipam.prefix"]

    def buttons(self):
        return self.render("netbox_prefix_address_map/navigation.html")


template_extensions = [PrefixNavigation]
