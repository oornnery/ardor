// AppShell in a narrow window (a phone, a window pulled in): the Sidebar leaves the row and becomes a drawer that the
// SidebarTrigger opens. It is a native popover, so Escape and a click outside close it and focus returns to the
// trigger. The page decides this alone: `collapsed` in Python stays what the wide window shows.

const SHELL_NARROW = matchMedia("(max-width: 47.99rem)");
let shellSyncing = false;

/** After the nodes of this turn are in the page: the bar and its trigger arrive in any order. */
UI.syncShells = () => {
  if (shellSyncing) return;
  shellSyncing = true;
  queueMicrotask(() => {
    shellSyncing = false;
    for (const shell of document.querySelectorAll(".ui-shell")) shellSync(shell);
  });
};

const shellTriggers = (shell) => [...shell.querySelectorAll(".ui-sidebar-trigger")];

function shellSync(shell) {
  const bar = shell.querySelector(":scope > .ui-sidebar");
  const triggers = shellTriggers(shell);
  const opener = triggers.some((t) => !bar?.contains(t));
  // a bar that nothing can open stays where it is
  const narrow = SHELL_NARROW.matches && (!bar || opener);
  shell.classList.toggle("narrow", narrow);
  if (!bar) return;
  const drawer = narrow && opener;
  bar.classList.toggle("collapsed", !drawer && !!bar._node.p.collapsed);
  if (drawer !== bar.hasAttribute("popover")) {
    if (drawer) bar.setAttribute("popover", "auto");
    else bar.removeAttribute("popover"); // an open one closes
  }
  for (const trigger of triggers) {
    trigger.popoverTargetElement = drawer ? bar : null; // the browser opens and closes it
    sidebarExpanded(trigger, bar);
  }
}

function sidebarExpanded(trigger, bar) {
  const open = bar.hasAttribute("popover") ? bar.matches(":popover-open") : !trigger._node.p.collapsed;
  trigger.setAttribute("aria-expanded", String(open));
}

UI.sidebarDrawer = (bar) => {
  bar.addEventListener("click", (ev) => {
    if (bar.hasAttribute("popover") && ev.target.closest(".ui-nav-item")) bar.hidePopover(); // the page was chosen
  });
  bar.addEventListener("toggle", (ev) => {
    if (ev.target !== bar) return;
    const shell = bar.closest(".ui-shell");
    if (shell) for (const trigger of shellTriggers(shell)) sidebarExpanded(trigger, bar);
    if (ev.newState === "open") bar.querySelector(".ui-nav-item.active, .ui-nav-item")?.focus();
  });
};

SHELL_NARROW.addEventListener("change", UI.syncShells);
