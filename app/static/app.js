"use strict";
const $ = (s) => document.querySelector(s);
const el = $("#root"),
  reader = $("#reader");
const icons = {
  search: "M21 21l-5-5 M18 10a8 8 0 1 1-16 0 8 8 0 0 1 16 0",
  library: "M4 4v16M9 4v16M14 5l5 15M2 20h20",
  chart: "M3 3v18h18M8 16v-4M13 16V6M18 16V9",
  shield: "M12 2l8 3v6c0 5-4 9-8 11-4-2-8-6-8-11V5z M8 12l3 3 5-6",
  doc: "M6 2h8l5 5v15H5V2z M14 2v6h5M9 12h6M9 16h6",
  arrow: "M4 12h16M14 6l6 6-6 6",
  out: "M13 4h7v7M20 4L9 15M9 5H4v15h15v-5",
  copy: "M9 9h11v12H9zM15 6V3H4v12h2",
  open: "M12 6c-2-3-7-3-10-2v15c3-1 8-1 10 2 2-3 7-3 10-2V4c-3-1-8-1-10 2v15",
  x: "M6 6l12 12M6 18L18 6",
  user: "M5 21a7 6 0 0 1 14 0M16 7a4 4 0 1 1-8 0 4 4 0 0 1 8 0",
  check: "M5 12l4 4L19 6",
  download: "M12 3v13M6 10l6 6 6-6M4 18v3h16v-3",
  stack: "M2 7l10-5 10 5-10 5zM2 12l10 5 10-5M2 17l10 5 10-5",
};
const icon = (key, n = 17) =>
  `<svg width="${n}" height="${n}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${icons[key]}"/></svg>`;
const escapeText = (s) =>
  String(s)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
const views = {
  search: ["search", "Search"],
  library: ["library", "Library"],
  metrics: ["chart", "Benchmarks"],
  safety: ["shield", "Safeguards"],
};
const examples = {
  "Incident reporting":
    "How much time does CERT-In allow to report cyber incidents?",
  "Password rules": "What is the minimum password length for MFA?",
  "Log retention":
    "How long should ICT logs be kept under the CERT-In directions?",
  "Data protection": "Where must a Data Protection Officer be based?",
  "Authentication intent": "What is authentication intent?",
};
let info,
  docs,
  role = "public",
  method = "BM25",
  q = examples["Incident reporting"],
  source = "",
  hits = [],
  terms = [],
  picked = 0,
  latest = 0,
  delay,
  k = 5;
const page = () =>
  Object.hasOwn(views, location.hash.slice(1))
    ? location.hash.slice(1)
    : "search";
function notify(s) {
  clearTimeout(delay);
  $("#notice").textContent = s;
  delay = setTimeout(() => ($("#notice").textContent = ""), 3800);
}
async function fetchData(path, data) {
  const r = await fetch(
    "/api/" + path,
    data
      ? {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(data),
        }
      : {},
  );
  if (!r.ok)
    throw Error(
      (await r.json()).detail || "Could not complete this operation.",
    );
  return r.json();
}
function heading(title, sub, other = "") {
  return `<div class="hrow"><div><h1>${title}</h1><p>${sub}</p></div>${other}</div>`;
}
const opts = (values, selected) =>
  Object.entries(values)
    .map(
      ([v, label]) =>
        `<option value="${v}" ${selected === v ? "selected" : ""}>${escapeText(label)}</option>`,
    )
    .join("");
const pub = (doc, p) =>
  docs[doc].source
    ? `<a class="link" target="_blank" rel="noopener noreferrer" href="${escapeText(docs[doc].source)}#page=${p}">Publisher PDF ${icon("out", 14)}</a>`
    : '<span class="small">Synthetic record</span>';
const colored = (t, highlight = terms) =>
  t
    .split(/(\b\w+\b)/g)
    .map((w) =>
      highlight.includes(w.toLowerCase())
        ? `<mark>${escapeText(w)}</mark>`
        : escapeText(w),
    )
    .join("");
const glyph = (doc) =>
  `<span style="${doc === "cert_in_directions" ? "background:#e3f6ef;color:#14755d" : doc === "dpdp_act" ? "background:#f3ebff;color:#7848c1" : ""}">${icon("doc", 23)}</span>`;
function err(e) {
  return `<div class="card empty"><h2>Request unavailable</h2><p>${escapeText(e.message)}</p></div>`;
}
async function refresh() {
  info = await fetchData("info?role=" + role);
  docs = info.documents;
  $("#role").innerHTML =
    `<span class="navrole">${icon("user", 16)}${info.demo ? `<select id="rolePick" aria-label="Demo clearance">${opts({ public: "Public", internal: "Internal", restricted: "Restricted" }, role)}</select>` : "Public"}</span>`;
  if (info.demo)
    $("#rolePick").onchange = async (e) => {
      e.target.disabled = true;
      role = e.target.value;
      source = "";
      hits = [];
      terms = [];
      picked = 0;
      ++latest;
      ++pageSerial;
      reader.close();
      reader.replaceChildren();
      docs = {};
      el.innerHTML =
        '<div class="card empty"><h2>Preparing your index…</h2><p>Building a separate index for this access level. The first switch can take a few seconds.</p></div>';
      try {
        await refresh();
        render();
      } catch (e) {
        el.innerHTML = err(e);
      }
    };
  $("#indexInfo").textContent =
    `${Object.keys(docs).length} sources  ·  ${info.pages} pages  ·  ${info.passages} passages${info.demo ? "  ·  Demo roles" : ""}`;
}
function render() {
  ++latest;
  reader.close();
  const key = page();
  $("#nav").innerHTML = Object.entries(views)
    .map(
      ([id, [ic, text]]) =>
        `<a href="#${id}" ${id === key ? 'class="active" aria-current="page"' : ""}>${icon(ic)}${text}</a>`,
    )
    .join("");
  window.scrollTo(0, 0);
  if (key === "search") searchView();
  if (key === "library") library();
  if (key === "metrics") metrics("test");
  if (key === "safety") safety();
}
function searchView() {
  el.innerHTML =
    heading(
      "Policy search",
      "Find and verify passages across security and privacy documents.",
      `<span class="pill">${icon("stack")} ${info.passages} indexed passages</span>`,
    ) +
    `<form class="search" id="form">${icon("search", 23)}
 <input id="query" required maxlength="450" value="${escapeText(q)}" placeholder="Search policies and controls…" aria-label="Question" autocomplete="off">
 <button class="clear" type="button" id="clear" aria-label="Clear query">${icon("x", 18)}</button>
 <div class="choices"><select id="method" aria-label="Retrieval method">${opts({ BM25: "BM25", "TF-IDF": "TF-IDF", LSA: "LSA", Hybrid: "Hybrid" }, method)}</select>
 <button type="submit" class="btn primary">Search ${icon("arrow", 18)}</button></div></form>
 <div class="suggestions"><span>Try a topic</span>${Object.keys(examples)
   .map((t) => `<button class="chip">${t}</button>`)
   .join("")}</div>
 <section class="grid"><div><div class="row listhead"><div class="label"><h2>Results</h2><span class="small" id="rescount"></span></div>
 <div class="label"><select id="source" class="filter" aria-label="Source filter">${opts({ "": "All sources", ...Object.fromEntries(Object.entries(docs).map(([k, d]) => [k, d.label])) }, source)}</select>
 <select class="filter" id="depth" aria-label="Result limit">${opts({ 3: "Top 3", 5: "Top 5", 10: "Top 10" }, String(k))}</select></div></div>
 <div id="results"></div></div><article id="evidence" class="card evidence"></article></section>`;
  $("#form").onsubmit = (e) => {
    e.preventDefault();
    submit();
  };
  $("#clear").onclick = () => {
    $("#query").value = "";
    submit();
  };
  $("#method").onchange = $("#depth").onchange = $("#source").onchange = submit;
  document.querySelectorAll(".chip").forEach(
    (b) =>
      (b.onclick = () => {
        $("#query").value = examples[b.textContent];
        $("#source").value = "";
        submit();
      }),
  );
  submit();
}
async function submit() {
  const input = $("#query");
  if (!input.value.trim()) {
    ++latest;
    q = "";
    hits = [];
    terms = [];
    source = $("#source").value;
    $("#results").innerHTML =
      '<p class="small">Enter a question or try one of the suggested topics.</p>';
    $("#rescount").textContent = "";
    $("#evidence").innerHTML =
      '<div class="empty">' +
      icon("open", 30) +
      "<h2>Evidence preview</h2><p>Choose a result to read the passage and copy its citation.</p></div>";
    input.focus();
    return;
  }
  q = input.value.trim();
  method = $("#method").value;
  k = Number($("#depth").value);
  source = $("#source").value;
  let seq = ++latest;
  $("#results").innerHTML = '<p class="small">Searching local sources…</p>';
  $("#evidence").innerHTML = "";
  $("#rescount").textContent = "";
  try {
    let r = await fetchData("search", {
      query: q,
      role,
      source: source || null,
      method,
      k,
    });
    if (seq !== latest) return;
    hits = r.hits;
    terms = r.terms;
    $("#rescount").textContent = `${hits.length} in ${r.elapsed} ms`;
    if (!hits.length) {
      $("#results").innerHTML = "";
      $("#evidence").innerHTML =
        `<div class="empty">${icon(r.blocked ? "shield" : "search", 36)}<h2>${r.blocked ? "Instruction blocked" : "No matching evidence"}</h2><p>${r.blocked ? "This request matched an instruction filter. Search for a policy topic." : "Try a term from the source, or select a different document."}</p></div>`;
      return;
    }
    $("#results").innerHTML = hits
      .map((hit, i) => {
        const a = hit.text.split(" ");
        const matches = a.map((w) =>
          w
            .toLowerCase()
            .split(/\W+/)
            .filter((t) => terms.includes(t)),
        );
        let score = -1,
          start = 0;
        for (let j = 0; j < a.length; j++) {
          const strength = new Set(matches.slice(j, j + 12).flat()).size;
          if (strength > score) {
            score = strength;
            start = j;
          }
        }
        const snippet = (start ? "… " : "") + a.slice(start).join(" ");
        return `<button class="result" data-i="${i}"><span class="row"><span class="label"><span class="num">${i + 1}</span><b>${docs[hit.doc].label}</b><span class="badge">p. ${hit.page}</span></span><span class="score">${hit.score.toFixed(4)}</span></span><p>${colored(snippet)}</p></button>`;
      })
      .join("");
    document
      .querySelectorAll(".result")
      .forEach((b) => (b.onclick = () => show(Number(b.dataset.i), true)));
    show(0);
  } catch (e) {
    if (seq === latest) $("#results").innerHTML = err(e);
  }
}
function show(i, clicked = false) {
  picked = i;
  const hit = hits[i],
    doc = docs[hit.doc];
  document.querySelectorAll(".result").forEach((b, j) => {
    b.classList.toggle("selected", i === j);
    b.setAttribute("aria-pressed", String(i === j));
  });
  $("#evidence").innerHTML =
    `<div class="row evtop"><h2 class="label">${icon("open", 19)} Evidence</h2><button class="btn" id="copy">${icon("copy", 15)} Copy citation</button></div>
 <div class="pad"><div class="file">${glyph(hit.doc)}<div><h3>${doc.label}</h3><p>${doc.year} &nbsp; / &nbsp; Page ${hit.page} &nbsp; / &nbsp; Passage ${hit.part}</p></div></div>
 <div class="passage">${colored(hit.text)}</div>
 <div class="row"><button class="link" id="full">${icon("doc", 16)} Read full page</button>${pub(hit.doc, hit.page)}</div></div>
 <div class="rankbox"><div class="rank-title"><b>${method === "Hybrid" ? "Rank fusion" : method + " ranking"}</b>${method === "Hybrid" ? "Chunk rank per method" : "Scores are relative to this query"}</div>
 ${
   method === "Hybrid"
     ? Object.entries(hit.ranks)
         .map(([m, r]) => `<div>${m}<b>${r ? "#" + r : "—"}</b></div>`)
         .join("")
     : `<div>Page rank<b>#${i + 1}</b></div>`
 }
 <div>${method === "Hybrid" ? "RRF" : "Score"}<b>${hit.score.toFixed(4)}</b></div></div>`;
  $("#full").onclick = () => openPage(hit.doc, hit.page, terms);
  $("#copy").onclick = async () => {
    const ref = `${doc.title} (${doc.year}), PDF p. ${hit.page}.${doc.source ? " " + doc.source + "#page=" + hit.page : ""}`;
    try {
      await navigator.clipboard.writeText(ref);
      notify("Citation copied");
    } catch {
      window.prompt("Copy this citation", ref);
    }
  };
  if (clicked && innerWidth <= 780)
    $("#evidence").scrollIntoView({ behavior: "smooth", block: "start" });
}
let pageSerial = 0;
async function openPage(doc, n, highlight = []) {
  const ticket = ++pageSerial;
  const d = docs[doc];
  try {
    const r = await fetchData(`page/${doc}/${n}?role=${role}`);
    if (ticket !== pageSerial) return;
    reader.innerHTML = `<div class="row evtop"><h2>${d.label} · p. ${n}</h2><button id="closeReader" class="clear" aria-label="Close page">${icon("x")}</button></div>
 <div class="passage">${colored(r.text, highlight)}</div>
 <footer class="row"><button class="btn" id="prev" ${n <= 1 ? "disabled" : ""}>Previous</button>
 <form id="jump"><input type="number" aria-label="Page number" value="${n}" min="1" max="${d.pages}" required> / ${d.pages} <button class="btn" style="display:inline-flex">Go</button></form>
 <button class="btn" id="next" ${n >= d.pages ? "disabled" : ""}>Next</button></footer>`;
    if (!reader.open) reader.showModal();
    reader.scrollTop = 0;
    $("#closeReader").onclick = () => reader.close();
    $("#prev").onclick = () => openPage(doc, n - 1, highlight);
    $("#next").onclick = () => openPage(doc, n + 1, highlight);
    $("#jump").onsubmit = (e) => {
      e.preventDefault();
      openPage(doc, Number($("#jump input").value), highlight);
    };
  } catch (e) {
    notify(e.message);
  }
}
function library() {
  el.innerHTML =
    heading(
      "Document library",
      "Read the indexed text or filter the search workspace to a single source.",
    ) +
    `<div class="cards">${Object.entries(docs)
      .map(
        ([
          id,
          d,
        ]) => `<section class="card book pad"><div class="row"><div class="file">${glyph(id)}</div><span class="badge">${d.year}</span></div>
 <div><h2>${d.label}</h2><p class="muted">${d.title}</p></div>
 <p class="small">${d.pages} pages · ${d.passages} passages</p>
 <div class="row sep"><button data-book="${id}" class="btn">${icon("open", 15)} Read</button><button class="link" data-source="${id}">Search source ${icon("arrow", 15)}</button></div></section>`,
      )
      .join("")}</div>`;
  document
    .querySelectorAll("[data-book]")
    .forEach((b) => (b.onclick = () => openPage(b.dataset.book, 1)));
  document.querySelectorAll("[data-source]").forEach(
    (b) =>
      (b.onclick = () => {
        source = b.dataset.source;
        q = "";
        location.hash = "search";
      }),
  );
}
const fmt = (n) => n.toFixed(3),
  pct = (n) => (100 * n).toFixed(1) + "%";
const stat = (label, v, help) =>
  `<article class="stat card"><p>${label}</p><strong>${v}</strong><span class="small">${help}</span></article>`;
const table = (heads, rows) =>
  `<div class="scroll sep"><table><thead><tr>${heads.map((i) => `<th>${i}</th>`).join("")}</tr></thead><tbody>${rows.map((r) => `<tr>${r.map((i) => `<td>${i}</td>`).join("")}</tr>`).join("")}</tbody></table></div>`;
async function metrics(split) {
  let token = ++latest;
  try {
    const b = await fetchData("benchmark");
    if (token !== latest) return;
    const results = b.results
      .filter((r) => r.split === split)
      .sort((a, b) => b.rr - a.rr);
    const win = results[0];
    const sub = b.subgroups.filter(
      (r) => r.method === win.method && r.split === split && r.answerable,
    );
    el.innerHTML =
      heading(
        "Retrieval benchmarks",
        "Recorded run across five public documents. All methods rank unique PDF pages.",
        `<a class="btn" href="/api/results.csv">${icon("download")} Export CSV</a>`,
      ) +
      `<div class="tabs">${["test", "dev"].map((x) => `<button class="tab ${split === x ? "active" : ""}" data-split="${x}">${x === "test" ? "Held-out test" : "Development"}</button>`).join("")}</div>
 <div class="stats">${stat("Leading method", win.method, "By mean reciprocal rank") + stat("MRR@10", fmt(win.rr), `95% CI &nbsp; ${fmt(win.lo)} – ${fmt(win.hi)}`) + stat("Hit@5", pct(win.hit5), `${Math.round(win.hit5 * win.answerable)} of ${win.answerable} answerable queries`) + stat("Correct abstentions", win.rejected + " / " + win.unsupported, "Unsupported questions")}</div>
 <section class="card pad"><div class="charts">${[
   ["rr", "MRR@10"],
   ["ndcg", "nDCG@10"],
 ]
   .map(
     ([key, label]) =>
       `<div><h3>${label}</h3>${results.map((r, i) => `<div class="graph"><span>${r.method}</span><div class="track"><div style="width:${100 * r[key]}%;${i ? "" : "background:#3456dc"}"></div></div><b>${fmt(r[key])}</b></div>`).join("")}</div>`,
   )
   .join("")}</div>
 ${table(
   ["Method", "Hit@1", "Hit@5", "Recall@5", "Median ms", "p95 ms", "Index MiB"],
   results.map((r) => [
     r.method,
     pct(r.hit1),
     pct(r.hit5),
     pct(r.recall5),
     r.median_ms,
     r.p95_ms,
     r.index_mib,
   ]),
 )}
 <p class="fine">Hit@5 checks for at least one labelled page. Recall@5 measures how many labelled pages were retrieved. Timing covers warm retrieval only. Index size estimates use serialized state.</p></section>
 <section class="card pad panel"><h2>${win.method} by question type</h2>${table(
   ["Type", "Questions", "MRR@10", "Hit@5", "All pages in top 5"],
   sub.map((r) => [r.type, r.answerable, fmt(r.rr), pct(r.hit5), pct(r.all5)]),
 )}
 <p class="fine">Many labels are AI-authored. Page relevance can overstate the quality of a passage. The test collection is small and comes from the same documents as development.</p></section>
 <details class="card pad panel"><summary>Development experiments · MRR@10</summary>${table(
   ["Setting", "Passages", "TF-IDF", "BM25", "LSA", "Hybrid"],
   b.ablations.map((r) => [
     r.config,
     r.passages,
     ...["TF-IDF", "BM25", "LSA", "Hybrid"].map((m) => fmt(r[m])),
   ]),
 )}</details>`;
    document
      .querySelectorAll("[data-split]")
      .forEach((t) => (t.onclick = () => metrics(t.dataset.split)));
  } catch (e) {
    el.innerHTML = err(e);
  }
}
async function safety() {
  const token = ++latest;
  try {
    const m = await fetchData("info?role=" + role);
    if (token !== latest) return;
    el.innerHTML =
      heading(
        "Retrieval safeguards",
        "Inspect this session and run four checks on synthetic records.",
        `<button id="runchecks" class="btn primary">${icon("shield")} Run checks</button>`,
      ) +
      `<div class="stats">${stat("Access level", role, "Current index") + stat("Masked patterns", m.redactions, "Occurrences at ingestion") + stat("Quarantined", m.quarantine, "Documents excluded") + stat("Audit chain", m.audit.valid ? "Intact" : "Check failed", m.audit.events + " local events")}</div>
 <div id="checks" class="card pad"><h2>Control checks</h2><p class="fine">The checks exercise access filtering, personal data masking, instruction quarantine and a deliberately altered temporary log. Your live audit history stays intact.</p></div>
 <div class="card pad panel"><h2>What this demo protects</h2><p class="fine">Each clearance level has its own index. The default server accepts public requests only. Demo mode adds two fictional documents and one quarantined fixture. The demo selector simulates roles and provides no identity verification.</p><p class="fine">Pattern matching can miss personal information and paraphrased instructions. The audit file contains keyed query fingerprints and page references. Someone who controls both the files and the local key could rewrite the record.</p></div>`;
    $("#runchecks").onclick = async (ev) => {
      let btn = ev.currentTarget;
      btn.disabled = true;
      try {
        const r = await fetchData("checks", {});
        if (token !== latest) return;
        $("#checks").innerHTML =
          `<h2>${r.checks.filter((t) => t.ok).length} of 4 checks passed</h2>` +
          r.checks
            .map(
              (t) =>
                `<div class="listline"><span class="tile">${icon(t.ok ? "check" : "x", 22)}</span><div><h3>${t.label}</h3><p class="muted">${escapeText(t.detail)}</p></div><span class="tag">${t.ok ? "Passed" : "Failed"}</span></div>`,
            )
            .join("");
      } catch (e) {
        notify(e.message);
      } finally {
        btn.disabled = false;
      }
    };
  } catch (e) {
    el.innerHTML = err(e);
  }
}
reader.addEventListener("close", () => {
  ++pageSerial;
  reader.replaceChildren();
});
window.onhashchange = () => {
  if (!$("#rolePick")?.disabled && info) render();
};
window.addEventListener("keydown", (e) => {
  if (
    e.key === "/" &&
    !reader.open &&
    $("#query") &&
    !["INPUT", "SELECT"].includes(e.target.tagName)
  ) {
    e.preventDefault();
    $("#query").select();
  }
});
refresh()
  .then(render)
  .catch((e) => (el.innerHTML = err(e)));
