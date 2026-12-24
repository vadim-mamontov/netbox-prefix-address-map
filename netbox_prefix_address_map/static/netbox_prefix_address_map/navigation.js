(() => {
  const {prefix, detail, map, add} = document.currentScript.dataset;
  for (const link of document.querySelectorAll(".page-tabs .nav-tabs a[href]")) {
    if (link.pathname === map) {
      const item = link.closest("li");
      if (item) item.parentElement.prepend(item);
    } else if (link.pathname === detail) {
      const url = new URL(link.href);
      url.searchParams.set("tab", "prefix");
      link.href = url.href;
    }
  }
  for (const icon of document.querySelectorAll("a.btn .mdi-content-copy")) {
    const link = icon.closest("a");
    if (link.pathname !== add) continue;
    const url = new URL(link.href);
    url.searchParams.set("prefix", prefix);
    link.href = url.href;
  }
})();
