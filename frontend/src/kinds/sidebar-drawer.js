// AppShell narrower than 48rem (a phone, a window pulled in): the Sidebar leaves the row and becomes a drawer that the
// SidebarTrigger opens. It is a native popover, so Escape and a click outside close it and focus returns to the
// trigger. The page decides this alone: `collapsed` in Python stays what the wide window shows.

const SHELL_NARROW = 48; // rem, of the shell and not of the window: a preview of a phone is narrow in a wide window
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

/** Those of a shell inside this one (a preview) are its own. */
const shellTriggers = (shell) =>
  [...shell.querySelectorAll(".ui-sidebar-trigger")].filter((t) => t.closest(".ui-shell") === shell);

function shellSync(shell) {
  const bar = shell.querySelector(":scope > .ui-sidebar");
  const triggers = shellTriggers(shell);
  const opener = triggers.some((t) => !bar?.contains(t));
  // a bar that nothing can open stays where it is, unless the app has a BottomNav
  const nav = shell.querySelector(":scope > .ui-bottom-nav");
  const rem = Number.parseFloat(getComputedStyle(document.documentElement).fontSize);
  const narrow = shell.clientWidth < SHELL_NARROW * rem && (!bar || opener || !!nav);
  shell.classList.toggle("narrow", narrow);
  if (!bar) return;
  const drawer = narrow && opener;
  bar.classList.toggle("collapsed", !drawer && !!bar._node.p.collapsed);
  if (drawer !== bar.hasAttribute("popover")) {
    if (drawer) {
      bar.style.transition = "none"; // becoming a drawer is no closing: it must not slide out over the page
      bar.setAttribute("popover", "auto");
      bar.getBoundingClientRect(); // the shut state applies before the transition is back
      bar.style.transition = "";
    } else bar.removeAttribute("popover"); // an open one closes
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

/** The observer also runs before the first paint, so the shell never shows in the wrong shape. */
UI.watchShell = (shell) => new ResizeObserver(() => shell.isConnected && shellSync(shell)).observe(shell);
