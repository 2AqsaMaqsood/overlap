"use strict";

const $ = (id) => document.getElementById(id);

// All user text goes in through textContent, so a file name or essay can never run as HTML.
function el(tag, props = {}, ...children) {
  const node = Object.assign(document.createElement(tag), props);
  node.append(...children);
  return node;
}
function svg(tag, attrs = {}, ...children) {
  const node = document.createElementNS("http://www.w3.org/2000/svg", tag);
  for (const [key, value] of Object.entries(attrs)) node.setAttribute(key, value);
  node.append(...children);
  return node;
}

const state = {
  files: [],      // {name, text} waiting to be compared
  run: null,      // snapshot of what the current results were built from
  result: null,
  threshold: 30,
  view: "list",
};

const short = (name) => name.replace(/\.txt$/i, "");
const plural = (n, word) => `${n} ${word}${n === 1 ? "" : "s"}`;
const level = (p) =>
  p.similarity > state.threshold ? "flag" : p.containment > state.threshold ? "partial" : "clear";

async function post(url, body) {
  let response;
  try {
    response = await fetch(url, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
  } catch {
    throw new Error("Cannot reach Overlap. Check that run.py is still running, then try again.");
  }
  const data = await response.json();
  if (!response.ok) throw new Error(data.error);
  return data;
}

/* ---------- adding files ---------- */

async function decode(file) {
  const bytes = new Uint8Array(await file.arrayBuffer());
  if (bytes[0] === 0xff && bytes[1] === 0xfe) return new TextDecoder("utf-16le").decode(bytes);
  if (bytes[0] === 0xfe && bytes[1] === 0xff) return new TextDecoder("utf-16be").decode(bytes);
  try {
    return new TextDecoder("utf-8", { fatal: true }).decode(bytes);
  } catch {
    return new TextDecoder("windows-1252").decode(bytes);
  }
}

function uniqueName(name) {
  const taken = new Set(state.files.map((f) => f.name));
  let candidate = name;
  for (let n = 2; taken.has(candidate); n++) candidate = `${short(name)} (${n}).txt`;
  return candidate;
}

async function addFiles(files) {
  const texts = files.filter((f) => /\.txt$/i.test(f.name));
  const skipped = files.length - texts.length;
  for (const file of texts) {
    const text = await decode(file);
    if (state.files.some((f) => f.name === file.name && f.text === text)) continue;
    state.files.push({ name: uniqueName(file.name), text });
  }
  $("error").textContent = skipped
    ? `Skipped ${plural(skipped, "file")}. Only .txt files can be compared; save Word documents as plain text first.`
    : "";
  renderChips();
}

function renderChips() {
  $("chips").replaceChildren(...state.files.map((file, i) => {
    const remove = el("button", { type: "button", textContent: "×", ariaLabel: `Remove ${file.name}` });
    remove.onclick = () => { state.files.splice(i, 1); renderChips(); };
    return el("li", {}, file.name, remove);
  }));
  const n = state.files.length;
  $("file-count").textContent = n === 0 ? "" : n === 1 ? "1 file added. Add at least one more." : `${n} files added.`;
  $("run").disabled = n < 2;
}

// A dropped folder: take its top-level files only, the same as the command line does.
async function droppedFiles(transfer) {
  const entries = [...transfer.items].map((i) => i.webkitGetAsEntry?.()).filter(Boolean);
  if (!entries.some((e) => e.isDirectory)) return [...transfer.files];
  const toFile = (entry) => new Promise((ok, fail) => entry.file(ok, fail));
  const found = [];
  for (const entry of entries) {
    if (entry.isFile) { found.push(await toFile(entry)); continue; }
    const reader = entry.createReader();
    for (;;) {
      const batch = await new Promise((ok, fail) => reader.readEntries(ok, fail));
      if (!batch.length) break;
      for (const child of batch) if (child.isFile) found.push(await toFile(child));
    }
  }
  return found;
}

/* ---------- running a check ---------- */

async function runCheck() {
  const button = $("run");
  const run = { documents: [...state.files], k: Number($("k").value), template: $("template").value };
  button.disabled = true;
  button.textContent = "Comparing…";
  $("error").textContent = "";
  try {
    state.result = await post("/api/analyze", run);
    state.run = run;
    $("search").value = "";
    showScreen(true);
    render();
    $("headline").focus({ preventScroll: true });
    window.scrollTo(0, 0);
  } catch (error) {
    $("error").textContent = error.message;
  } finally {
    button.textContent = "Compare submissions";
    button.disabled = state.files.length < 2;
  }
}

async function loadSample() {
  $("error").textContent = "";
  try {
    const data = await (await fetch("/api/sample")).json();
    state.files = data.documents;
    $("template").value = data.template;
    renderChips();
    await runCheck();
  } catch {
    $("error").textContent = "The sample class could not be loaded. Check that run.py is still running.";
  }
}

function showScreen(results) {
  $("start").hidden = results;
  $("results").hidden = !results;
  $("new-check").hidden = !results;
}

/* ---------- results ---------- */

function render() {
  const { documents, pairs, k } = state.result;
  const flagged = pairs.filter((p) => level(p) === "flag").length;
  const partial = pairs.filter((p) => level(p) === "partial").length;
  $("headline").textContent =
    flagged ? `${plural(flagged, "pair")} ${flagged === 1 ? "needs" : "need"} your review`
    : partial ? `No pair is above ${state.threshold}%, but some share passages`
    : "No pairs stand out";
  const tooShort = documents.filter((d) => d.shingles === 0).map((d) => short(d.name));
  $("subline").textContent =
    `${plural(documents.length, "document")}, ${plural(pairs.length, "pair")} compared using ${k}-word shingles. ` +
    `${plural(partial, "other pair")} ${partial === 1 ? "has" : "have"} a copied section worth a look.` +
    (tooShort.length ? ` Nothing left to compare in: ${tooShort.join(", ")}.` : "") +
    " A score shows shared wording; you decide whether it is plagiarism.";
  renderList();
  renderHeat();
  renderMap();
}

function renderList() {
  const { documents, pairs } = state.result;
  const query = $("search").value.trim().toLowerCase();
  const rows = [];
  pairs.forEach((pair, i) => {
    const a = documents[pair.a].name, b = documents[pair.b].name;
    if (query && !a.toLowerCase().includes(query) && !b.toLowerCase().includes(query)) return;
    const kind = level(pair);
    const fill = el("i");
    fill.style.width = `${pair.similarity}%`;
    const mark = el("b");
    mark.style.left = `${state.threshold}%`;
    const row = el("button", { type: "button", className: `pair ${kind}` },
      el("span", { className: "rank", textContent: i + 1 }),
      el("span", { className: "names" }, el("span", { textContent: short(a) }), el("span", { textContent: short(b) })),
      el("span", { className: "meter" }, fill, mark),
      el("span", { className: "pct", textContent: `${pair.similarity.toFixed(1)}%` }),
      el("span", { className: "status" },
        kind === "flag" ? "Needs review" : kind === "partial" ? "Shared passage" : "Below threshold",
        el("small", { textContent: `${pair.containment.toFixed(1)}% of shorter text` })),
    );
    row.onclick = () => openCompare(pair);
    rows.push(el("li", {}, row));
  });
  $("pairs").replaceChildren(...(rows.length ? rows : [el("li", { className: "empty", textContent: "No file name matches that search." })]));
}

function renderHeat() {
  const { documents, pairs } = state.result;
  const table = $("heat");
  if (documents.length > 60) {
    table.replaceChildren(el("caption", { textContent: "The heatmap is shown for up to 60 documents. Use the ranked list." }));
    return;
  }
  const lookup = new Map(pairs.map((p) => [`${p.a}-${p.b}`, p]));
  const head = el("tr", {}, el("td"));
  documents.forEach((d) => head.append(el("th", { scope: "col", textContent: short(d.name) })));
  const body = el("tbody");
  documents.forEach((d, row) => {
    const tr = el("tr", {}, el("th", { scope: "row", textContent: short(d.name), title: d.name }));
    documents.forEach((other, col) => {
      if (row === col) { tr.append(el("td")); return; }
      const pair = lookup.get(`${Math.min(row, col)}-${Math.max(row, col)}`);
      const cell = el("button", {
        type: "button",
        textContent: Math.round(pair.similarity),
        title: `${d.name} and ${other.name}: ${pair.similarity}%`,
        ariaLabel: `${d.name} and ${other.name}, ${pair.similarity} percent`,
        className: [pair.similarity > 55 ? "strong" : "", level(pair) === "flag" ? "over" : ""].join(" "),
      });
      cell.style.setProperty("--mix", `${pair.similarity}%`);
      cell.onclick = () => openCompare(pair);
      tr.append(el("td", {}, cell));
    });
    body.append(tr);
  });
  table.replaceChildren(el("thead", {}, head), body);
}

function renderMap() {
  const { documents, pairs } = state.result;
  if (documents.length > 40) {
    $("map").replaceChildren(el("p", { className: "hint", textContent: "The map is shown for up to 40 documents. Use the ranked list." }));
    return;
  }
  const W = 900, H = 600, R = 220;
  const at = documents.map((_, i) => {
    const angle = (2 * Math.PI * i) / documents.length - Math.PI / 2;
    return { x: W / 2 + R * 1.25 * Math.cos(angle), y: H / 2 + R * Math.sin(angle), cos: Math.cos(angle) };
  });
  const root = svg("svg", { viewBox: `0 0 ${W} ${H}`, role: "group", "aria-label": "Documents and the wording they share" });
  const flaggedDocs = new Set();
  // weakest first, so important lines sit on top
  [...pairs].reverse().filter((p) => p.shared > 0).forEach((pair) => {
    const kind = level(pair);
    if (kind === "flag") flaggedDocs.add(pair.a).add(pair.b);
    const p = at[pair.a], q = at[pair.b];
    const line = { x1: p.x, y1: p.y, x2: q.x, y2: q.y };
    const label = `${documents[pair.a].name} and ${documents[pair.b].name}: ${pair.similarity}%`;
    const group = svg("g", { class: "link", tabindex: "0", role: "button", "aria-label": label },
      svg("title", {}, label),
      svg("line", { ...line, class: `edge ${kind === "clear" ? "low" : kind}`, "stroke-width": 2 + pair.similarity / 12 }),
      svg("line", { ...line, class: "hit" }));
    group.addEventListener("click", () => openCompare(pair));
    group.addEventListener("keydown", (e) => {
      if (e.key === "Enter" || e.key === " ") { e.preventDefault(); openCompare(pair); }
    });
    root.append(group);
  });
  documents.forEach((d, i) => {
    const { x, y, cos } = at[i];
    const anchor = cos > 0.25 ? "start" : cos < -0.25 ? "end" : "middle";
    const tx = x + (anchor === "start" ? 20 : anchor === "end" ? -20 : 0);
    const ty = anchor === "middle" ? y + (y < H / 2 ? -22 : 34) : y + 5;
    const name = short(d.name);
    root.append(
      svg("circle", { cx: x, cy: y, r: 11, class: flaggedDocs.has(i) ? "flag" : "" }),
      svg("text", { x: tx, y: ty, "text-anchor": anchor }, name.length > 22 ? `${name.slice(0, 21)}…` : name));
  });
  $("map").replaceChildren(root);
}

function setView(view) {
  state.view = view;
  document.querySelectorAll(".tabs button").forEach((b) => b.setAttribute("aria-pressed", b.dataset.view === view));
  for (const name of ["list", "heat", "map"]) $(`view-${name}`).hidden = name !== view;
}

/* ---------- side by side ---------- */

let passages = [];
let current = -1;

function fillDoc(side, data) {
  const box = $(`doc-${side}`);
  const nodes = [];
  let from = 0;
  data.passages.forEach((p, i) => {
    const mark = el("mark", { id: `${side}-${i}`, textContent: data.text.slice(p.start, p.end), title: `${p.words} words in common. Select to find them in the other document.` });
    mark.onclick = () => focusPassage(side, i);
    nodes.push(data.text.slice(from, p.start), mark);
    from = p.end;
  });
  nodes.push(data.text.slice(from));
  box.replaceChildren(...nodes);
  $(`name-${side}`).textContent = data.name;
  box.scrollTop = 0;
}

function focusPassage(side, index) {
  const other = side === "a" ? "b" : "a";
  const link = passages[side === "a" ? 0 : 1][index].link;
  document.querySelectorAll(".doc mark.active").forEach((m) => m.classList.remove("active"));
  for (const [s, i] of [[side, index], [other, link]]) {
    const mark = $(`${s}-${i}`);
    if (!mark) continue;
    mark.classList.add("active");
    const box = $(`doc-${s}`);
    box.scrollTo({ top: mark.offsetTop - box.clientHeight / 3, behavior: "smooth" });
  }
  if (side === "a") current = index;
}

function step(by) {
  const n = passages[0]?.length;
  if (n) focusPassage("a", current < 0 ? (by > 0 ? 0 : n - 1) : (current + by + n) % n);
}

async function openCompare(pair) {
  const { documents, k, template } = state.run;
  try {
    const data = await post("/api/compare", { a: documents[pair.a], b: documents[pair.b], k, template });
    passages = [data.a.passages, data.b.passages];
    current = -1;
    $("compare-title").textContent = `${data.similarity.toFixed(1)}% similar`;
    $("compare-formula").textContent = data.shared
      ? `Jaccard: ${data.shared} shared shingles ÷ ${data.union} different shingles in total. ${data.containment.toFixed(1)}% of the shorter text also appears in the other.`
      : "These two documents share no shingles.";
    fillDoc("a", data.a);
    fillDoc("b", data.b);
    $("prev").disabled = $("next").disabled = !data.a.passages.length;
    if (!$("compare").open) $("compare").showModal();
  } catch (error) {
    alert(error.message);
  }
}

/* ---------- export ---------- */

function downloadCsv() {
  const { documents, pairs } = state.result;
  const cell = (value) => {
    let text = String(value);
    if (/^[=+\-@\t]/.test(text)) text = `'${text}`; // block spreadsheet formulas
    return `"${text.replace(/"/g, '""')}"`;
  };
  const rows = [["rank", "document_a", "document_b", "similarity_percent", "containment_percent", "shared_shingles", "flagged"]];
  pairs.forEach((p, i) => rows.push([i + 1, documents[p.a].name, documents[p.b].name, p.similarity, p.containment, p.shared, level(p) === "flag" ? "yes" : "no"]));
  const blob = new Blob(["﻿" + rows.map((r) => r.map(cell).join(",")).join("\r\n")], { type: "text/csv" });
  const link = el("a", { href: URL.createObjectURL(blob), download: "overlap-report.csv" });
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 1000);
}

/* ---------- wiring ---------- */

function setTheme(theme) {
  document.documentElement.dataset.theme = theme;
  $("theme").textContent = theme === "dark" ? "Light mode" : "Dark mode";
}
let saved = null;
try { saved = localStorage.getItem("overlap-theme"); } catch { /* storage blocked */ }
setTheme(saved || (matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light"));
$("theme").onclick = () => {
  const next = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
  setTheme(next);
  try { localStorage.setItem("overlap-theme", next); } catch { /* storage blocked */ }
};

for (const id of ["pick-files", "pick-folder"]) {
  $(id).onchange = (event) => {
    // For a folder pick, skip files inside sub-folders.
    const files = [...event.target.files].filter((f) => f.webkitRelativePath.split("/").length <= 2);
    event.target.value = "";
    addFiles(files);
  };
}
const drop = $("drop");
for (const type of ["dragover", "drop"]) window.addEventListener(type, (e) => e.preventDefault());
drop.addEventListener("dragover", () => drop.classList.add("over"));
drop.addEventListener("dragleave", () => drop.classList.remove("over"));
drop.addEventListener("drop", async (event) => {
  drop.classList.remove("over");
  addFiles(await droppedFiles(event.dataTransfer));
});

$("k").oninput = () => { $("k-value").textContent = $("k").value; };
$("run").onclick = runCheck;
$("sample").onclick = loadSample;
$("new-check").onclick = () => {
  state.files = [];
  $("template").value = "";
  renderChips();
  setView("list");
  showScreen(false);
};
$("threshold").oninput = () => {
  state.threshold = Number($("threshold").value);
  $("threshold-value").textContent = `${state.threshold}%`;
  render();
};
$("search").oninput = renderList;
document.querySelectorAll(".tabs button").forEach((b) => { b.onclick = () => setView(b.dataset.view); });
$("csv").onclick = downloadCsv;
$("print").onclick = () => window.print();
$("close").onclick = () => $("compare").close();
$("prev").onclick = () => step(-1);
$("next").onclick = () => step(1);
