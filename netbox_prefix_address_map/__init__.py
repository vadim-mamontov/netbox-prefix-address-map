from netbox.plugins import PluginConfig


class PrefixAddressMapConfig(PluginConfig):
    name = "netbox_prefix_address_map"
    verbose_name = "Prefix Address Map"
    description = "Show prefix addresses as a color-coded allocation map."
    version = "0.3.15"
    author = "vadim-mamontov"
    base_url = "prefix-address-map"
    min_version = "4.7.0"
    max_version = "4.8.0"
    middleware = ["netbox_prefix_address_map.middleware.PrefixLanding"]
    default_settings = {
        # Keep the HTML map bounded. Prefix statistics still cover the full block.
        "max_map_addresses": 4096,
    }


config = PrefixAddressMapConfig
