(() => {
  const menu = document.querySelector("aside.navbar-vertical #sidebar-menu");
  if (!menu) return;
  const sidebar = menu.closest("aside");
  const button = document.createElement("button");
  button.type = "button";
  button.className = "btn btn-ghost-secondary pam-nav-toggle";
  button.setAttribute("aria-controls", "sidebar-menu");
  const icon = document.createElement("i");
  icon.setAttribute("aria-hidden", "true");
  button.append(icon);
  sidebar.querySelector(".navbar-brand").before(button);
  let mini = document.cookie.split("; ").includes("pam_mini=1");
  const desktop = matchMedia("(min-width: 992px)");
  function display(compact) {
    document.body.classList.toggle("pam-mini", compact);
    button.title = compact ? "Expand navigation" : "Collapse navigation";
    button.setAttribute("aria-label", button.title);
    button.setAttribute("aria-expanded", String(!compact));
    icon.className = compact ? "mdi mdi-menu-open mdi-flip-h" : "mdi mdi-menu-open";
  }
  button.addEventListener("click", () => {
    mini = !document.body.classList.contains("pam-mini");
    display(mini);
    document.cookie = "pam_mini=" + Number(mini) + "; Max-Age=31536000; Path=/; SameSite=Lax";
  });
  for (const heading of menu.querySelectorAll("button.dropdown-toggle")) {
    heading.title = heading.getAttribute("aria-label");
    heading.addEventListener("click", event => {
      if (!desktop.matches || !document.body.classList.contains("pam-mini")) return;
      display(false);
      if (heading.getAttribute("aria-expanded") === "true") event.stopPropagation();
      requestAnimationFrame(() => heading.scrollIntoView({block: "nearest"}));
    }, true);
  }
  document.addEventListener("click", event => {
    if (mini && !sidebar.contains(event.target)) display(true);
  });
  document.addEventListener("keydown", event => {
    if (mini && event.key === "Escape") display(true);
  });
  display(mini);
})();
