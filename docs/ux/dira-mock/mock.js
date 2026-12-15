const q = new URLSearchParams(location.search);
const app = document.querySelector(".app");
const sb = document.getElementById("sidebar");
const collapseBtn = document.getElementById("collapse-btn");
const menuBtn = document.getElementById("menu-btn");
const themeBtn = document.getElementById("theme-btn");
const KEY = "mosaic.sidebar";

function setSidebar(state) {
  app.dataset.sidebar = state;
  const exp = state === "expanded";
  collapseBtn.setAttribute("aria-expanded", String(exp));
  collapseBtn.setAttribute("aria-label", exp ? "Collapse sidebar" : "Expand sidebar");
  collapseBtn.dataset.tip = (exp ? "Collapse sidebar" : "Expand sidebar") + "  [";
  try { localStorage.setItem(KEY, state); } catch { /* storage blocked: keep in memory only */ }
}
function stored() { try { return localStorage.getItem(KEY); } catch { return null; } }
function setTheme(t) {
  document.documentElement.dataset.theme = t;
  const next = t === "dark" ? "light" : "dark";
  themeBtn.setAttribute("aria-label", `Switch to ${next} theme`);
  themeBtn.dataset.tip = `Switch to ${next} theme`;
  themeBtn.querySelector(".sb-text").textContent = `${next[0].toUpperCase()}${next.slice(1)} theme`;
}
const focusables = () => [...sb.querySelectorAll("a,button")].filter((el) => el.offsetParent !== null);
function openDrawer() {
  app.classList.add("drawer-open"); app.dataset.sidebar = "expanded";
  menuBtn.setAttribute("aria-expanded", "true"); focusables()[0]?.focus();
}
function closeDrawer() {
  app.classList.remove("drawer-open"); menuBtn.setAttribute("aria-expanded", "false"); menuBtn.focus();
}

const isDesktop = matchMedia("(min-width: 1024px)").matches;
setSidebar(q.get("state") === "collapsed" ? "collapsed" : q.get("state") === "expanded" ? "expanded" : isDesktop ? (stored() ?? "expanded") : "collapsed");
setTheme(q.get("theme") === "dark" ? "dark" : "light");
if (q.get("state") === "tablet-open") app.dataset.sidebar = "expanded";
if (q.get("state") === "drawer") openDrawer();
if (q.get("tip")) document.querySelector(`[data-tip="${q.get("tip")}"]`)?.classList.add("show-tip");

collapseBtn.addEventListener("click", () => setSidebar(app.dataset.sidebar === "expanded" ? "collapsed" : "expanded"));
themeBtn.addEventListener("click", () => setTheme(document.documentElement.dataset.theme === "dark" ? "light" : "dark"));
menuBtn.addEventListener("click", openDrawer);
document.querySelector(".scrim").addEventListener("click", closeDrawer);
document.querySelector(".sb-close").addEventListener("click", closeDrawer);
document.addEventListener("keydown", (e) => {
  if (e.key === "Escape" && app.classList.contains("drawer-open")) closeDrawer();
  if (e.key === "Tab" && app.classList.contains("drawer-open")) {
    const f = focusables(), first = f[0], last = f[f.length - 1];
    if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last.focus(); }
    else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus(); }
  }
  const typing = /^(INPUT|TEXTAREA|SELECT)$/.test(e.target.tagName) || e.target.isContentEditable;
  if (e.key === "[" && !typing && !e.ctrlKey && !e.metaKey && !e.altKey) setSidebar(app.dataset.sidebar === "expanded" ? "collapsed" : "expanded");
});
