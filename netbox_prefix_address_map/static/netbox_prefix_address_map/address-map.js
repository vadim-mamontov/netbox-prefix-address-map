(() => {
  "use strict";

  let contextMenu;
  let tooltip;
  let tooltipCell;
  const grid = document.querySelector("[data-zabbix-url]");
  if (grid && grid.querySelector("[data-zabbix-ip]")) {
    let busy = false;
    const refresh = async () => {
      if (busy || !grid.isConnected) return;
      busy = true;
      const controller = new AbortController();
      const timeout = setTimeout(() => controller.abort(), 55000);
      let statuses;
      try {
        const response = await fetch(grid.dataset.zabbixUrl, {
          cache: "no-store", signal: controller.signal, headers: {Accept: "application/json"}
        });
        if (response.ok) {
          const data = await response.json();
          if (data.reason !== "connector_lookup_failed") statuses = data.statuses;
        }
      } catch {
        // Mark existing indicators unknown until the next successful poll.
      } finally {
        clearTimeout(timeout);
        busy = false;
      }
      for (const cell of grid.querySelectorAll("[data-zabbix-ip]")) {
        let led = cell.querySelector(".pam-led");
        const result = statuses ? statuses[cell.dataset.zabbixIp] :
          (led ? ["unknown", "Refresh failed"] : null);
        let info = cell.dataset.baseInfo;
        if (result) {
          if (!led) {
            led = document.createElement("span");
            led.setAttribute("aria-hidden", "true");
            cell.prepend(led);
          }
          led.className = "pam-led pam-led-" + result[0];
          info += " · Zabbix: " + result[1];
        } else {
          led?.remove();
        }
        cell.dataset.tooltipInfo = info;
        cell.setAttribute("aria-label", info);
        if (tooltipCell === cell && tooltip) {
          tooltip.querySelector(".prefix-address-map-tooltip-info").textContent = info;
        }
      }
    };
    const timer = setInterval(() => {
      if (grid.isConnected) refresh();
      else clearInterval(timer);
    }, 60000);
  }

  function closeMenu() {
    if (contextMenu) {
      contextMenu.remove();
      contextMenu = null;
    }
  }

  function placeAtPointer(element, x, y) {
    // Measure from a stable starting point so a tooltip near the viewport edge
    // does not shrink to the remaining space before its final position is set.
    element.style.left = "4px";
    element.style.top = "4px";
    const rect = element.getBoundingClientRect();
    let left = x + 12;
    let top = y + 12;

    if (left + rect.width > window.innerWidth - 4) {
      left = x - rect.width - 12;
    }
    if (top + rect.height > window.innerHeight - 4) {
      top = y - rect.height - 12;
    }

    element.style.left = `${Math.max(4, Math.min(left, window.innerWidth - rect.width - 4))}px`;
    element.style.top = `${Math.max(4, Math.min(top, window.innerHeight - rect.height - 4))}px`;
  }

  function addMenuItem(label, url, newTab = false) {
    const link = document.createElement("a");
    link.textContent = label;
    link.setAttribute("role", "menuitem");
    if (url) {
      link.href = url;
      if (newTab) {
        link.target = "_blank";
        link.rel = "noopener noreferrer";
      }
    } else {
      link.setAttribute("aria-disabled", "true");
      link.tabIndex = -1;
      link.addEventListener("click", (event) => event.preventDefault());
    }
    contextMenu.append(link);
  }

  function showMenu(cell, x, y) {
    closeMenu();
    contextMenu = document.createElement("div");
    contextMenu.className = "prefix-address-map-context-menu";
    contextMenu.setAttribute("role", "menu");
    hideTooltip();
    if (cell.hasAttribute("data-prefix-context-menu")) {
      contextMenu.setAttribute("aria-label", "Prefix actions");
      addMenuItem("Clone", cell.dataset.cloneUrl);
      addMenuItem("Edit", cell.dataset.editUrl);
      addMenuItem("Delete", cell.dataset.deleteUrl);
    } else if (cell.hasAttribute("data-clone-url")) {
      contextMenu.setAttribute("aria-label", "Prefix actions");
      addMenuItem("Clone Previous Prefix", cell.dataset.cloneUrl);
    } else {
      contextMenu.setAttribute("aria-label", "IP address actions");
      addMenuItem("Edit IP", cell.dataset.editUrl);
      addMenuItem("Open device in new tab", cell.dataset.deviceUrl, true);
    }
    contextMenu.addEventListener("click", (event) => {
      if (event.target.closest("a[href]")) closeMenu();
    });
    document.body.append(contextMenu);
    placeAtPointer(contextMenu, x, y);
    contextMenu.querySelector("a[href]")?.focus();
  }

  function ensureTooltip() {
    if (tooltip) return tooltip;
    tooltip = document.createElement("div");
    tooltip.className = "prefix-address-map-tooltip";
    tooltip.setAttribute("role", "tooltip");
    const name = document.createElement("strong");
    name.className = "prefix-address-map-tooltip-name";
    const info = document.createElement("span");
    info.className = "prefix-address-map-tooltip-info";
    tooltip.append(name, info);
    document.body.append(tooltip);
    return tooltip;
  }

  function showTooltip(cell, x, y) {
    tooltipCell = cell;
    const name = cell.dataset.tooltipName;
    if (!name) return;
    const element = ensureTooltip();
    element.querySelector(".prefix-address-map-tooltip-name").textContent = name;
    element.querySelector(".prefix-address-map-tooltip-info").textContent = cell.dataset.tooltipInfo || "";
    element.classList.add("is-visible");
    placeAtPointer(element, x, y);
  }

  function hideTooltip() {
    tooltip?.classList.remove("is-visible");
  }

  document.addEventListener("contextmenu", (event) => {
    const cell = event.target.closest("[data-ip-context-menu], [data-clone-url]");
    if (!cell) return;
    event.preventDefault();
    showMenu(cell, event.clientX, event.clientY);
  });

  document.addEventListener("click", (event) => {
    if (contextMenu && !contextMenu.contains(event.target)) closeMenu();
  });

  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape") {
      closeMenu();
      hideTooltip();
    }
  });

  document.addEventListener("scroll", closeMenu, true);

  document.addEventListener("pointerover", (event) => {
    const cell = event.target.closest("[data-address-map-tooltip], [data-ip-context-menu]");
    if (cell) showTooltip(cell, event.clientX, event.clientY);
  });

  document.addEventListener("pointermove", (event) => {
    const cell = event.target.closest("[data-address-map-tooltip], [data-ip-context-menu]");
    if (cell && tooltip?.classList.contains("is-visible")) {
      placeAtPointer(tooltip, event.clientX, event.clientY);
    }
  });

  document.addEventListener("pointerout", (event) => {
    if (event.target.closest("[data-address-map-tooltip], [data-ip-context-menu]") && !event.relatedTarget?.closest?.("[data-address-map-tooltip], [data-ip-context-menu]")) {
      hideTooltip();
    }
  });

  document.addEventListener("focusin", (event) => {
    const cell = event.target.closest("[data-address-map-tooltip], [data-ip-context-menu]");
    if (cell) {
      const rect = cell.getBoundingClientRect();
      showTooltip(cell, rect.left + rect.width / 2, rect.top + rect.height / 2);
    }
  });

  document.addEventListener("focusout", (event) => {
    if (event.target.closest("[data-address-map-tooltip], [data-ip-context-menu]")) hideTooltip();
  });

  if ("ResizeObserver" in window) {
    const compactObserver = new ResizeObserver((entries) => {
      entries.forEach(({ target }) => {
        const compact = target.clientWidth < 160;
        const smallText = target.clientWidth < 90;
        const verticalText = target.clientWidth < 36;
        target.classList.toggle("is-compact", compact);
        target.classList.toggle("is-small-text", smallText);
        target.classList.toggle("is-vertical", verticalText);
        const label = target.querySelector("strong[data-compact-label]");
        if (label) {
          label.textContent = compact ? label.dataset.compactLabel : label.dataset.fullLabel;
        }
      });
    });
    document.querySelectorAll(".prefix-address-map-container-cell").forEach((cell) => compactObserver.observe(cell));
  }
})();

(() => {
  const layout = document.querySelector(".pam-layout");
  if (!layout) return;
  const tree = layout.querySelector("#pam-tree");
  const divider = layout.querySelector(".pam-divider");
  const cookie = document.cookie.split("; ").find(item => item.startsWith("pam_tree_width="));
  let preferred = Number(cookie?.split("=")[1]) || 300;
  let width;
  function resize(value) {
    const max = Math.max(180, layout.clientWidth - 434);
    width = Math.round(Math.max(180, Math.min(value, max)));
    layout.style.setProperty("--pam-width", width + "px");
    divider.setAttribute("aria-valuemin", 180);
    divider.setAttribute("aria-valuemax", max);
    divider.setAttribute("aria-valuenow", width);
  }
  function save() {
    preferred = width;
    document.cookie = "pam_tree_width=" + width + "; Max-Age=31536000; Path=/; SameSite=Lax";
  }
  divider.addEventListener("pointerdown", event => {
    if (event.button !== 0) return;
    event.preventDefault();
    divider.setPointerCapture(event.pointerId);
  });
  divider.addEventListener("pointermove", event => {
    if (divider.hasPointerCapture(event.pointerId))
      resize(event.clientX - layout.getBoundingClientRect().left - divider.offsetWidth / 2);
  });
  divider.addEventListener("pointerup", event => {
    if (divider.hasPointerCapture(event.pointerId)) save();
  });
  divider.addEventListener("keydown", event => {
    if (!["ArrowLeft", "ArrowRight"].includes(event.key)) return;
    event.preventDefault();
    resize(width + (event.key === "ArrowLeft" ? -16 : 16));
    save();
  });
  resize(preferred);
  let lastWidth = layout.clientWidth;
  new ResizeObserver(() => {
    if (layout.clientWidth !== lastWidth) {
      lastWidth = layout.clientWidth;
      resize(preferred);
    }
  }).observe(layout);
  const current = tree.querySelector(".is-current");
  const pane = tree.querySelector(".card-body");
  if (current) pane.scrollTop += current.getBoundingClientRect().top - pane.getBoundingClientRect().top - pane.clientHeight / 2;
  if (layout.clientWidth < 640) tree.open = false;
})();

(() => {
  const tree = document.querySelector("#pam-tree");
  const input = tree?.querySelector(".pam-tree-search input");
  if (!input) return;
  const status = tree.querySelector("[role=status]");
  const pane = tree.querySelector("#pam-tree-results");
  const groups = [...pane.querySelectorAll("section")];
  const entries = [...pane.querySelectorAll("a")].map(link => ({
    link,
    row: link.closest("li"),
    group: link.closest("section"),
    text: link.title.toLowerCase()
  }));
  const branches = [...pane.querySelectorAll("details")];
  let saved;

  function search() {
    const query = input.value.trim().toLowerCase();
    if (!query && !saved) return;
    if (!saved) {
      saved = { top: pane.scrollTop, open: new Set(branches.filter(b => b.open)) };
    }
    const visible = new Set();
    let count = 0;
    for (const entry of entries) {
      const match = !!query && entry.text.includes(query);
      entry.link.classList.toggle("pam-match", match);
      if (!match) continue;
      count++;
      visible.add(entry.group);
      let row = entry.row;
      while (row && !visible.has(row)) {
        visible.add(row);
        const branch = row.closest("details.prefix-address-map-tree-node");
        if (!branch) break;
        visible.add(branch);
        row = branch.parentElement;
      }
    }
    for (const {row} of entries) row.hidden = !!query && !visible.has(row);
    for (const group of groups) group.hidden = !!query && !visible.has(group);
    for (const branch of branches) branch.open = query ? visible.has(branch) : saved.open.has(branch);
    status.textContent = !query ? "" : count === 0 ? "No matching prefixes" :
      count + (count === 1 ? " match" : " matches");
    pane.scrollTop = query ? 0 : saved.top;
    if (!query) saved = null;
  }

  input.addEventListener("input", search);
  input.addEventListener("keydown", event => {
    if (event.key === "Enter") event.preventDefault();
    if (event.key === "Escape") {
      event.preventDefault();
      input.value = "";
      search();
    }
  });
})();
