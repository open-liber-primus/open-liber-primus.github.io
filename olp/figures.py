"""Figures for topic reports: drawn from the same records and simulations the checker re-runs, never by hand.

  [figure:kind:<id>]       a kind of cipher, section by section: box plots of what its simulated ciphers give on
                           English of each section's length, the real section, and a verdict under each section
  [figure:analysis:independent-key]   each section's rate of repeated neighbours (95% interval) against the least
                           any key independent of the plaintext could give
  [figure:fact:<id>]       a fact's measurement against random runes (and English where that is meaningful)

Every figure states its conclusion in a headline computed from the data, so the plot alone says why. Style: a white
panel like a journal figure; black axes with outward ticks, a faint grid, the Okabe-Ito colour-blind-safe palette,
different marker shapes as well as colours, a legend. Plain SVG with hover titles; no script.
"""
import html, json, math, os, random
from . import classtest as CT, corpus, records as R, stats as ST
from .runes import N

ROOT = R.ROOT
UNSOLVED = [7, 8, 9, 11, 12, 13, 14, 15]
CONTROLS = [1, 5, 16]
_CACHE = {}
BLUE, VERM, GREEN, ORANGE, GREY = "#0072B2", "#D55E00", "#009E73", "#E69F00", "#7a7a7a"     # Okabe-Ito
STYLE = ("<style>.pub text{font-family:Helvetica,Arial,sans-serif;fill:#1a1a1a}.pub .tk{font-size:11px}.pub .ax{font-size:12.5px}"
         ".pub .ttl{font-size:14px;font-weight:700}.pub .sub{font-size:12px;fill:#444}.pub .lg{font-size:11.5px}.pub .rl{font-size:11px}"
         ".pub .vd{font-size:10.5px;font-weight:700}.pub .axis{stroke:#000;stroke-width:1}.pub .grid{stroke:#ebebeb;stroke-width:1}"
         ".pub .box{fill:#d9d9d9;stroke:#4d4d4d;stroke-width:1}.pub .wh{stroke:#4d4d4d;stroke-width:1}.pub .med{stroke:#000;stroke-width:1.6}"
         ".pub .ci{stroke:#1a1a1a;stroke-width:1.2}.pub .ctrl{fill:#eef6f1}.pub .band{fill:#e4e4e4}"
         f".pub .out{{fill:{BLUE};stroke:#fff;stroke-width:1}}.pub .in{{fill:{GREEN};stroke:#fff;stroke-width:1}}"
         f".pub .floor{{stroke:{VERM};stroke-width:2.2}}.pub .ref{{stroke:{GREY};stroke-width:1.2;stroke-dasharray:5 3}}"
         f".pub .refE{{stroke:{ORANGE};stroke-width:1.4;stroke-dasharray:5 3}}.pub .line{{fill:none;stroke:{BLUE};stroke-width:1.2}}"
         f".pub .pt{{fill:{BLUE}}}.pub .hl{{fill:{VERM}}}.pub .bar{{fill:#a6a6a6}}.pub .barH{{fill:{BLUE}}}"
         f".pub .vout{{fill:#1a1a1a}}.pub .vin{{fill:#1a1a1a;font-weight:400}}.pub .vn{{fill:#5f5f5f;font-weight:400}}.pub g.c:hover .hov{{fill:rgba(0,0,0,.04)}}</style>")


def esc(s): return html.escape(str(s), quote=True)


def _ticks(lo, hi, k=5):
    span = (hi - lo) or abs(hi) or 1; raw = span / k; mag = 10 ** math.floor(math.log10(raw))
    step = next(m * mag for m in (1, 2, 2.5, 5, 10) if m * mag >= raw)
    t0 = math.floor(lo / step) * step; out = [round(t0, 10)]
    while out[-1] < hi - step * 1e-9: out.append(round(out[-1] + step, 10))
    return out


def _f(v): return f"{v:,.0f}" if abs(v) >= 100 else (f"{v:.3g}" if v else "0")


def _tickfmt(ticks):
    """One format for a whole axis, with as many decimals as the tick step needs (0.975, 1.000, 1.025 ...)."""
    step = abs(ticks[1] - ticks[0]) if len(ticks) > 1 else 1; d = 0
    while d < 6 and abs(round(step, d) - step) > 1e-9: d += 1
    return lambda t: f"{t:,.{d}f}"


class Panel:
    """A white figure panel: headline and subtitle, legend row, y axis with outward ticks, faint grid."""
    def __init__(self, w, h, lo, hi, ylabel, xlabel, title="", subtitle="", left=66, right=132, bottom=46, zero=False, verdicts=False):
        top = 86 if subtitle else 70
        bottom += 3 + 13 * verdicts
        pad = (hi - lo) * 0.06 or 1
        self.ticks = _ticks((min(lo, 0) if zero else lo - pad), hi + pad); self.lo, self.hi = self.ticks[0], self.ticks[-1]
        self.w, self.h, self.L, self.R, self.T, self.B = w, h, left, right, top, bottom
        self.pw, self.ph = w - left - right, h - top - bottom
        self.o = [f'<svg class="pub" viewBox="0 0 {w} {h}" width="100%" role="img" aria-label="{esc(title or ylabel)}">', STYLE,
                  f'<rect width="{w}" height="{h}" fill="#fff"/>',
                  f'<text x="14" y="22" class="ttl">{esc(title)}</text>' + (f'<text x="14" y="40" class="sub">{esc(subtitle)}</text>' if subtitle else "")]
        self.legend_y = top - 18
        fmt = _tickfmt(self.ticks)
        for t in self.ticks:
            y = self.Y(t)
            self.o.append(f'<line x1="{left}" x2="{left + self.pw}" y1="{y:.1f}" y2="{y:.1f}" class="grid"/>'
                          f'<line x1="{left - 4}" x2="{left}" y1="{y:.1f}" y2="{y:.1f}" class="axis"/>'
                          f'<text x="{left - 7}" y="{y + 3.8:.1f}" text-anchor="end" class="tk">{fmt(t)}</text>')
        self.o.append(f'<text transform="translate(16,{top + self.ph / 2:.0f}) rotate(-90)" text-anchor="middle" class="ax">{esc(ylabel)}</text>'
                      f'<text x="{left + self.pw / 2:.0f}" y="{h - 8}" text-anchor="middle" class="ax">{esc(xlabel)}</text>')

    def Y(self, v): return self.T + self.ph - (v - self.lo) / ((self.hi - self.lo) or 1) * self.ph

    def legend(self, items):
        x = self.L
        for sym, lab in items:
            self.o.append(f'<g transform="translate({x},{self.legend_y})">{sym}</g><text x="{x + 15}" y="{self.legend_y + 4}" class="lg">{esc(lab)}</text>')
            x += 28 + 6.1 * len(lab)

    def ref(self, y, label, cls="ref"):
        Y = self.Y(y)
        self.o.append(f'<line x1="{self.L}" x2="{self.L + self.pw}" y1="{Y:.1f}" y2="{Y:.1f}" class="{cls}"/>'
                      f'<text x="{self.L + self.pw + 6}" y="{Y + 3.8:.1f}" class="rl">{esc(label)}</text>')

    def close(self):
        self.o.append(f'<line x1="{self.L}" x2="{self.L}" y1="{self.T}" y2="{self.T + self.ph}" class="axis"/>'
                      f'<line x1="{self.L}" x2="{self.L + self.pw}" y1="{self.T + self.ph}" y2="{self.T + self.ph}" class="axis"/>')
        return "".join(self.o) + "</svg>"


SYM_OUT = '<circle cx="5" cy="0" r="4.5" class="out"/>'
SYM_IN = '<path d="M5,-5.5 L10.5,0 L5,5.5 L-0.5,0 Z" class="in"/>'
SYM_BOX = '<rect x="0" y="-5" width="10" height="10" class="box"/>'
SYM_FLOOR = '<line x1="0" x2="11" y1="0" y2="0" class="floor"/>'
SYM_REF = '<line x1="0" x2="11" y1="0" y2="0" class="ref"/>'
SYM_ENG = '<line x1="0" x2="11" y1="0" y2="0" class="refE"/>'
SYM_BAND = '<rect x="0" y="-5" width="11" height="10" class="band"/>'
SYM_PT = '<circle cx="5" cy="0" r="2.5" class="pt"/>'


def _marker(cx, cy, ok):
    return (f'<path d="M{cx:.1f},{cy - 5.5:.1f} L{cx + 5.5:.1f},{cy:.1f} L{cx:.1f},{cy + 5.5:.1f} L{cx - 5.5:.1f},{cy:.1f} Z" class="in"/>' if ok
            else f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="4.5" class="out"/>')


def strip(cols, ylabel, xlabel, title="", subtitle="", refs=(), legend=(), zero=False, clip=None, vlabel="", w=740, h=370):
    """cols: [{label, box: (q01, q25, q50, q75, q99) | None, ci: (lo, hi) | None, value, ok, control, floor | None, verdict, tip}].
    clip: top of the y axis; an interval reaching past it ends in an arrow."""
    vals = [v for c in cols for v in ((c.get("box") or ()) + tuple(c.get("ci") or ()) + (c["value"], c.get("floor") if c.get("floor") is not None else c["value"]))] + [y for y, _, _ in refs]
    if clip is not None: vals = [min(v, clip) for v in vals]
    lines = max([len((c.get("verdict") or "").split("\n")) for c in cols if c.get("verdict")] or [0])
    P = Panel(w, h - 13 * (2 - lines), min(vals), max(vals), ylabel, xlabel, title, subtitle, zero=zero, verdicts=lines); cw = P.pw / len(cols)
    ctrl = [i for i, c in enumerate(cols) if c["control"]]
    if ctrl:
        P.o.append(f'<rect x="{P.L + cw * ctrl[0]:.1f}" y="{P.T}" width="{cw * len(ctrl):.1f}" height="{P.ph}" class="ctrl"/>')
        legend = list(legend) + [('<rect x="0" y="-5" width="11" height="10" class="ctrl" stroke="#b9d9c6"/>', "solved sections")]
    if vlabel: P.o.append(f'<text x="{P.L - 7}" y="{P.T + P.ph + 31}" text-anchor="end" class="tk">{esc(vlabel)}</text>')
    for i, c in enumerate(cols):
        cx = P.L + cw * (i + 0.5); bw = min(16, cw * 0.4)
        P.o.append(f'<g class=c><title>{esc(c["tip"])}</title><rect x="{P.L + cw * i:.1f}" y="{P.T}" width="{cw:.1f}" height="{P.ph}" class="hov" fill="transparent"/>')
        if c.get("box"):
            q01, q25, q50, q75, q99 = c["box"]
            P.o.append(f'<line x1="{cx:.1f}" x2="{cx:.1f}" y1="{P.Y(q99):.1f}" y2="{P.Y(q75):.1f}" class="wh"/>'
                       f'<line x1="{cx:.1f}" x2="{cx:.1f}" y1="{P.Y(q25):.1f}" y2="{P.Y(q01):.1f}" class="wh"/>'
                       f'<line x1="{cx - bw / 3:.1f}" x2="{cx + bw / 3:.1f}" y1="{P.Y(q99):.1f}" y2="{P.Y(q99):.1f}" class="wh"/>'
                       f'<line x1="{cx - bw / 3:.1f}" x2="{cx + bw / 3:.1f}" y1="{P.Y(q01):.1f}" y2="{P.Y(q01):.1f}" class="wh"/>'
                       f'<rect x="{cx - bw / 2:.1f}" y="{P.Y(q75):.1f}" width="{bw:.1f}" height="{max(1, P.Y(q25) - P.Y(q75)):.1f}" class="box"/>'
                       f'<line x1="{cx - bw / 2:.1f}" x2="{cx + bw / 2:.1f}" y1="{P.Y(q50):.1f}" y2="{P.Y(q50):.1f}" class="med"/>')
        if c.get("floor") is not None:
            P.o.append(f'<line x1="{cx - cw * 0.32:.1f}" x2="{cx + cw * 0.32:.1f}" y1="{P.Y(c["floor"]):.1f}" y2="{P.Y(c["floor"]):.1f}" class="floor"/>')
        if c.get("ci"):
            lo, hi = c["ci"]; cut = hi > P.hi; top = P.Y(min(hi, P.hi))
            P.o.append(f'<line x1="{cx:.1f}" x2="{cx:.1f}" y1="{top:.1f}" y2="{P.Y(lo):.1f}" class="ci"/>'
                       + (f'<path d="M{cx - 4:.1f},{top + 6:.1f} L{cx:.1f},{top:.1f} L{cx + 4:.1f},{top + 6:.1f}" fill="none" class="ci"/>'
                          f'<text x="{cx + 6:.1f}" y="{top + 26:.1f}" class="tk">to {_f(hi)}</text>' if cut else
                          f'<line x1="{cx - 4:.1f}" x2="{cx + 4:.1f}" y1="{top:.1f}" y2="{top:.1f}" class="ci"/>')
                       + f'<line x1="{cx - 4:.1f}" x2="{cx + 4:.1f}" y1="{P.Y(lo):.1f}" y2="{P.Y(lo):.1f}" class="ci"/>')
        P.o.append(_marker(cx + (bw / 2 + 7 if c.get("box") else 0), P.Y(c["value"]), c["ok"]) + "</g>")
        P.o.append(f'<line x1="{cx:.1f}" x2="{cx:.1f}" y1="{P.T + P.ph}" y2="{P.T + P.ph + 4}" class="axis"/>'
                   f'<text x="{cx:.1f}" y="{P.T + P.ph + 17}" text-anchor="middle" class="tk">{esc(c["label"])}</text>')
        for j, line in enumerate((c.get("verdict") or "").split("\n")):
            if line: P.o.append(f'<text x="{cx:.1f}" y="{P.T + P.ph + 31 + 13 * j}" text-anchor="middle" class="vd {c.get("vclass") or ("vin" if c["ok"] else "vout")}">{esc(line)}</text>')
    for y, lab, cls in refs: P.ref(y, lab, cls)
    P.legend(legend)
    return P.close()


def profile(xs, ys, ylabel, xlabel, title="", subtitle="", band=None, refs=(), highlight=(), legend=(), w=740, h=330):
    vals = list(ys) + [v for b in (band or []) for v in b] + [y for y, _, _ in refs]
    P = Panel(w, h, min(vals), max(vals), ylabel, xlabel, title, subtitle)
    X = lambda x: P.L + (x - xs[0]) / ((xs[-1] - xs[0]) or 1) * P.pw
    if band:
        top = " ".join(f"{X(x):.1f},{P.Y(b[1]):.1f}" for x, b in zip(xs, band))
        bot = " ".join(f"{X(x):.1f},{P.Y(b[0]):.1f}" for x, b in reversed(list(zip(xs, band))))
        P.o.append(f'<polygon points="{top} {bot}" class="band"/>')
    for y, lab, cls in refs: P.ref(y, lab, cls)
    P.o.append('<polyline points="' + " ".join(f"{X(x):.1f},{P.Y(y):.1f}" for x, y in zip(xs, ys)) + '" class="line"/>')
    for x, y in zip(xs, ys):
        hl = x in highlight
        P.o.append(f'<circle cx="{X(x):.1f}" cy="{P.Y(y):.1f}" r="{4.5 if hl else 1.7}" class="{"hl" if hl else "pt"}"><title>{esc(xlabel)} {x}: {_f(y)}</title></circle>')
        if hl: P.o.append(f'<text x="{X(x) + 9:.1f}" y="{P.Y(y) + 4:.1f}" class="rl">{esc(xlabel.split()[0])} {x}: {_f(y)}</text>')
    xt = _ticks(xs[0], xs[-1], 8); xf = _tickfmt(xt)
    for t in xt:
        if xs[0] <= t <= xs[-1]:
            P.o.append(f'<line x1="{X(t):.1f}" x2="{X(t):.1f}" y1="{P.T + P.ph}" y2="{P.T + P.ph + 4}" class="axis"/>'
                       f'<text x="{X(t):.1f}" y="{P.T + P.ph + 17}" text-anchor="middle" class="tk">{xf(t)}</text>')
    P.legend(legend)
    return P.close()


def vbars(labels, values, ylabel, xlabel, title="", subtitle="", even=None, english=None, w=740, h=320):
    vals = list(values) + ([even] if even else []) + list(english or [])
    P = Panel(w, h, 0, max(vals), ylabel, xlabel, title, subtitle, zero=True, right=96); cw = P.pw / len(values)
    for i, (lab, v) in enumerate(zip(labels, values)):
        x = P.L + cw * i + cw * 0.15
        P.o.append(f'<g class=c><title>{esc(lab)}: {v:,}' + (f" (English would give about {english[i]:.0f})" if english else "") + "</title>"
                   f'<rect x="{x:.1f}" y="{P.Y(v):.1f}" width="{cw * 0.7:.1f}" height="{P.Y(0) - P.Y(v):.1f}" class="bar"/>'
                   + (f'<line x1="{x - 1:.1f}" x2="{x + cw * 0.7 + 1:.1f}" y1="{P.Y(english[i]):.1f}" y2="{P.Y(english[i]):.1f}" stroke="{ORANGE}" stroke-width="2"/>' if english else "")
                   + f'</g><text x="{P.L + cw * (i + 0.5):.1f}" y="{P.T + P.ph + 17}" text-anchor="middle" class="tk">{esc(lab)}</text>')
    if even: P.ref(even, "even", "ref")
    P.legend([('<rect x="0" y="-5" width="10" height="10" class="bar"/>', "the unsolved pages")]
             + ([(f'<line x1="0" x2="11" y1="0" y2="0" stroke="{ORANGE}" stroke-width="2"/>', "English in runes, same length")] if english else [])
             + ([(SYM_REF, "perfectly even")] if even else []))
    return P.close()


def hbars(rows, xlabel, title="", subtitle="", w=740):
    top = 62; h = 30 * len(rows) + top + 46; lw = 236; pw = w - lw - 80; mx = max(v for _, v, _ in rows) * 1.08
    o = [f'<svg class="pub" viewBox="0 0 {w} {h}" width="100%" role="img" aria-label="{esc(title or xlabel)}">', STYLE, f'<rect width="{w}" height="{h}" fill="#fff"/>',
         f'<text x="14" y="22" class="ttl">{esc(title)}</text><text x="14" y="40" class="sub">{esc(subtitle)}</text>']
    ht = _ticks(0, mx, 5); hf = _tickfmt(ht)
    for t in ht:
        if t <= mx:
            x = lw + t / mx * pw
            o.append(f'<line x1="{x:.1f}" x2="{x:.1f}" y1="{top - 4}" y2="{h - 40}" class="grid"/><text x="{x:.1f}" y="{h - 26}" text-anchor="middle" class="tk">{hf(t)}</text>')
    for i, (lab, v, hl) in enumerate(rows):
        y = top + i * 30; ww = v / mx * pw
        o.append(f'<g class=c><title>{esc(lab)}: {v:.2f}%</title><text x="{lw - 8}" y="{y + 15}" text-anchor="end" class="ax">{esc(lab)}</text>'
                 f'<rect x="{lw}" y="{y + 3}" width="{ww:.1f}" height="17" class="{"barH" if hl else "bar"}"/>'
                 f'<text x="{lw + ww + 5:.1f}" y="{y + 15.5}" class="tk">{v:.2f}%</text></g>')
    o.append(f'<line x1="{lw}" x2="{lw}" y1="{top - 4}" y2="{h - 40}" class="axis"/><text x="{lw + pw / 2}" y="{h - 8}" text-anchor="middle" class="ax">{esc(xlabel)}</text>')
    return "".join(o) + "</svg>"


def _pending(what):
    """A figure whose records are not in yet (e.g. a code change merged before the records that need it)."""
    return (f'<svg class="pub" viewBox="0 0 740 70" width="100%" role="img" aria-label="{esc(what)}">{STYLE}<rect width="740" height="70" fill="#fff"/>'
            f'<text x="14" y="40" class="sub">{esc(what)}</text></svg>', "This figure appears when its records are merged.")


def _q(xs, q):
    s = sorted(xs); i = q * (len(s) - 1); a = int(math.floor(i)); b = min(a + 1, len(s) - 1)
    return s[a] + (s[b] - s[a]) * (i - a)


def kind_figure(kind_id, records):
    """A kind of cipher, section by section, from its class-test records; the headline states the verdict."""
    CL = {c["id"]: c for c in json.load(open(os.path.join(ROOT, "olp", "data", "classes.json"), encoding="utf-8"))["classes"]}
    cl = CL[kind_id]; key = R.canon([cl["cipher"], cl["statistic"]]); ctrl_ok = set(cl.get("controls", []))
    recs = {r["region"].get("segment"): r for r in records if r.get("kind") == "class_test" and R.canon([r["cipher"], r["statistic"]]) == key}
    cols = []
    for k in UNSOLVED + CONTROLS:
        r = recs.get(k)
        if not r: continue
        ck = ("kind", r["id"])
        if ck not in _CACHE: _CACHE[ck] = CT.run(r, keep=True)
        sims = _CACHE[ck]["sims"]; ok = r["outcome"] != "excluded"
        beyond = sum(1 for s in sims if (s <= r["value"] if r["tail"] == "low" else s >= r["value"]))    # as extreme as the real text
        verdict = ("fits" if ok else "ruled out") if k not in CONTROLS else (("fits ✓" if ok else "FAILED") if k in ctrl_ok else ("fits" if ok else "n/a"))
        cols.append({"label": f"section {k}" if len(UNSOLVED) < 5 else str(k), "box": tuple(_q(sims, q) for q in (0.01, 0.25, 0.5, 0.75, 0.99)),
                     "value": r["value"], "ok": ok, "control": k in CONTROLS, "verdict": verdict, "beyond": beyond, "tail": r["tail"],
                     "tip": f"section {k}{' (solved: a control)' if k in CONTROLS else ''}: this text {r['value']:g}; {beyond} of {r['draws']} simulated ciphers "
                            f"of this kind are as {'low' if r['tail'] == 'low' else 'high'} or {'lower' if r['tail'] == 'low' else 'higher'} · {'fits' if ok else 'ruled out'}"})
    if not cols: return _pending(f"{cl['name']}: no class-test records yet")
    name = {"periodic_ioc": "IoC at the best key length", "ioc": "index of coincidence", "doublets": "repeated neighbours (count)",
            "lag_z": "repeats at the key's periods (z)"}.get(cl["statistic"], cl["statistic"])
    draws = next((q["draws"] for q in recs.values()), 199)
    un = [c for c in cols if not c["control"]]; out = [c for c in un if not c["ok"]]; nout = len(out)
    side = "lower" if all(c["tail"] == "low" for c in cols) else "higher"
    used = sorted(ctrl_ok & {c for c in CONTROLS if c in recs})
    if nout == 0:
        title = f"{cl['name']}: not ruled out by this test"
        sub = f"On every unsolved section the real value lies within what {draws} simulated ciphers give"
    else:
        title = f"{cl['name']}: ruled out on {'all ' + str(len(un)) if nout == len(un) else f'{nout} of {len(un)}'} unsolved sections"
        worst = max(c["beyond"] for c in out)
        sub = (f"{'Each' if nout == len(un) else 'Where ruled out, the'} real section's {name} is {side} than "
               + (f"in all {draws}" if worst == 0 else f"in at least {draws - worst} of {draws}") + " simulated ciphers")
        sub = sub.replace(f"section's {name}", "section's " + {"doublets": "count of repeated neighbours", "lag_z": "repeat score at the key's periods"}.get(cl["statistic"], name))
    svg = strip(cols, name, "section", title, sub, zero=cl["statistic"] == "doublets",
                legend=[(SYM_BOX, f"{draws} simulated ciphers (box 25–75%, whiskers 1–99%)")] + ([(SYM_OUT, "real: ruled out")] if any(not c["ok"] for c in cols) else [])
                       + ([(SYM_IN, "real: fits")] if any(c["ok"] for c in cols) else []))
    cap = (f"{esc(cl['plain'])} For each section, {draws} such ciphers are drawn at random and applied to English of the section's length; "
           "the box plot shows what they give, the marker shows the real section. The kind is ruled out where the real value lies beyond 99% "
           "of the simulations (p ≤ 0.01). " + ("Shaded: solved sections. " if any(c["control"] for c in cols) else "")
           + (f"Section{'s' if len(used) > 1 else ''} {' and '.join(map(str, used))} really use{'s' if len(used) == 1 else ''} this kind and must fit (✓); "
              "on a solved section that uses another cipher, the verdict does not apply (n/a)." if used else "No solved section uses this kind, so there is no control."))
    return svg, cap


def bound_figure(records):
    """The independent-key bound: each section's repeated-neighbour rate with its 95% interval, and the floor."""
    from . import analyses as A
    res = A.doublet_bound(records); cols = []
    for r in res["regions"]:
        pooled = "segments" in r["region"]
        k = "7–15" if pooled else r["region"]["segment"]; n = r["runes"] - 1; p = r["observed"] / n
        z = 1.96; den = 1 + z * z / n; ctr = (p + z * z / (2 * n)) / den; hw = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den   # Wilson
        floor = r["least_expected"] / n * 100
        verdict = f"{r['p']:.2g}\nabove ✓" if r["control"] else (f"{r['p']:.1g}\nruled out" if pooled and r["closed"] else f"{r['p']:.2g}")
        cols.append({"label": "all, pooled" if pooled else str(k), "box": None, "vclass": None if pooled or r["control"] else "vn", "ci": (max(0, ctr - hw) * 100, (ctr + hw) * 100), "value": p * 100, "floor": floor,
                     "ok": r["control"], "control": r["control"], "verdict": verdict,
                     "tip": f"section{'s' if pooled else ''} {k}: {r['observed']} repeated neighbours in {n:,} pairs ({p * 100:.2f}%); least an independent key gives: {floor:.2f}%"})
    whole = res["regions"][0]; fl = whole["least_expected"]
    svg = strip(cols, "repeated neighbours (% of pairs)", "section",
                f"No key independent of the plaintext: sections 7–15 have {whole['observed']} repeats, at least {fl:.0f} would be needed",
                f"Pooled chance under the bound: {whole['p']:.0e}. Solved controls (independent keys) sit well above their floors.",
                zero=True, clip=4.2, vlabel="chance", refs=[(100 / N, "random runes", "ref")],
                legend=[(SYM_OUT, "unsolved, 95% interval"), (SYM_IN, "solved, 95% interval"), (SYM_FLOOR, "least any independent key gives")])
    cap = ("Share of neighbouring pairs that are the same rune, with 95% Wilson intervals. Red bars: the least any key that ignores the "
           "plaintext could produce on that text (cautious bound from this book's own English; see the proof on Analyses). Chance: "
           "how likely so few repeats would be if such a key had made the text. One section alone is too short to decide (grey); all unsolved "
           "sections together sit clearly below the floor (left). The solved sections, encrypted with such keys, sit above theirs.")
    return svg, cap


def _random_periodic(n, periods, draws=12, repeat=None, steps=None):
    """Range of periodic IoC over random rune sequences; repeat: their share of equal neighbours (default 1/29);
    steps: a recipe applied before measuring, as for the real text."""
    ck = ("periodic", n, len(periods), repeat, json.dumps(steps))
    if ck not in _CACHE:
        from . import transforms as T
        rng = random.Random(f"olp-fig-periodic-{n}"); per = {p: [] for p in periods}
        def seq():
            if repeat is None: return [rng.randrange(N) for _ in range(n)]
            out = [rng.randrange(N)]
            for _ in range(n - 1): out.append(out[-1] if rng.random() < repeat else (out[-1] + 1 + rng.randrange(N - 1)) % N)
            return out
        for _ in range(draws):
            x = seq()
            if steps: x = T.apply(steps, x, list(range(n)))
            v = ST.periodic_ioc(x, None, None, {"periods": periods})
            for p in periods: per[p].append(v[str(p)])
        _CACHE[ck] = [(min(per[p]), max(per[p])) for p in periods]
    return _CACHE[ck]


def fact_figure(fact_id, records):
    by = {r["id"]: r for r in records}
    F = {f["id"]: f for f in json.load(open(os.path.join(ROOT, "olp", "data", "facts.json"), encoding="utf-8"))["facts"]}
    if F[fact_id]["records"][0] not in by: return _pending(f"{F[fact_id]['title']}: its records are not in yet")
    r = by[F[fact_id]["records"][0]]; v = r["value"]; c = corpus.load(); a, b = c.span(r["region"]); n = b - a
    if fact_id == "flat-frequencies" and "unsolved-frequencies" in by:
        from .runes import TABLE
        fq = by["unsolved-frequencies"]["value"]; tot = sum(fq); eng = ST.english_unigram()
        return (vbars([TABLE[i][0] for i in range(N)], fq, "times it appears", "rune (in alphabet order)",
                      "Every rune is about equally common: English is not",
                      f"Counts on the unsolved pages range {min(fq)}–{max(fq)} around an even {tot / N:.0f}; English would range "
                      f"{min(tot * q for q in eng):.0f}–{max(tot * q for q in eng):.0f}", even=tot / N, english=[tot * q for q in eng]),
                "How often each of the 29 runes appears on the unsolved pages (grey), against perfectly even counts (dashed) and what English in "
                "runes would give for the same length (orange). A fixed letter swap or a reordering of English would keep the orange profile.")
    if r["statistic"] == "lag_coincidences":
        xs = sorted(int(k) for k in v); ys = [v[str(x)] for x in xs]
        band = [((n - x) / N - 1.96 * math.sqrt((n - x) / N * (1 - 1 / N)), (n - x) / N + 1.96 * math.sqrt((n - x) / N * (1 - 1 / N))) for x in xs]
        out = [x for x, y, bb in zip(xs, ys, band) if not bb[0] <= y <= bb[1]]
        return (profile(xs, ys, "pairs that are the same rune", "distance between the two runes",
                        "Only next-door neighbours avoid repeating",
                        f"Distance 1: {v['1']} (random about {(n - 1) / N:.0f}); distances 2–{xs[-1]}: within the random range"
                        + (f" except {len(out) - (1 in out)} of {len(xs) - 1}, as chance allows" if len(out) - (1 in out) else ""),
                        band=band, highlight={1}, legend=[(SYM_PT, "the unsolved pages"), (SYM_BAND, "random runes, 95%")]),
                "Number of rune pairs a given distance apart that are the same rune, over sections 7–15. Shaded: 95% range for random runes. "
                "Whatever avoids repeats looks only one rune back.")
    if r["statistic"] == "periodic_ioc":
        xs = sorted(int(k) for k in v); ys = [v[str(x)] for x in xs]
        return (profile(xs, ys, "IoC of the columns", "assumed key length",
                        ("After undoing a chain, no key length up to 100 shows a repeating key" if r.get("steps") else "No key length up to 100 shows a repeating key"),
                        f"Every split stays between {min(ys):.3f} and {max(ys):.3f}, like random runes; the right length would reach about 1.8",
                        band=(_random_periodic(n, xs, repeat=by["measure-unsolved-doublets"]["value"] / (n - 1), steps=r["steps"]) if r.get("steps") and "measure-unsolved-doublets" in by
                              else _random_periodic(n, xs)), refs=[(1.79, "English", "refE")],
                        legend=[(SYM_PT, "the unsolved pages"), (SYM_BAND, "random runes (range of 12)"), (SYM_ENG, "English at the right length")]),
                ("A chain cipher adds each cipher rune to the next; subtracting each rune's predecessor undoes it and leaves plaintext plus key. "
                 "A repeating key of length L would then make the columns of that L as uneven as English (about 1.8), whatever letters it uses. "
                 "Each point: the unsolved text, differenced, split for that L. Shaded: 12 random rune sequences with the same share of "
                 "repeated neighbours (0.66%), differenced the same way; they sit near 1.02 for the same reason the real text does."
                 if r.get("steps") else
                 "If a key of length L repeated, splitting the text into L columns would make each column as uneven as English (index of "
                 "coincidence about 1.8). Each point: the real text split for that L. Shaded: 12 random rune sequences of the same length."))
    if r["statistic"] == "doublets":
        from . import power as P
        t = P.control_text(); eng = sum(1 for i in range(1, len(t)) if t[i] == t[i - 1]) / (len(t) - 1) * 100
        rate = v / (n - 1) * 100
        rows = [("unsolved pages (sections 7–15)", rate, True), ("random runes", 100 / N, False), ("English, plain (solved pages)", eng, False)]
        for k, rid in ((1, "classtest-seg01-repeating-key-doublets"), (5, "classtest-seg05-repeating-key-doublets"), (16, "classtest-seg16-prime-streams-doublets")):
            if rid in by:
                a2, b2 = c.span({"segment": k}); rows.append((f"solved section {k}, encrypted", by[rid]["value"] / (b2 - a2 - 1) * 100, False))
        return (hbars(rows, "neighbouring runes that are the same rune (% of pairs)",
                      f"A rune is followed by itself {100 / N / rate:.1f} times less often than in random text",
                      "Neither English nor the solved pages' ciphers come close"),
                "Share of neighbouring pairs that are the same rune: the unsolved pages against random runes, English, and the solved sections "
                "in their encrypted form.")
    if r["statistic"] in ("ioc", "entropy", "adjacent_mi"):
        from .site import stat_reference
        cols = []
        for rid in F[fact_id]["records"]:
            q = by.get(rid)
            if not q or q["statistic"] != r["statistic"] or not isinstance(q["value"], (int, float)): continue
            a2, b2 = c.span(q["region"]); ref = stat_reference(q["statistic"], q["params"], b2 - a2)
            inside = ref["random"][1] <= q["value"] <= ref["random"][2]
            lab = f"distance {q['params']['lag']}" if q["statistic"] == "adjacent_mi" else q["statistic"]
            cols.append({"label": lab, "box": None, "ci": (ref["random"][1], ref["random"][2]), "value": q["value"], "ok": False, "control": False,
                         "verdict": "like random" if inside else "unlike random",
                         "tip": f"{lab}: this text {q['value']:g}; random runes {ref['random'][1]:.4g} to {ref['random'][2]:.4g}"})
        eng = stat_reference(r["statistic"], r["params"], n)["english"]
        label = {"ioc": "index of coincidence", "entropy": "entropy (bits)", "adjacent_mi": "mutual information (bits)"}[r["statistic"]]
        outside = [c["label"] for c in cols if c["verdict"] == "unlike random"]
        title = ("Like random runes: " + ("every value inside the random range" if len(cols) > 1 else "inside the random range") if not outside
                 else f"Unlike random runes at {', '.join(outside)}; like random elsewhere")
        return (strip(cols, label, "measurement", title, f"English would be about {eng:.2g}, far above this scale" if eng is not None else "",
                      legend=[(SYM_OUT, "the unsolved pages"), ('<line x1="5" x2="5" y1="-6" y2="6" class="ci"/>', "random runes, 95%")]),
                "Markers: the unsolved pages. Bars: the middle 95% of random rune sequences of the same length."
                + (" The missing repeats (see the repeated-neighbours figure) are too few to move mutual information outside the random range."
                   if r["statistic"] == "adjacent_mi" else ""))
    raise ValueError(f"no figure for fact {fact_id}")


def chain_figure(records):
    """The chain proof as a picture: the least unevenness any chain key allows at each repeat rate (a curve every such
    cipher lies on or above) and the unsolved pages, with their uncertainty both ways."""
    from . import analyses as A
    r = A.chain_bound(records)
    if r is None: return _pending("No chain cipher with a key that ignores the plaintext: waiting for the differenced measurements")
    fr = sorted((a, b) for a, b in r["frontier"] if 0.004 <= a <= 0.02)
    x_obs, y_obs, sd = r["repeat_share"] * 100, r["observed_ioc"], r["chance_sd"]
    se_x = math.sqrt(r["repeat_share"] * (1 - r["repeat_share"]) / 12955) * 100 * 1.96
    w = r["weakest"]; att = r["attack"]
    ys = [b for _, b in fr] + [y_obs - 2 * sd, y_obs + 2 * sd]
    P = Panel(740, 360, min(ys), max(ys), "IoC after undoing the chain", "share of neighbours that repeat (%)",
              "No chain cipher with a key that ignores the plaintext",
              f"Any such cipher lies on or above the curve; the pages lie below it (chance at most {w['chance']:.0e}, at the cipher's best point)")
    lo, hi = 0.4, 2.0
    X = lambda x: P.L + (x - lo) / (hi - lo) * P.pw
    pts = " ".join(f"{X(a * 100):.1f},{P.Y(b):.1f}" for a, b in fr)
    P.o.append(f'<polygon points="{X(fr[0][0] * 100):.1f},{P.T} {pts} {X(fr[-1][0] * 100):.1f},{P.T}" class="band"/>'
               f'<polyline points="{pts}" fill="none" stroke="{ORANGE}" stroke-width="2"/>'
               f'<text x="{X(1.55):.1f}" y="{P.T + 16}" class="rl">possible for a chain cipher</text>')
    xo, yo = X(x_obs), P.Y(y_obs)
    P.o.append(f'<g class=c><title>the unsolved pages: {x_obs:.2f}% repeats, IoC {y_obs:.4f} (95%: ±{se_x:.2f} points, ±{1.96 * sd:.4f})</title>'
               f'<line x1="{X(x_obs - se_x):.1f}" x2="{X(x_obs + se_x):.1f}" y1="{yo:.1f}" y2="{yo:.1f}" class="ci"/>'
               f'<line x1="{xo:.1f}" x2="{xo:.1f}" y1="{P.Y(y_obs + 1.96 * sd):.1f}" y2="{P.Y(y_obs - 1.96 * sd):.1f}" class="ci"/>'
               f'<circle cx="{xo:.1f}" cy="{yo:.1f}" r="5" class="out"/></g>'
               f'<text x="{xo + 8:.1f}" y="{yo + 16:.1f}" class="rl">the unsolved pages</text>'
               f'<path d="M{X(att["repeats_mean"] * 100):.1f},{P.Y(att["ioc_mean"]) - 5.5:.1f} l5.5,5.5 l-5.5,5.5 l-5.5,-5.5 z" class="in"><title>attack: chain ciphers keyed at the optimum, on English</title></path>'
               f'<circle cx="{X(w["repeat_rate"] * 100):.1f}" cy="{P.Y(w["least_ioc"]):.1f}" r="3.5" fill="none" stroke="#1a1a1a"><title>the cipher\'s best point: {w["repeat_rate"] * 100:.2f}% repeats</title></circle>')
    for t in _ticks(lo, hi, 8):
        if lo <= t <= hi:
            P.o.append(f'<line x1="{X(t):.1f}" x2="{X(t):.1f}" y1="{P.T + P.ph}" y2="{P.T + P.ph + 4}" class="axis"/>'
                       f'<text x="{X(t):.1f}" y="{P.T + P.ph + 17}" text-anchor="middle" class="tk">{t:.2f}</text>')
    P.legend([(SYM_OUT, "the unsolved pages, 95% both ways"), ('<line x1="0" x2="11" y1="0" y2="0" stroke="' + ORANGE + '" stroke-width="2"/>', "least any chain key allows"),
              (SYM_IN, "attack: best chain ciphers on English")])
    cap = ("A chain cipher c_i = c_(i-1) + p_i + k_i repeats a rune exactly when p_i + k_i = 0. Few repeats force the key onto a few "
           "letters, and then plaintext plus key (what undoing the chain leaves) is uneven. Orange: the least unevenness possible at each "
           "repeat rate, for this book's English (the cautious model); shaded: where chain ciphers can be. The pages sit below it. Open "
           "circle: the cipher's best point, combining both uncertainties. Diamond: chain ciphers built at the optimum, on English, land "
           "on the curve. Sections 7–15 together.")
    return P.close(), cap


FACT_FIGURES = {"flat-frequencies", "few-doublets", "neighbours-only", "no-repeating-key", "no-neighbour-information", "chain-flat"}


def figure(kind, ref, records):
    """(svg, caption) for a [figure:kind:ref] line."""
    if kind == "kind": return kind_figure(ref, records)
    if kind == "analysis" and ref == "independent-key": return bound_figure(records)
    if kind == "analysis" and ref == "chain-key": return chain_figure(records)
    if kind == "fact": return fact_figure(ref, records)
    raise ValueError(f"unknown figure {kind}:{ref}")
