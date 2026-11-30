ARG NETBOX_IMAGE=docker.io/netboxcommunity/netbox:v4.7-5.1.2
FROM ${NETBOX_IMAGE}

COPY . /tmp/netbox-prefix-address-map
USER root
RUN /usr/local/bin/uv pip install --python /opt/netbox/venv/bin/python /tmp/netbox-prefix-address-map \
    && mkdir -p /opt/netbox/netbox/static/netbox_prefix_address_map \
    && cp /tmp/netbox-prefix-address-map/netbox_prefix_address_map/static/netbox_prefix_address_map/address-map.css \
        /opt/netbox/netbox/static/netbox_prefix_address_map/address-map.css \
    && cp /tmp/netbox-prefix-address-map/netbox_prefix_address_map/static/netbox_prefix_address_map/address-map.js \
        /opt/netbox/netbox/static/netbox_prefix_address_map/address-map.js \
    && rm -rf /tmp/netbox-prefix-address-map
USER netbox:root
