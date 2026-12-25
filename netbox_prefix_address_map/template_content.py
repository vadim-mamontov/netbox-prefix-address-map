from netbox.plugins import PluginTemplateExtension


class PrefixNavigation(PluginTemplateExtension):
    models = ["ipam.prefix"]

    def buttons(self):
        return self.render("netbox_prefix_address_map/navigation.html")


class SidebarControls(PluginTemplateExtension):
    def head(self):
        return self.render("netbox_prefix_address_map/sidebar.html")


template_extensions = [PrefixNavigation, SidebarControls]
