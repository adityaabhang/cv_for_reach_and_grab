"use strict";
const stage = document.getElementById("stage");
const slides = [...document.querySelectorAll(".slide")];
const notes = document.getElementById("notes");
const prog = document.getElementById("prog");
let cur = 0;

for (let i = 0; i < 7; i++) prog.append(document.createElement("i"));
slides.forEach((s, i) => {
  const f = document.createElement("div");
  f.className = "foot";
  const a = document.createElement("span"), b = document.createElement("span");
  a.className = "src";
  a.textContent = s.dataset.src ? "Evidence: " + s.dataset.src : "";
  b.textContent = `${i + 1} / ${slides.length}`;
  f.append(a, b);
  s.append(f);
});

// print/PDF fallback: every video gets its poster as a still image
document.querySelectorAll("video").forEach(v => {
  const img = document.createElement("img");
  img.className = "poster";
  img.src = v.getAttribute("poster");
  img.alt = "video still";
  v.after(img);
});

const NS = "http://www.w3.org/2000/svg";
function el(parent, name, attrs, text) {
  const n = document.createElementNS(NS, name);
  for (const k in attrs) n.setAttribute(k, attrs[k]);
  if (text !== undefined) n.textContent = text;
  parent.append(n);
  return n;
}
const COLOR = { ours: "var(--ours)", base: "var(--base)", fail: "var(--fail)" };
document.querySelectorAll("[data-bars]").forEach(box => {
  const rows = JSON.parse(box.dataset.bars);
  const W = +box.dataset.w || 1200, labelW = 320, valueW = 230, rowH = +box.dataset.row || 110, barH = rowH * 0.6;
  const svg = el(box, "svg", { width: W, height: rowH * rows.length, role: "img" });
  rows.forEach(([label, value, max, cls, text], i) => {
    const y = i * rowH + (rowH - barH) / 2, full = W - labelW - valueW, w = full * value / max;
    el(svg, "rect", { x: labelW, y, width: full, height: barH, rx: 4, fill: "#141414" });
    if (value > 0) el(svg, "rect", { x: labelW, y, width: w, height: barH, rx: 4, fill: COLOR[cls] });
    el(svg, "text", { x: labelW - 24, y: y + barH / 2 + 10, "text-anchor": "end", "font-size": 30 }, label);
    el(svg, "text", { x: labelW + full + 24, y: y + barH / 2 + 13, "font-size": 40, "font-weight": 700 }, text);
    svg.append(el(svg, "title", {}, `${label}: ${text}`));
  });
});

function fit() {
  const k = Math.min(innerWidth / 1600, innerHeight / 900);
  stage.style.transform = `scale(${k}) translate(-800px, -450px)`;
}

function show(n) {
  cur = Math.max(0, Math.min(slides.length - 1, n));
  slides.forEach((s, i) => s.classList.toggle("on", i === cur));
  document.querySelectorAll("video").forEach(v => v.pause());
  slides[cur].querySelectorAll("video").forEach(v => { v.currentTime = 0; v.play().catch(() => {}); });
  const a = slides[cur].querySelector("aside.notes");
  notes.textContent = a ? a.textContent.trim() : "";
  const sec = +slides[cur].dataset.sec;
  [...prog.children].forEach((c, i) => { c.className = sec === 8 ? "" : (i === sec - 1 ? "cur" : (i < sec - 1 ? "done" : "")); });
  history.replaceState(null, "", `#${cur + 1}`);
}

addEventListener("keydown", e => {
  if (e.ctrlKey || e.metaKey || e.altKey) return;
  const k = e.key;
  if (["ArrowRight", "ArrowDown", "PageDown", " ", "Enter"].includes(k)) { e.preventDefault(); show(cur + 1); }
  else if (["ArrowLeft", "ArrowUp", "PageUp", "Backspace"].includes(k)) { e.preventDefault(); show(cur - 1); }
  else if (k === "Home") show(0);
  else if (k === "End") show(slides.length - 1);
  else if (k === "n" || k === "N") notes.classList.toggle("on");
  else if (k === "f" || k === "F") {
    if (document.fullscreenElement) document.exitFullscreen(); else document.documentElement.requestFullscreen();
  }
});

addEventListener("click", e => {
  if (e.target.closest("#notes")) return;
  const v = e.target.closest("video");
  if (v) { v.paused ? v.play() : v.pause(); return; }
  show(cur + 1);
});

addEventListener("resize", fit);
addEventListener("hashchange", () => show((parseInt(location.hash.slice(1), 10) || 1) - 1));
fit();
show((parseInt(location.hash.slice(1), 10) || 1) - 1);
