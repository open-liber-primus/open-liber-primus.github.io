"""Topic reports: one readable, tagged write-up per cipher, method or question, backed by citations that resolve.

A topic is a Markdown file topics/<id>.md with a header:
    ---
    title: Alberti cipher (cipher disk)
    tags: alberti, cipher disk, polyalphabetic
    status: partly ruled out          (ruled out | partly ruled out | open | untested)
    summary: one or two plain sentences
    ops: shift, vigenere              (ops whose records belong here; gathered automatically)
    keywords: alberti, disk           (words that pull in claims from elsewhere)
    related: repeating-key            (other topic ids)
    ---
and a body in plain Markdown (## headings, - lists, **bold**, `code`, [text](url)). Claims cite their evidence:
    [record:<id>]   a record (must exist; shown with its verdict)
    [analysis:<id>] an analysis on the Analyses page      [kind:<id>] a row of Possible ciphers
    [fact:<id>]     a fact on the Facts page                [task:<id>] a task     [topic:<id>] another topic
    [issue:<n>]     a GitHub issue (context, not evidence)
bin/olp topics checks every citation resolves; bin/olp topic <id> --check re-runs every cited record.
"""
import html, json, os, re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIR = os.path.join(ROOT, "topics")
STATUSES = ("ruled out", "partly ruled out", "open", "untested")
CITE = re.compile(r"\[(record|analysis|kind|fact|task|topic|issue):([A-Za-z0-9._#-]+)\]")
FIGURE = re.compile(r"^\[figure:(kind|analysis|fact):([A-Za-z0-9._#-]+)\]$")
QUOTE = re.compile(r"^\[quote:([A-Za-z0-9._-]+)\]$")


def _sources_file(): return json.load(open(os.path.join(ROOT, "olp", "data", "sources.json"), encoding="utf-8"))


def sources():
    """Quotes from other people that support a claim: olp/data/sources.json."""
    return {s["id"]: s for s in _sources_file()["sources"]}


DISCORD = "check cicada discord, solving cicada section"


def source_problems(s, supportable):
    """Reasons a quote entry is malformed ([] if fine). supportable: fact and topic ids it may support."""
    bad = [f"missing {k}" for k in ("id", "by", "quote", "date", "supports") if not s.get(k)]
    if bool(s.get("url")) == bool(s.get("where")): bad.append('give exactly one of "url" (a web page) or "where" (e.g. a Discord post)')
    if s.get("url") and not s["url"].startswith("https://"): bad.append("url must start with https://")
    if s.get("where") and s["where"] != DISCORD: bad.append(f'"where" must be {DISCORD!r}')
    if s.get("date") and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", s["date"]): bad.append("date must be YYYY-MM-DD")
    bad += [f"supports {x!r}, which is no fact or topic" for x in s.get("supports", []) if x not in supportable]
    return bad


def attribution(s, esc=html.escape):
    """Who, where and when, as HTML; 'independently' only when the source is dated before this project began."""
    start = _sources_file().get("project_start", "")
    who = (f"<a href='{esc(s['url'])}' rel=noopener>{esc(s['by'])}</a>" if s.get("url")
           else f"{esc(s['by'])} on Discord{' #' + esc(s['channel']) if s.get('channel') else ''} ({esc(s['where'])})")
    when = esc(s.get("date", ""))
    return who + (f", {when} (independent: before this project began)" if when and when < start else f", {when}")


def _norm(t):
    """Text without Markdown emphasis, code marks and line breaks, for checking that a quote appears in its source."""
    return re.sub(r"\s+", " ", re.sub(r"[*_`]", "", t)).strip().lower()


def check_source(s, fetch=None):
    """FOUND / MISSING / UNREACHABLE / MANUAL (no web page, e.g. Discord): is the quote really at its source?"""
    if not s.get("url"): return "MANUAL"
    try:
        import urllib.request
        url = re.sub(r"https://github.com/([^/]+/[^/]+)/blob/", r"https://raw.githubusercontent.com/\1/", s["url"])   # the file, not the page
        wiki = re.match(r"(https://[a-z0-9-]+\.fandom\.com)/wiki/[^?#]+\?oldid=(\d+)$", url)                        # a pinned wiki revision:
        if wiki: url = f"{wiki.group(1)}/api.php?action=parse&oldid={wiki.group(2)}&prop=wikitext&format=json"   # its source text
        text = fetch(url) if fetch else urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "olp-sources"}), timeout=30).read().decode("utf-8", "replace")
        if wiki: text = json.loads(text)["parse"]["wikitext"]["*"]
    except Exception: return "UNREACHABLE"
    return "FOUND" if _norm(s["quote"]) in _norm(text) else "MISSING"
CLOSED = ("ruled out", "partly ruled out")
ANALYSES = {"independent-key", "chain-key", "closing", "open"}


def load():
    out = []
    for f in sorted(os.listdir(DIR)) if os.path.isdir(DIR) else []:
        if not f.endswith(".md"): continue
        raw = open(os.path.join(DIR, f), encoding="utf-8").read()
        m = re.match(r"---\n(.*?)\n---\n(.*)", raw, re.S)
        if not m: raise ValueError(f"{f}: missing the --- header ---")
        head = {}
        for line in m.group(1).splitlines():
            if ":" in line: k, v = line.split(":", 1); head[k.strip()] = v.strip()
        t = {"id": f[:-3], "file": f"topics/{f}", "body": m.group(2), **head}
        for k in ("tags", "ops", "keywords", "related"):
            t[k] = [x.strip() for x in t.get(k, "").split(",") if x.strip()]
        out.append(t)
    return out


def problems(t, ids, tasks, kinds, facts, topic_ids, closing=None):
    bad = [f"missing {k}" for k in ("title", "status", "summary") if not t.get(k)]
    if t.get("status") and t["status"] not in STATUSES: bad.append(f"status must be one of {STATUSES}")
    if not t["tags"]: bad.append("needs at least one tag")
    known = {"record": ids, "task": tasks, "kind": kinds, "fact": facts, "topic": topic_ids, "analysis": ANALYSES}
    for kind, ref in CITE.findall(t["body"]):
        if kind != "issue" and ref not in known[kind]: bad.append(f"[{kind}:{ref}] does not resolve")
    bad += [f"related topic {r!r} does not exist" for r in t["related"] if r not in topic_ids]
    figs = [FIGURE.match(l.strip()).groups() for l in t["body"].splitlines() if FIGURE.match(l.strip())]
    srcs = sources()
    bad += [f"[quote:{q}] is not in olp/data/sources.json" for q in (QUOTE.match(l.strip()).group(1) for l in t["body"].splitlines() if QUOTE.match(l.strip())) if q not in srcs]
    bad += [f"[figure:{k}:{r}] does not resolve" for k, r in figs if r not in known[k]]
    from .figures import FACT_FIGURES
    bad += [f"[figure:fact:{r}]: this fact has no figure (drawable: {sorted(FACT_FIGURES)})" for k, r in figs if k == "fact" and r in facts and r not in FACT_FIGURES]
    if t.get("status") in CLOSED:              # a closed (or partly closed) branch must show its evidence
        if not figs: bad.append(f"status {t['status']!r} needs at least one figure ([figure:kind|analysis|fact:...])")
        if not closing or not any((k in ("kind", "analysis") and r in closing) or (k == "record" and r in closing) for k, r in CITE.findall(t["body"])):
            bad.append(f"status {t['status']!r} needs a citation to evidence that rules something out (a ruled-out class test or an analysis)")
    return bad


def closing_evidence(records):
    """Ids that rule something out: kinds of cipher with a ruled-out class test on an unsolved section, those class-test
    records, and the analyses that close a branch."""
    from . import records as R
    classes = json.load(open(os.path.join(ROOT, "olp", "data", "classes.json"), encoding="utf-8"))["classes"]
    key = {R.canon([c["cipher"], c["statistic"]]): c["id"] for c in classes}
    out = {"independent-key"}
    for r in records:
        if r.get("kind") == "class_test" and r["outcome"] == "excluded" and (r["region"].get("segment") not in (1, 5, 16)):
            out.add(r["id"]); k = key.get(R.canon([r["cipher"], r["statistic"]]))
            if k: out.add(k)
    return out


def cited_records(t): return [ref for kind, ref in CITE.findall(t["body"]) if kind == "record"]


def render(body, link, figure=None, quote=None):
    """Small, safe Markdown: escape everything, then add headings, lists, emphasis, code, links and citations."""
    out, para, lst, nfig = [], [], [], [0]
    def inline(s):
        s = html.escape(s, quote=False)
        s = re.sub(r"`([^`]+)`", r"<code>\1</code>", s)
        s = re.sub(r"\*\*([^*]+)\*\*", r"<b>\1</b>", s)
        s = re.sub(r"(?<![*\w])\*([^*]+)\*(?!\w)", r"<i>\1</i>", s)
        s = re.sub(r"\[([^\]]+)\]\((https?://[^)\s]+)\)", lambda m: f"<a href='{m.group(2)}' rel=noopener>{m.group(1)}</a>", s)
        return CITE.sub(lambda m: link(m.group(1), m.group(2)), s)
    def flush():
        if para: out.append("<p>" + inline(" ".join(para)) + "</p>"); para.clear()
        if lst: out.append("<ul>" + "".join(f"<li>{inline(x)}</li>" for x in lst) + "</ul>"); lst.clear()
    for line in body.splitlines():
        if not line.strip(): flush(); continue
        fg = FIGURE.match(line.strip())
        if fg and figure:
            flush(); svg, cap = figure(*fg.groups()); nfig[0] += 1
            out.append(f"<figure class=tfig>{svg}<figcaption><b>Figure {nfig[0]}.</b> {cap}</figcaption></figure>"); continue
        qt = QUOTE.match(line.strip())
        if qt and quote: flush(); out.append(quote(qt.group(1))); continue
        h = re.match(r"(#{2,3})\s+(.*)", line)
        if h: flush(); out.append(f"<h{len(h.group(1))}>{inline(h.group(2))}</h{len(h.group(1))}>"); continue
        li = re.match(r"\s*[-*]\s+(.*)", line)
        if li:
            if para: flush()
            lst.append(li.group(1)); continue
        if lst and line.startswith("  "): lst[-1] += " " + line.strip(); continue
        if lst: flush()
        para.append(line.strip())
    flush()
    return "".join(out)


def auto_evidence(t, records, tasks):
    """Records and tasks that use the topic's ops, ideas and claims that mention its keywords: gathered, not written."""
    ops = set(t["ops"]); kw = [k.lower() for k in t["keywords"]]
    def uses(steps): return bool(ops & {s.get("op") for s in steps if isinstance(s, dict)})
    ev = {"searches": [], "class_tests": [], "tasks": [], "ideas": [], "claims": []}
    for r in records:
        k = r.get("kind")
        if k == "search" and ops and uses(r["family"]["steps"]): ev["searches"].append(r)
        elif k == "class_test" and ops and uses(r["cipher"]["steps"]): ev["class_tests"].append(r)
        elif k == "idea" and (ops and uses(r["test"].get("cipher", {}).get("steps", [])) or any(w in r["statement"].lower() for w in kw)): ev["ideas"].append(r)
        elif k == "report" and kw and any(w in (r["method"] + " " + r["result"]).lower() for w in kw): ev["claims"].append(r)
    for x in tasks:
        steps = (x.get("family") or {}).get("steps", [])
        text = (x.get("title", "") + " " + x.get("statement", "")).lower()
        if (ops and uses(steps)) or any(w in text for w in kw): ev["tasks"].append(x)
    return ev
