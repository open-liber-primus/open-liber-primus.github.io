// open-liber-primus page script: the page reader, record filters, copy buttons. No library, no build step.
// The transcription is fetched from its pinned GitHub URL in the visitor's browser and shown only after its sha256
// and the hash of its rune stream match the values the checker used (both are in the page data).
(() => {
  "use strict";
  const D = JSON.parse(document.getElementById("olp-data").textContent);
  const IDX = new Map(D.runes.map(([g], i) => [g, i]));
  const LAT = D.runes.map(r => r[1].toUpperCase());
  const DELIM = new Set(["-", ".", "&", "$", "§", "/", "%"]);
  const WORD = new Set(D.words);
  const OFFSET = new Map(), PLAIN = new Map();   // filled once the ciphertext is fetched and checked
  for (const p of D.plain) p.d.forEach((x, i) => OFFSET.set(p.a + i, x));
  const $ = s => document.querySelector(s);
  const el = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; };

  async function sha256hex(bytes) {
    if (!(window.crypto && crypto.subtle)) return null;
    const h = await crypto.subtle.digest("SHA-256", bytes);
    return [...new Uint8Array(h)].map(b => b.toString(16).padStart(2, "0")).join("");
  }

  let corpus = null;
  function load() {
    if (!corpus) corpus = (async () => {
      const res = await fetch(D.source.url);
      if (!res.ok) throw new Error(`could not fetch the transcription (HTTP ${res.status})`);
      const buf = await res.arrayBuffer();
      const sha = await sha256hex(buf);
      if (sha && sha !== D.source.sha256) throw new Error(`the fetched file is not the pinned one (sha256 ${sha.slice(0, 16)}…)`);
      const text = new TextDecoder("utf-8").decode(buf);
      const at = text.indexOf("ᚱ"), body = at >= 0 ? text.slice(at) : text;   // same rule as olp/corpus.py
      const runes = [], extra = {};
      for (const ch of body) {
        if (IDX.has(ch)) runes.push(IDX.get(ch));
        else if (!DELIM.has(ch) && !/\s/.test(ch)) extra[runes.length] = (extra[runes.length] || "") + ch;
      }
      const rh = await sha256hex(new TextEncoder().encode(runes.join(",")));
      if (rh && rh !== D.source.rune_hash) throw new Error("the rune stream read here differs from the checker's");
      let good = 0;
      for (const p of D.plain) {
        const out = p.d.map((d, i) => (runes[p.a + i] + d) % 29);
        out.forEach((x, i) => PLAIN.set(p.a + i, x));
        if (sha && await sha256hex(new TextEncoder().encode(out.join(","))) === p.sha) good++;
      }
      const box = $("#browsercheck");
      if (box) box.innerHTML = sha
        ? `<b>✓ Checked in your browser</b> the transcription came from GitHub, its sha256 matches the pin, its ${runes.length.toLocaleString()} runes hash to the same value the checker uses, and ${good} of ${D.plain.length} solved sections reproduce their records' output sha256.`
        : `<b>Fetched</b> (this browser cannot compute sha256 here, so the pin was not checked; open the page over https).`;
      return { runes, extra, checked: !!sha };
    })();
    return corpus;
  }

  function wordsOf(a, b) {
    const out = []; let s = a;
    for (let p = a + 1; p < b; p++) if (WORD.has(p)) { out.push([s, p]); s = p; }
    out.push([s, b]); return out;
  }

  async function showPage(i) {
    const R = $("#reader"); if (!R || !D.pages[i]) return;
    const [a, b] = D.pages[i], seg = D.page_seg[i];
    R.replaceChildren(el("p", "muted", "Fetching and checking the pinned transcription…"));
    let C;
    try { C = await load(); } catch (e) { R.replaceChildren(el("p", "err", "Could not show runes: " + e.message)); return; }
    const head = el("div", "rhead");
    const prev = el("a", "pg", "‹"); prev.href = pageHref(Math.max(0, i - 1));
    const next = el("a", "pg", "›"); next.href = pageHref(Math.min(D.pages.length - 1, i + 1));
    for (const t of document.querySelectorAll(".ptabs a")) t.classList.toggle("on", t.getAttribute("href") === `#page-${i}`);
    const solved = OFFSET.has(a);
    head.append(prev, el("b", null, `Page ${i}`), el("span", "muted", `section ${seg} · runes ${a.toLocaleString()}–${(b - 1).toLocaleString()} · ${b - a} runes`),
      el("span", "badge " + (solved ? "t-solved" : "t-open"), solved ? "✓ solved" : "open"), next);
    const text = el("div", "runes");
    const lines = [a, ...D.lines.filter(p => p > a && p < b), b];
    for (let k = 0; k + 1 < lines.length; k++) {
      const line = el("div", "line");
      for (const [s, e] of wordsOf(lines[k], lines[k + 1])) {
        const w = el("span", "w");
        const r = el("span", "r"), l = el("span", "l"), pl = el("span", "p");
        let ex = "";
        for (let p = s; p < e; p++) {
          const x = C.runes[p]; const g = el("span", null, D.runes[x][0]); g.title = `${LAT[x]} · position ${p}`; r.append(g);
          if (C.extra[p]) ex += C.extra[p];
          l.append(LAT[x]);
          if (PLAIN.has(p)) pl.append(LAT[PLAIN.get(p)]);
        }
        if (ex) w.append(el("span", "x", ex));
        w.append(r, l); if (solved) w.append(pl);
        line.append(w);
      }
      text.append(line);
    }
    const key = el("p", "muted small", solved
      ? "Top: runes. Middle: their Latin reading. Bottom: the plaintext of the verified solution. Hover a rune for its position."
      : "Top: runes. Bottom: their Latin reading, still encrypted. Hover a rune for its position.");
    const recs = D.records.filter(r => r.span[0] < b && a < r.span[1]);
    const list = el("div", "rlist");
    list.append(el("h3", null, recs.length ? `Tried on this page (${recs.length})` : "Nothing tried on this page yet"));
    for (const r of recs.sort((x, y) => (y.date || "").localeCompare(x.date || ""))) {
      const it = el("div", "ritem");
      it.append(el("span", "badge t-" + r.tier, `${r.mark} ${r.label}`), el("code", null, r.id), el("div", null, r.summary));
      const meta = el("div", "muted small", `${r.author || ""} · ${r.date || ""} · proof ${r.proof} · verify: bin/olp check ${r.file}`);
      it.append(meta); if (r.notes) it.append(el("div", "note", r.notes));
      if (r.source) { const s = el("div", "small"); s.append("Source: ");
        if (r.source[0]) { const a = el("a", null, r.source[1]); a.href = r.source[0]; a.rel = "noopener"; s.append(a); } else s.append(r.source[1]);
        it.append(s); }
      list.append(it);
    }
    // The page as published, loaded from the Uncovering Cicada wiki (not hosted here), beside the runes to compare.
    const im = (D.images || [])[i]; let body = text;
    if (im) {
      const fig = el("figure", "pimg"), a = el("a"); a.href = im.file; a.target = "_blank"; a.rel = "noopener";
      const img = el("img"); img.loading = "lazy"; img.src = im.thumb; img.alt = `Page ${i} as published (their page ${im.theirs})`;
      img.onerror = () => { img.remove(); a.textContent = "open the page image on the Uncovering Cicada wiki"; };
      a.append(img); fig.append(a, el("figcaption", "muted small", `The original page: Uncovering Cicada wiki, their page ${im.theirs}.jpg (click for full size). Shown from the wiki, not hosted here.`));
      body = el("div", "pagepair"); body.append(text, fig);
    }
    R.replaceChildren(head, body, key, ...(D.section == null ? [list] : []));   // a section page lists its records below
  }

  // On a section page (D.section set) the reader shows that section's pages; a page of another section is a link there.
  function pageHref(n) { return D.section == null || D.page_seg[n] === D.section ? `#page-${n}` : `../${D.page_seg[n]}/#page-${n}`; }
  function route() {
    if (!$("#reader")) {                       // the front page has no reader: just run the browser check
      if ($("#browsercheck")) load().catch(e => { $("#browsercheck").textContent = "Could not check here: " + e.message; });
      return;
    }
    const m = location.hash.match(/^#page-(\d+)$/);
    let i = m ? +m[1] : null;
    if (D.section != null && (i == null || D.page_seg[i] !== D.section)) i = D.page_seg.indexOf(D.section);
    if (i != null) { showPage(i); const r = $("#reader"); if (m && r && r.getBoundingClientRect().top < 0) r.scrollIntoView({ behavior: "smooth" }); }
  }
  window.addEventListener("hashchange", route); route();

  // The /records/ page: filters over records/index.json, rendered 200 rows at a time (scales with the data, not the page).
  if ($("#rpage")) (async () => {
    const F = { kind: $("#r-kind"), result: $("#r-result"), section: $("#r-section"), method: $("#r-method"), q: $("#r-q"), shards: $("#r-shards") };
    const body = $("#r-body"), count = $("#r-count"), more = $("#r-more");
    const P = new URLSearchParams(location.search);
    for (const k of ["kind", "result", "section", "method", "q"]) if (P.get(k)) F[k].value = P.get(k);
    F.shards.checked = P.get("shards") === "1" || P.get("result") === "shard";
    let all = [], hits = [], shown = 0;
    try { all = (await (await fetch("index.json")).json()).records; }
    catch (e) { count.textContent = "Could not load index.json (open this page over http, not as a file)."; return; }
    const cell = (tag, cls, text) => el(tag, cls, text);
    function row(x) {
      const tr = el("tr");
      tr.append(cell("td", "nowrap", x.date));
      const b = el("td"); b.append(el("span", "badge t-" + x.result, `${x.mark} ${x.label}`)); tr.append(b);
      const sc = el("td"); x.sections.slice(0, 3).forEach((k, i) => { if (i) sc.append(", "); const a = el("a", null, String(k)); a.href = `../s/${k}/`; sc.append(a); });
      if (x.sections.length > 3) sc.append("…"); tr.append(sc);
      const id = el("td"); id.append(el("code", null, x.id)); tr.append(id);
      const w = el("td", null, x.summary); if (x.task) w.append(el("div", "muted small", "task " + x.task)); if (x.notes) { const d = el("details", "note"); d.append(el("summary", null, "notes"), x.notes); w.append(d); }
      if (x.source) { const s = el("div", "small"); s.append("Result as reported: " + x.result_text + " Source: ");
        if (x.source[0]) { const a = el("a", null, x.source[1]); a.href = x.source[0]; a.rel = "noopener"; s.append(a); } else s.append(x.source[1]);
        w.append(s); }
      tr.append(w);
      tr.append(cell("td", "nowrap", x.author));
      const v = el("td"); const btn = el("button", "copy", "copy"); btn.dataset.copy = "bin/olp check " + x.file; v.append(btn); tr.append(v);
      return tr;
    }
    function render(reset) {
      if (reset) { body.replaceChildren(); shown = 0; }
      const next = hits.slice(shown, shown + 200); next.forEach(x => body.append(row(x))); shown += next.length;
      count.textContent = `${hits.length.toLocaleString()} of ${all.length.toLocaleString()} records` + (shown < hits.length ? ` · showing ${shown.toLocaleString()}` : "");
      more.hidden = shown >= hits.length;
    }
    // With a section AND a method chosen (e.g. a click on a box of "What has been tried"), a panel sums up every
    // family of that method there, planned ones included, with the task prompt for what is still open.
    const SJ = {}, focus = $("#r-focus");
    const WORD = { lead: ["lead", "! lead"], structure: ["structure", "◆ structure lead"], excluded: ["excluded", "⊘ excluded"], inconclusive: ["inconclusive", "? inconclusive"],
      part: ["shard", "in progress"], claimed: ["claimed", "~ claimed (sampled only)"], planned: ["open", "planned"], none: ["open", "not tried yet"] };
    async function showFocus(sec, m) {
      focus.replaceChildren(); if (sec === "" || !m) return;
      try { SJ[sec] = SJ[sec] || await (await fetch(`s/${sec}.json`)).json(); } catch (e) { return; }
      const g = (SJ[sec].methods || []).find(x => x.method === m); if (!g) return;
      const box = el("div", "focus"); const h = el("h3", null, `${m} on section ${sec}`); box.append(h);
      const tb = el("table"); tb.append(el("tr")); tb.firstChild.append(el("th", null, "family"), el("th", null, "keys"), el("th", null, "result"), el("th", null, "next"));
      for (const f of g.families) {
        const tr = el("tr"); const [cls, word] = WORD[f.state] || ["open", f.state];
        const res = el("td"); res.append(el("span", "badge t-" + cls, f.state === "part" ? `${(100 * f.covered).toFixed(1)}% covered` : word));
        if (f.records.length) res.append(el("div", "muted small", `${f.records.length} record${f.records.length > 1 ? "s" : ""}`));
        const nx = el("td");
        if (f.prompt) { const b = el("button", "copy", "copy agent prompt"); b.dataset.copy = f.prompt; nx.append(el("div", "muted small", "task " + f.task), b); }
        else if (f.state === "none") nx.append(el("span", "muted small", "no task yet: propose one"));
        tr.append(el("td", null, f.family), el("td", "num", f.keys.toLocaleString()), res, nx); tb.append(tr);
      }
      box.append(tb, el("p", "muted small", "Excluded rules out keys of exactly that form (no skipped runes); inconclusive means every key was tried but the section is too short to tell. The records behind each line are listed below."));
      const a = el("a", null, `Section ${sec} page →`); a.href = `../s/${sec}/`; box.append(a);
      focus.append(box);
    }
    function apply() {
      const q = F.q.value.toLowerCase(), sec = F.section.value;
      showFocus(sec, F.method.value);
      hits = all.filter(x => (!F.kind.value || x.kind === F.kind.value) && (!F.result.value || x.result === F.result.value)
        && (!sec || x.sections.includes(+sec)) && (!F.method.value || x.method === F.method.value)
        && (F.shards.checked || !x.shard || F.result.value === "shard")
        && (!q || [x.id, x.task, x.author, x.summary, x.notes, x.method].join(" ").toLowerCase().includes(q)));
      const U = new URLSearchParams();
      for (const k of ["kind", "result", "section", "method", "q"]) if (F[k].value) U.set(k, F[k].value);
      if (F.shards.checked) U.set("shards", "1");
      history.replaceState(null, "", "?" + U.toString());
      render(true);
    }
    for (const c of Object.values(F)) c.addEventListener("input", apply);
    more.addEventListener("click", () => render(false));
    apply();
  })();

  // Commits to main (front page): x = time, y = commits. Recent: one bar per UTC day, last 30 days; All: one bar per year.
  // Point at a bar for its count; click it for that period's commits and links. A period with a verified solution is green.
  if ($("#timeline")) (async () => {
    const box = $("#timeline"), info = $("#tl-info");
    let data;
    try { data = await (await fetch(box.dataset.src || "submissions.json")).json(); } catch (e) { info.textContent = "The chart needs http (not a file)."; return; }
    const commits = (data.commits || []).map(c => ({ ...c, t: new Date(c.time) })).sort((a, b) => a.t - b.t);
    if (!commits.length) { info.textContent = "No commits yet."; return; }
    const svgNS = "http://www.w3.org/2000/svg";
    const S = (tag, attrs, text) => { const e = document.createElementNS(svgNS, tag); for (const k in attrs) e.setAttribute(k, attrs[k]); if (text != null) e.textContent = text; return e; };
    const day = d => d.toISOString().slice(0, 10), MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
    let tip = null, mode = "recent";
    function closePop() { if (tip) { tip.remove(); tip = null; } }
    function bins() {
      if (mode === "all") {
        const y0 = commits[0].t.getUTCFullYear(), y1 = new Date().getUTCFullYear(), out = [];
        for (let y = y0; y <= y1; y++) out.push({ key: String(y), label: String(y), title: String(y), since: `${y}-01-01`, until: `${y + 1}-01-01`, c: commits.filter(c => c.t.getUTCFullYear() === y) });
        return out;
      }
      const end = new Date(Date.UTC(new Date().getUTCFullYear(), new Date().getUTCMonth(), new Date().getUTCDate())), out = [];
      for (let i = 29; i >= 0; i--) {
        const d = new Date(end - i * 864e5), k = day(d), n = new Date(+d + 864e5);
        out.push({ key: k, label: `${MON[d.getUTCMonth()]} ${d.getUTCDate()}`, title: `${d.getUTCDate()} ${MON[d.getUTCMonth()]} ${d.getUTCFullYear()} (UTC)`, since: k, until: day(n), c: commits.filter(c => day(c.t) === k) });
      }
      return out;
    }
    function pop(b, node) {
      closePop(); tip = el("div", "tlpop"); tip.setAttribute("role", "dialog");
      const head = el("div", "tlpophead"); head.append(el("b", null, `${b.title}: ${b.c.length} commit${b.c.length === 1 ? "" : "s"}`));
      const x = el("button", "tlclose", "×"); x.setAttribute("aria-label", "close"); x.onclick = closePop; head.append(x); tip.append(head);
      const solved = [...new Set(b.c.flatMap(c => c.solved || []))];
      if (solved.length) tip.append(el("div", "tlbtnote", `★ Breakthrough: section ${solved.join(", ")} solved (verified)`));
      const ul = el("div", "tlclist");
      for (const c of b.c.slice().reverse().slice(0, 8)) {
        const row = el("div", "small"); row.append(el("span", "muted", c.time.slice(11, 16) + " "));
        if (c.pr) { const a = el("a", null, `#${c.pr}`); a.href = `https://github.com/${data.repo}/pull/${c.pr}`; a.target = "_blank"; a.rel = "noopener"; row.append(a, " "); }
        row.append(c.title); ul.append(row);
      }
      if (b.c.length > 8) ul.append(el("div", "muted small", `and ${b.c.length - 8} more`));
      tip.append(ul);
      const gh = el("a", "tlgh", "All of them on GitHub ↗"); gh.href = `https://github.com/${data.repo}/commits/main?since=${b.since}&until=${b.until}`; gh.target = "_blank"; gh.rel = "noopener";
      tip.append(gh); document.body.append(tip);
      const r = node.getBoundingClientRect(), w = tip.offsetWidth;
      tip.style.left = Math.max(8, Math.min(window.scrollX + r.left + r.width / 2 - w / 2, window.scrollX + document.documentElement.clientWidth - w - 8)) + "px";
      tip.style.top = (window.scrollY + r.top - tip.offsetHeight - 10) + "px";
    }
    document.addEventListener("click", e => { if (tip && !tip.contains(e.target) && !e.target.closest(".cbar")) closePop(); });
    document.addEventListener("keydown", e => { if (e.key === "Escape") closePop(); });
    function draw() {
      closePop();
      const B = bins(), W = box.clientWidth, H = box.clientHeight, PL = 44, PR = 12, PT = 12, PB = 28, pw = W - PL - PR, ph = H - PT - PB;
      const max = Math.max(1, ...B.map(b => b.c.length)), step = [1, 2, 5, 10, 20, 25, 50, 100, 200, 250, 500, 1000, 2000, 5000].find(k => max / k <= 4) || 10000;
      const top = Math.ceil(max / step) * step, Y = v => PT + ph - v / top * ph, slot = pw / B.length, bw = Math.min(slot - 2, 56);
      const g = S("svg", { width: W, height: H, class: "tlsvg", role: "img", "aria-label": `Commits per ${mode === "all" ? "year" : "day"}` });
      for (let v = 0; v <= top; v += step) {
        g.append(S("line", { x1: PL, x2: W - PR, y1: Y(v), y2: Y(v), class: v ? "tlgrid" : "tlaxis" }));
        g.append(S("text", { x: PL - 8, y: Y(v) + 4, "text-anchor": "end", class: "tltick" }, String(v)));
      }
      g.append(S("text", { transform: `translate(11,${PT + ph / 2}) rotate(-90)`, "text-anchor": "middle", class: "tlaxt" }, "commits"));
      const every = Math.max(1, Math.ceil(46 / slot));
      B.forEach((b, i) => {
        const cx = PL + slot * (i + 0.5), n = b.c.length;
        if ((B.length - 1 - i) % every === 0) g.append(S("text", { x: cx, y: H - 9, "text-anchor": "middle", class: "tltick" }, b.label));
        const pt = S("g", { class: "cbar", tabindex: n ? 0 : -1, role: n ? "button" : "presentation" });
        pt.append(S("title", {}, `${b.title}: ${n} commit${n === 1 ? "" : "s"}`));
        pt.append(S("rect", { x: PL + slot * i, y: PT, width: slot, height: ph, fill: "transparent" }));   // hit area: the whole column
        if (n) {
          const x = cx - bw / 2, y = Y(n), h = PT + ph - y, r = Math.min(4, bw / 2, h);
          const big = b.c.some(c => (c.solved || []).length);
          pt.append(S("path", { d: `M${x},${PT + ph}V${y + r}Q${x},${y} ${x + r},${y}H${x + bw - r}Q${x + bw},${y} ${x + bw},${y + r}V${PT + ph}Z`, class: big ? "cfill bt" : "cfill" }));
          if (B.length <= 12) g.append(S("text", { x: cx, y: y - 6, "text-anchor": "middle", class: "tltick" }, String(n)));
          pt.addEventListener("click", () => pop(b, pt.querySelector("path")));
          pt.addEventListener("keydown", e => { if (e.key === "Enter") pop(b, pt.querySelector("path")); });
        }
        g.append(pt);
      });
      box.replaceChildren(g);
      const tot = B.reduce((s, b) => s + b.c.length, 0);
      info.textContent = mode === "all" ? `${commits.length} commits since ${day(commits[0].t)}` : `${tot} commits in the last 30 days (UTC)`;
    }
    function pick(id) { for (const b of document.querySelectorAll(".tlbtn")) b.classList.toggle("on", "#" + b.id === id); }
    $("#tl-recent").onclick = () => { mode = "recent"; pick("#tl-recent"); draw(); };
    $("#tl-all").onclick = () => { mode = "all"; pick("#tl-all"); draw(); };
    window.addEventListener("resize", draw);
    draw();
  })();

  // Gematria Primus calculator: the same reading rule as olp/runes.py from_latin (longest reading first, qu -> cw, q -> c)
  const READ = D.runes.flatMap(([, , , rs], i) => rs.map(r => [r, i])).sort((x, y) => y[0].length - x[0].length);
  const isPrime = n => { if (n < 2) return false; for (let d = 2; d * d <= n; d++) if (n % d === 0) return false; return true; };
  function fromText(word) {
    const out = [];
    for (const ch of word) if (IDX.has(ch)) out.push(IDX.get(ch));
    if (out.length) return out;
    const s = word.toLowerCase().replace(/[^a-z]/g, "").replace(/qu/g, "cw").replace(/q/g, "c");
    for (let k = 0; k < s.length;) {
      const m = READ.find(([r]) => s.startsWith(r, k));
      if (!m) return null; out.push(m[1]); k += m[0].length;
    }
    return out;
  }
  const gin = $("#gp-in"), gout = $("#gp-out");
  function gematria() {
    if (!gin || !gout) return;
    const words = gin.value.split(/[\s\-.•·]+/).filter(Boolean).map(w => [w, fromText(w)]);
    const box = el("div", "gpwords"); let all = [];
    for (const [w, idx] of words) {
      if (!idx) { box.append(el("span", "err", `no rune reading for “${w}”`)); continue; }
      const sum = idx.reduce((t, i) => t + D.runes[i][2], 0); all = all.concat(idx);
      const c = el("div", "gpw");
      c.append(el("span", "r", idx.map(i => D.runes[i][0]).join("")), el("span", "l", idx.map(i => LAT[i]).join("·")),
               el("span", "s", `Σ ${sum}${isPrime(sum) ? " · prime" : ""}`));
      box.append(c);
    }
    const total = all.reduce((t, i) => t + D.runes[i][2], 0);
    const sum = el("div", "gpsum");
    sum.innerHTML = all.length ? `<b>${all.length}</b> runes · indices <b>${all.join(" ")}</b><br>prime sum <b>${total}</b>${isPrime(total) ? " (prime)" : ""} · mod 29 <b>${total % 29}</b> · as a Vigenère key: <code>${JSON.stringify({ op: "vigenere", key: all })}</code>` : "";
    gout.replaceChildren(box, sum);
  }
  if (gin) { gin.addEventListener("input", gematria); gematria(); }

  // copy buttons
  document.addEventListener("click", e => {
    const b = e.target.closest("button.copy"); if (!b || b.dataset.copy == null) return;   // styled like copy buttons, not one
    const done = () => { const t = b.textContent; b.textContent = "copied ✓"; setTimeout(() => (b.textContent = t), 1400); };
    if (navigator.clipboard) navigator.clipboard.writeText(b.dataset.copy).then(done, () => prompt("Copy:", b.dataset.copy));
    else prompt("Copy:", b.dataset.copy);
  });

  // View toggles: <div class=toggle data-for=ID><button data-show=V> shows the child [data-view=V] of #ID, hides the rest.
  document.querySelectorAll(".toggle").forEach(tg => tg.addEventListener("click", e => {
    const b = e.target.closest("button[data-show]"); if (!b) return;
    const box = document.getElementById(tg.dataset.for); if (!box) return;
    tg.querySelectorAll("button").forEach(x => x.classList.toggle("on", x === b));
    box.querySelectorAll(":scope > [data-view]").forEach(v => { v.hidden = v.dataset.view !== b.dataset.show; });
  }));

  // Tasks: search, filter, group, list or cards; the map fades what the filters hide; a link to a task opens it.
  const tl = document.getElementById("t-list");
  if (tl) {
    const items = [...tl.querySelectorAll("details.task")], q = $("#t-q"), fs = $("#t-state"), ff = $("#t-field"), fg = $("#t-group");
    const label = { state: x => x.querySelector(".stag").textContent, field: x => x.dataset.field.split("|")[0], region: x => x.dataset.region,
                    question: x => x.dataset.question };
    const order = items.slice();
    function apply() {
      const words = q.value.toLowerCase().split(/\s+/).filter(Boolean); let n = 0;
      tl.querySelectorAll("h4.tgroup").forEach(h => h.remove());
      const shown = new Set();
      for (const x of items) {
        const ok = words.every(w => x.dataset.text.includes(w)) && (!fs.value || x.dataset.state === fs.value)
          && (!ff.value || x.dataset.field.split("|").includes(ff.value));
        x.hidden = !ok; if (ok) { n++; shown.add(x.dataset.id); }
      }
      let list = order.slice();
      if (fg.value) {
        const key = label[fg.value], groups = new Map();
        for (const x of list) { const k = key(x); if (!groups.has(k)) groups.set(k, []); groups.get(k).push(x); }
        const keys = [...groups.keys()].sort((a, b) => fg.value === "region" ? (parseInt(a.replace(/\D+/, "")) || 0) - (parseInt(b.replace(/\D+/, "")) || 0) : 0);
        list = [];
        for (const k of keys) {
          const vis = groups.get(k).filter(x => !x.hidden).length; if (!vis) { list.push(...groups.get(k)); continue; }
          const h = document.createElement("h4"); h.className = "tgroup"; h.textContent = `${k} (${vis})`; list.push(h, ...groups.get(k));
        }
      }
      list.forEach(x => tl.appendChild(x));
      $("#t-count").textContent = `${n} of ${items.length} tasks`;
      $("#t-none").hidden = n > 0;
      document.querySelectorAll(".taskmap .tnode").forEach(a => a.classList.toggle("dim", !shown.has(a.dataset.id)));
      document.querySelectorAll(".taskmap line[data-to]").forEach(l => l.classList.toggle("dim", !(shown.has(l.dataset.to) && shown.has(l.dataset.from))));
    }
    [q, fs, ff, fg].forEach(x => x.addEventListener("input", apply)); apply();
    const open = () => { const m = /^#task-(.+)$/.exec(location.hash); const x = m && document.getElementById("task-" + decodeURIComponent(m[1]));
      if (x) { if (x.hidden) { q.value = ""; fs.value = ""; ff.value = ""; apply(); } x.open = true;
        tl.scrollTop = x.offsetTop - 8; tl.scrollIntoView({ block: "start" }); } };
    window.addEventListener("hashchange", open); open();
  }

  // Topics: search box and tag buttons (also ?tag=... in the address).
  const tpl = document.getElementById("tp-list");
  if (tpl) {
    const cards = [...tpl.querySelectorAll(".tcard")], q = $("#tp-q"), btns = [...document.querySelectorAll(".tagbtn")];
    let tag = new URLSearchParams(location.search).get("tag") || "";
    const res = $("#tp-result");
    function apply() {
      const words = q.value.toLowerCase().split(/\s+/).filter(Boolean); const hits = [];
      for (const c of cards) {
        const ok = words.every(w => c.dataset.text.includes(w)) && (!tag || c.dataset.tags.split("|").includes(tag));
        c.hidden = !ok; if (ok) hits.push(c);
      }
      btns.forEach(b => b.classList.toggle("on", b.dataset.tag === tag));
      $("#tp-none").hidden = hits.length > 0;
      if (res) {                                     // say what the filter did, with the matching topics as links
        res.hidden = !(tag || words.length) || !hits.length; res.textContent = "";
        if (!res.hidden) {
          res.append(`${hits.length} topic${hits.length === 1 ? "" : "s"}${tag ? ` tagged “${tag}”` : ""}${words.length ? ` matching “${q.value.trim()}”` : ""}: `);
          hits.forEach((c, i) => { const a = document.createElement("a"); a.href = c.getAttribute("href"); a.textContent = c.querySelector("b").textContent;
            if (i) res.append(", "); res.append(a); });
          const all = document.createElement("button"); all.className = "linkbtn"; all.textContent = "show all";
          all.addEventListener("click", () => { tag = ""; q.value = ""; apply(); setUrl(); }); res.append(" · ", all);
        }
      }
    }
    function setUrl() { const u = new URL(location.href); tag ? u.searchParams.set("tag", tag) : u.searchParams.delete("tag"); history.replaceState(null, "", u); }
    btns.forEach(b => b.addEventListener("click", () => {
      tag = tag === b.dataset.tag ? "" : b.dataset.tag; apply(); setUrl();
      const r = (res && !res.hidden ? res : tpl).getBoundingClientRect();
      if (tag && (r.top < 0 || r.bottom > innerHeight)) (res && !res.hidden ? res : tpl).scrollIntoView({ block: "center", behavior: "smooth" });
    }));
    q.addEventListener("input", apply); apply();
  }

  // Front-page records: search, result, and how recent (newest 20 by default; the list is already newest first).
  const rl = document.getElementById("r2-list");
  if (rl) {
    const recs = [...rl.querySelectorAll("details.rec")], rq = $("#r2-q"), rr = $("#r2-result"), rw = $("#r2-when");
    function show() {
      const words = rq.value.toLowerCase().split(/\s+/).filter(Boolean), w = rw.value;
      const since = /^\d+$/.test(w) && w !== "20" ? new Date(Date.now() - w * 864e5).toISOString().slice(0, 10) : "";
      let n = 0, total = 0;
      for (const x of recs) {
        let ok = words.every(k => x.dataset.text.includes(k)) && (!rr.value || x.dataset.result === rr.value) && (!since || x.dataset.date >= since);
        if (ok) total++;
        if (ok && w === "20" && n >= 20) ok = false;
        x.hidden = !ok; if (ok) n++;
      }
      $("#r2-count").textContent = n < total ? `${n} of ${total} matching` : `${n} records`;
      $("#r2-none").hidden = n > 0;
    }
    [rq, rr, rw].forEach(x => x.addEventListener("input", show)); show();
  }
})();

