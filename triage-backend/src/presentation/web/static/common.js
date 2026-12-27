"use strict";
const $ = (id) => document.getElementById(id);
const REPO = "https://github.com/DharmikGohil/zephyr-triage-agent";
const calm = matchMedia("(prefers-reduced-motion: reduce)");

function make(tag, text, cls) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (cls) node.className = cls;
  return node;
}
const plain = (label) => label.replace(/^(area|platform): /, "");

/* Every link to another site opens in a new tab, and says so to screen readers. */
function outside(a) {
  a.target = "_blank";
  a.rel = "noopener noreferrer";
  if (!a.querySelector(".sr")) a.append(make("span", " (opens in a new tab)", "sr"));
  return a;
}
function link(text, url) {
  const a = make("a", text);
  if (/^https:\/\//.test(url)) { a.href = url; outside(a); }
  return a;
}
document.addEventListener("DOMContentLoaded", () => document.querySelectorAll('a[href^="https://"]').forEach(outside));
