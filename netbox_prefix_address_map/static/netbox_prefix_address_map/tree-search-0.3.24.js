(() => {
  const tree = document.querySelector("#pam-tree");
  const input = tree?.querySelector(".pam-prefix-search input");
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

  input.disabled = false;
  status.textContent = "";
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
