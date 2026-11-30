"""Figures for topic reports: drawn from the same records and simulations the checker re-runs, never by hand.

  [figure:kind:<id>]       a kind of cipher, section by section: the middle 98% of what its simulated ciphers give on
                           English of each section's length, and the real section; solved controls alongside
  [figure:analysis:independent-key]   each section's rate of repeated neighbours (with its 95% range) against the
                           least any key independent of the plaintext could give
  [figure:fact:<id>]       a fact's main measurement against random runes (and English where that is meaningful)
  [figure:record:<id>]     a measurement profile (mutual information by distance)
Server-side SVG with hover titles; no script needed.
"""
import html, json, math, os, random
from . import classtest as CT, corpus, records as R, stats as ST
from .runes import N

ROOT = R.ROOT
W, H, L, B, T, RM = 760, 250, 62, 40, 14, 120     # width, height, left, bottom, top, right margin (room for line labels)
UNSOLVED = [7, 8, 9, 11, 12, 13, 14, 15]
CONTROLS = [1, 5, 16]
_CACHE = {}


def esc(s): return html.escape(str(s), quote=True)


def _ticks(lo, hi, k=5):
    span = (hi - lo) or abs(hi) or 1; raw = span / k; mag = 10 ** math.floor(math.log10(raw))
    step = next(m * mag for m in (1, 2, 2.5, 5, 10) if m * mag >= raw)
    t0 = math.floor(lo / step) * step; out = [round(t0, 10)]
    while out[-1] < hi - step * 1e-9: out.append(round(out[-1] + step, 10))
    return out


def _f(v): return f"{v:,.0f}" if abs(v) >= 100 else (f"{v:.3g}" if v else "0")


def _frame(lo, hi, ylabel, xlabel, cols):
    ticks = _ticks(lo, hi); lo, hi = ticks[0], ticks[-1]; pw, ph = W - L - RM, H - T - B
    Y = lambda v: T + ph - (v - lo) / ((hi - lo) or 1) * ph
    o = [f'<svg class="fig" viewBox="0 0 {W} {H}" width="100%" role="img" aria-label="{esc(ylabel)}">']
    for t in ticks:
        o.append(f'<line x1="{L}" x2="{L + pw}" y1="{Y(t):.1f}" y2="{Y(t):.1f}" class="gridl"/><text x="{L - 8}" y="{Y(t) + 4:.1f}" text-anchor="end" class="tick">{_f(t)}</text>')
    o.append(f'<text transform="translate(14,{T + ph / 2}) rotate(-90)" text-anchor="middle" class="axt">{esc(ylabel)}</text>')
    o.append(f'<text x="{L + pw / 2}" y="{H - 6}" text-anchor="middle" class="axt">{esc(xlabel)}</text>')
    return o, Y, pw, ph


def _hline(o, Y, pw, y, label, cls="refl2"):
    o.append(f'<line x1="{L}" x2="{L + pw}" y1="{Y(y):.1f}" y2="{Y(y):.1f}" class="{cls}"/>'
             f'<text x="{L + pw + 6}" y="{Y(y) + 4:.1f}" class="reflab">{esc(label)}</text>')


def strip(cols, ylabel, xlabel, refs=()):
    """cols: [{label, lo, hi, mid, value, ok (True: inside/standing), control, tip}] -> SVG."""
    vals = [v for c in cols for v in (c["lo"], c["hi"], c["value"]) if v is not None] + [y for y, _ in refs]
    o, Y, pw, ph = _frame(min(vals), max(vals), ylabel, xlabel, cols)
    cw = pw / len(cols)
    for i, c in enumerate(cols):
        cx = L + cw * (i + 0.5)
        o.append(f'<g class=col><title>{esc(c["tip"])}</title><rect x="{L + cw * i:.1f}" y="{T}" width="{cw:.1f}" height="{ph}" '
                 f'class="{"ctrlband" if c["control"] else "colband"}"/>')
        if c["lo"] is not None:
            o.append(f'<line x1="{cx:.1f}" x2="{cx:.1f}" y1="{Y(c["hi"]):.1f}" y2="{Y(c["lo"]):.1f}" class="simbar"/>')
            if c.get("mid") is not None: o.append(f'<line x1="{cx - 6:.1f}" x2="{cx + 6:.1f}" y1="{Y(c["mid"]):.1f}" y2="{Y(c["mid"]):.1f}" class="simmid"/>')
        if c.get("floor") is not None:
            o.append(f'<line x1="{cx - 9:.1f}" x2="{cx + 9:.1f}" y1="{Y(c["floor"]):.1f}" y2="{Y(c["floor"]):.1f}" class="floor"/>')
        o.append(f'<circle cx="{cx:.1f}" cy="{Y(c["value"]):.1f}" r="5" class="{"dot-in" if c["ok"] else "dot-out"}"/></g>')
        o.append(f'<text x="{cx:.1f}" y="{T + ph + 16}" text-anchor="middle" class="tick">{esc(c["label"])}</text>')
    for y, lab in refs: _hline(o, Y, pw, y, lab)
    return "".join(o) + "</svg>"


def profile(xs, ys, ylabel, xlabel, band=None, refs=(), highlight=()):
    """A line of dots over x, with an optional random band [(lo, hi)] per x and labelled reference lines."""
    vals = list(ys) + [v for b in (band or []) for v in b] + [y for y, _ in refs]
    o, Y, pw, ph = _frame(min(vals), max(vals), ylabel, xlabel, xs)
    X = lambda x: L + (x - xs[0]) / ((xs[-1] - xs[0]) or 1) * pw
    if band:
        top = " ".join(f"{X(x):.1f},{Y(b[1]):.1f}" for x, b in zip(xs, band))
        bot = " ".join(f"{X(x):.1f},{Y(b[0]):.1f}" for x, b in reversed(list(zip(xs, band))))
        o.append(f'<polygon points="{top} {bot}" class="randband"/>')
    o.append('<polyline points="' + " ".join(f"{X(x):.1f},{Y(y):.1f}" for x, y in zip(xs, ys)) + '" class="profl"/>')
    for x, y in zip(xs, ys):
        hi = x in highlight
        o.append(f'<circle cx="{X(x):.1f}" cy="{Y(y):.1f}" r="{5 if hi else 2.2}" class="{"dot-out" if hi else "pdot"}"><title>{esc(xlabel)} {x}: {_f(y)}</title></circle>')
    step = max(1, len(xs) // 10)
    for x in xs[::step]: o.append(f'<text x="{X(x):.1f}" y="{T + ph + 16}" text-anchor="middle" class="tick">{x}</text>')
    for y, lab in refs: _hline(o, Y, pw, y, lab)
    return "".join(o) + "</svg>"


def hbars(rows, xlabel):
    """Horizontal bars: rows [(label, value, highlight)] -> SVG."""
    h = 34 * len(rows) + 46; lw = 250; pw = W - lw - 70; mx = max(v for _, v, _ in rows) * 1.1
    o = [f'<svg class="fig" viewBox="0 0 {W} {h}" width="100%" role="img" aria-label="{esc(xlabel)}">']
    for i, (lab, v, hl) in enumerate(rows):
        y = 14 + i * 34; w_ = v / mx * pw
        o.append(f'<g class=col><title>{esc(lab)}: {v:.2f}%</title><text x="{lw - 10}" y="{y + 16}" text-anchor="end" class="axt">{esc(lab)}</text>'
                 f'<rect x="{lw}" y="{y + 3}" width="{w_:.1f}" height="18" rx="3" class="{"hbar-hl" if hl else "hbar"}"/>'
                 f'<text x="{lw + w_ + 6:.1f}" y="{y + 17}" class="tick">{v:.2f}%</text></g>')
    o.append(f'<text x="{lw + pw / 2}" y="{h - 8}" text-anchor="middle" class="axt">{esc(xlabel)}</text>')
    return "".join(o) + "</svg>"


def _q(xs, q):
    s = sorted(xs); i = q * (len(s) - 1); a = int(math.floor(i)); b = min(a + 1, len(s) - 1)
    return s[a] + (s[b] - s[a]) * (i - a)


def kind_figure(kind_id, records):
    """A kind of cipher, section by section, from its class-test records."""
    CL = {c["id"]: c for c in json.load(open(os.path.join(ROOT, "olp", "data", "classes.json"), encoding="utf-8"))["classes"]}
    cl = CL[kind_id]; key = R.canon([cl["cipher"], cl["statistic"]])
    recs = {r["region"].get("segment"): r for r in records if r.get("kind") == "class_test" and R.canon([r["cipher"], r["statistic"]]) == key}
    cols = []
    for k in UNSOLVED + CONTROLS:
        r = recs.get(k)
        if not r: continue
        ck = ("kind", r["id"])
        if ck not in _CACHE: _CACHE[ck] = CT.run(r, keep=True)
        sims = _CACHE[ck]["sims"]; ok = r["outcome"] != "excluded"
        cols.append({"label": f"{k}{'*' if k in CONTROLS else ''}", "lo": _q(sims, 0.01), "hi": _q(sims, 0.99), "mid": _q(sims, 0.5), "value": r["value"],
                     "ok": ok, "control": k in CONTROLS,
                     "tip": f"section {k}{' (solved: a control)' if k in CONTROLS else ''}: this text {r['value']:g}; {r['draws']} simulated ciphers of this kind give "
                            f"{_f(_q(sims, 0.01))} to {_f(_q(sims, 0.99))} (middle 98%) · {'not ruled out' if ok else 'ruled out'}"})
    name = {"periodic_ioc": "IoC, best key length", "ioc": "IoC", "doublets": "repeated neighbours",
            "lag_z": "repeats at key periods (sd)"}.get(cl["statistic"], cl["statistic"])
    svg = strip(cols, name, "section (* = solved control)")
    draws = next((q["draws"] for q in recs.values()), 199)
    cap = (f"<b>{esc(cl['name'])}.</b> Grey bars: the middle 98% of what {draws} randomly drawn ciphers of this kind give on English "
           "of each section's length; tick: their median. Dot: the real section, blue where the kind is ruled out, green where it stands. "
           "Starred sections are solved controls: a kind they really use must stay green.")
    return svg, cap


def bound_figure(records):
    """The independent-key bound: each section's repeated-neighbour rate with its 95% range, and the floor."""
    from . import analyses as A
    res = A.doublet_bound(records); c = corpus.load(); cols = []
    for r in res["regions"]:
        if "segments" in r["region"]: continue
        k = r["region"]["segment"]; n = r["runes"] - 1; p = r["observed"] / n
        se = math.sqrt(max(p * (1 - p), 1e-9) / n); floor = r["least_expected"] / n * 100
        cols.append({"label": f"{k}{'*' if r['control'] else ''}", "lo": max(0, (p - 1.96 * se) * 100), "hi": (p + 1.96 * se) * 100, "mid": None,
                     "value": p * 100, "floor": floor, "ok": r["control"], "control": r["control"],
                     "tip": f"section {k}: {r['observed']} repeated neighbours in {n:,} pairs ({p * 100:.2f}%); the least an independent key gives: {floor:.2f}%"})
    whole = res["regions"][0]
    svg = strip(cols, "% repeated neighbours", "section (* = solved control)", refs=[(100 / N, "random runes"), (whole["least_expected"] / (whole["runes"] - 1) * 100, "floor, all together")])
    cap = ("Dot: the share of neighbouring pairs that are the same rune, with its 95% range. Red dash: the least any key independent of the "
           "plaintext could give on that section (cautious, this book's English). The unsolved sections sit below or near their floors; "
           "together they fall far below it (chance " + f"{whole['p']:.0e}" + "). The solved controls, which use independent keys, sit well above.")
    return svg, cap


def _random_periodic(n, periods, draws=12):
    ck = ("periodic", n, len(periods))
    if ck not in _CACHE:
        rng = random.Random(f"olp-fig-periodic-{n}"); per = {p: [] for p in periods}
        for _ in range(draws):
            v = ST.periodic_ioc([rng.randrange(N) for _ in range(n)], None, None, {"periods": periods})
            for p in periods: per[p].append(v[str(p)])
        _CACHE[ck] = [(min(per[p]), max(per[p])) for p in periods]
    return _CACHE[ck]


def fact_figure(fact_id, records):
    by = {r["id"]: r for r in records}
    F = {f["id"]: f for f in json.load(open(os.path.join(ROOT, "olp", "data", "facts.json"), encoding="utf-8"))["facts"]}
    r = by[F[fact_id]["records"][0]]; v = r["value"]; c = corpus.load(); a, b = c.span(r["region"]); n = b - a
    if r["statistic"] == "lag_coincidences":
        xs = sorted(int(k) for k in v); ys = [v[str(x)] for x in xs]
        band = [((n - x) / N - 2 * math.sqrt((n - x) / N), (n - x) / N + 2 * math.sqrt((n - x) / N)) for x in xs]
        return (profile(xs, ys, "equal pairs", "distance between the runes", band=band, highlight={1}),
                "Each dot: how many pairs of runes this far apart are the same rune. Shaded: where random runes fall (about 95%). "
                "Only distance 1, next-door neighbours, falls out: far below.")
    if r["statistic"] == "periodic_ioc":
        xs = sorted(int(k) for k in v); ys = [v[str(x)] for x in xs]
        return (profile(xs, ys, "IoC of the columns", "assumed key length", band=_random_periodic(n, xs), refs=[(1.79, "English")]),
                "If a key of length L repeated, splitting the text into L columns would make each column as uneven as English (about 1.8). "
                "Each dot: the real text split for that L. Shaded: the range of 12 random rune sequences of the same length. No length stands out.")
    if r["statistic"] == "doublets":
        from . import power as P
        t = P.control_text(); eng = sum(1 for i in range(1, len(t)) if t[i] == t[i - 1]) / (len(t) - 1) * 100
        rows = [("the unsolved pages (7–15)", v / (n - 1) * 100, True), ("random runes", 100 / N, False), ("English (solved pages, plain)", eng, False)]
        for k, rid in ((1, "classtest-seg01-repeating-key-doublets"), (5, "classtest-seg05-repeating-key-doublets"), (16, "classtest-seg16-prime-streams-doublets")):
            if rid in by:
                a2, b2 = c.span({"segment": k}); rows.append((f"solved section {k}, encrypted", by[rid]["value"] / (b2 - a2 - 1) * 100, False))
        return hbars(rows, "neighbouring runes that are the same (% of pairs)"), ("The unsolved pages repeat a rune next to itself far less "
                "often than random runes, English, or the solved sections in their encrypted form.")
    if fact_id == "flat-frequencies" and "unsolved-frequencies" in by:
        from .site import bar_chart
        fq = by["unsolved-frequencies"]["value"]; tot = sum(fq); eng = ST.english_unigram()
        from .runes import TABLE
        svg = bar_chart([(TABLE[i][0], fq[i]) for i in range(N)], [tot / N] * N, [tot * q for q in eng], "rune", "how often it appears", w=W, h=230)
        return svg, ("Bars: how often each of the 29 runes appears on the unsolved pages. White line: perfectly even. Yellow diamonds: what "
                     "English in runes would give. The pages are as even as random runes; English is not.")
    if r["statistic"] in ("ioc", "entropy", "adjacent_mi"):
        from .site import stat_reference
        cols = []
        for rid in F[fact_id]["records"]:
            q = by.get(rid)
            if not q or q["statistic"] != r["statistic"] or not isinstance(q["value"], (int, float)): continue
            a2, b2 = c.span(q["region"]); ref = stat_reference(q["statistic"], q["params"], b2 - a2)
            lab = f"lag {q['params']['lag']}" if q["statistic"] == "adjacent_mi" else q["statistic"]
            cols.append({"label": lab, "lo": ref["random"][1], "hi": ref["random"][2], "mid": None, "value": q["value"], "ok": True, "control": False,
                         "tip": f"{lab}: this text {q['value']:g}; random runes {ref['random'][1]:.4g} to {ref['random'][2]:.4g}; English {ref['english']}"})
        eng = stat_reference(r["statistic"], r["params"], n)["english"]
        return (strip(cols, {"ioc": "IoC", "entropy": "entropy (bits)", "adjacent_mi": "mutual information (bits)"}[r["statistic"]], "measurement",
                      refs=[(eng, "English")] if eng is not None and r["statistic"] != "entropy" else ()),
                "Dot: the unsolved pages. Grey bar: the middle 95% of random runes of the same length. The line: English. The text sits inside "
                "the random range, far from English.")
    raise ValueError(f"no figure for fact {fact_id}")


def figure(kind, ref, records):
    """(svg, caption) for a [figure:kind:ref] line."""
    if kind == "kind": return kind_figure(ref, records)
    if kind == "analysis" and ref == "independent-key": return bound_figure(records)
    if kind == "fact": return fact_figure(ref, records)
    raise ValueError(f"unknown figure {kind}:{ref}")
