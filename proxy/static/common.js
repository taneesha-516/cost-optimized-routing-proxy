// =====================================================================
// Helpers shared by client.html and admin.html
// =====================================================================

const $ = (id) => document.getElementById(id);
const SVG_NS = "http://www.w3.org/2000/svg";
const REDUCED_MOTION = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

// Shades used to tell tiers apart in charts (no colour, just grey levels).
const SHADES = { cheap: "#ffffff", balanced: "#a8a8a8", flagship: "#5f5f5f", cache: "url(#dots)" };

// Costs are tiny (like $0.0000355), so show enough decimals to see them.
function usd(x) {
  if (!x) return "$0";
  if (Math.abs(x) >= 0.01) return "$" + x.toFixed(4);
  return "$" + x.toFixed(8).replace(/0+$/, "");
}
// Short money labels for chart axes, e.g. $0.00077
const usdShort = (x) => (x ? "$" + Number(x.toPrecision(2)) : "$0");
const fmt = (n) => Math.round(n).toLocaleString();

// Create an HTML element. Text is always set as text, never parsed as HTML,
// so model answers and prompts can't inject anything into the page.
function make(tag, cls, text) {
  const node = document.createElement(tag);
  if (cls) node.className = cls;
  if (text !== undefined) node.textContent = text;
  return node;
}

// Create an SVG element with attributes in one line.
function svgEl(tag, attrs = {}, parent) {
  const node = document.createElementNS(SVG_NS, tag);
  for (const [k, v] of Object.entries(attrs)) node.setAttribute(k, v);
  if (parent) parent.appendChild(node);
  return node;
}

// A pixel square marking a tier (or the cache).
function tierSquare(route) {
  return make("span", `sq ${route}`);
}

async function getJSON(url, options) {
  const res = await fetch(url, options);
  const body = await res.json().catch(() => ({}));
  if (!res.ok) {
    const d = body.detail;
    throw new Error(typeof d === "string" ? d : d ? JSON.stringify(d) : `${res.status} ${res.statusText}`);
  }
  return body;
}

// Animate a number from its last shown value to a new one.
function countTo(node, target, format) {
  const start = Number(node.dataset.v || 0);
  node.dataset.v = target;
  if (REDUCED_MOTION) { node.textContent = format(target); return; }
  const t0 = performance.now();
  const step = (now) => {
    const p = Math.min(1, (now - t0) / 800);
    node.textContent = format(start + (target - start) * (1 - Math.pow(1 - p, 3)));
    if (p < 1) requestAnimationFrame(step);
  };
  requestAnimationFrame(step);
}

// Shrink a big number's font until it fits its box on one line.
function fitText(node, maxPx) {
  node.style.fontSize = maxPx ? maxPx + "px" : "";
  let size = parseFloat(getComputedStyle(node).fontSize);
  while (node.scrollWidth > node.clientWidth && size > 14) {
    size -= 2;
    node.style.fontSize = size + "px";
  }
}

// ---------------------------------------------------------------------
// Menu: the MENU button opens a full-screen list of pages.
// ---------------------------------------------------------------------
function setupMenu() {
  const btn = $("menu-btn");
  const menu = $("menu");
  if (!btn || !menu) return;
  const links = menu.querySelectorAll("a");
  const setOpen = (open) => {
    btn.setAttribute("aria-expanded", String(open));
    menu.classList.toggle("open", open);
    menu.inert = !open; // hidden menu links can't be tabbed to
    document.body.style.overflow = open ? "hidden" : "";
    if (open) links[0]?.focus(); else btn.focus();
  };
  menu.inert = true;
  btn.addEventListener("click", () => setOpen(btn.getAttribute("aria-expanded") !== "true"));
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && menu.classList.contains("open")) setOpen(false);
  });
  // Mark the current page in the menu.
  links.forEach((a) => { if (a.getAttribute("href") === location.pathname) a.setAttribute("aria-current", "page"); });
}

// ---------------------------------------------------------------------
// Sections fade in once, the first time they scroll into view.
// ---------------------------------------------------------------------
function setupReveal() {
  const items = document.querySelectorAll(".reveal");
  if (REDUCED_MOTION || !("IntersectionObserver" in window)) {
    items.forEach((n) => n.classList.add("shown"));
    return;
  }
  const io = new IntersectionObserver((entries) => {
    for (const e of entries) if (e.isIntersecting) { e.target.classList.add("shown"); io.unobserve(e.target); }
  }, { threshold: 0.12 });
  items.forEach((n) => io.observe(n));
}

document.addEventListener("DOMContentLoaded", () => { setupMenu(); setupReveal(); });
