"""Has this been tried? Compare a proposed attack with every record, parameter by parameter.

An agent with an idea writes it the way the library does: a search family ({"steps": [...], "vars": {...}}), a class
spec ({"cipher": {...}, ...}) or one recipe (a list of steps). `bin/olp tried SPEC REGION` then answers from the
records alone:
  TRIED        a verified search on this section covered every key of the proposal
  PARTLY       searches covered some of it; what is NOT covered is listed, parameter by parameter (an untried key
               length, skip range, mode, the F rule ...): that is the variant still worth trying
  KIND TESTED  a class test of a kind that contains the proposal, ruled out or not, on this section
  ELSEWHERE    the same kind of attack on other sections only
  PLANNED      an open task that would cover it
  CLAIMED      reports (not checked) whose description mentions the same operations
Everything it prints names the records, so the agent can show its person exactly what was done and re-run it.
"""
import json
from . import corpus, family as F, records as R, tasks as TK

DEFAULTS = {"mode": "sub", "skip": 0, "literal": None}


def _canon(x): return json.dumps(x, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def _steps_vars(spec):
    if isinstance(spec, list): return spec, {}, "recipe"
    if "cipher" in spec: return spec["cipher"]["steps"], spec["cipher"].get("vars", {}), "class"
    return spec["steps"], spec.get("vars", {}), "family"


def _dom(value, vars_, how):
    """A parameter's set of possible values: ('set', {...}) | ('range', lo, hi) | ('keys', lengths, alphabet) | ('perm',)."""
    if isinstance(value, dict) and set(value) == {"var"}:
        d = vars_[value["var"]]
        if "range" in d: return ("range", int(d["range"][0]), int(d["range"][1]))
        if "values" in d: return ("set", frozenset(_canon(_norm(v)) for v in d["values"]))
        if "tuples" in d: return ("keys", frozenset([int(d["tuples"]["length"])]), None, how == "family")
        if "key" in d:
            L = d["key"]["length"]; alpha = d["key"].get("alphabet")
            lens = frozenset(["n"]) if L == "n" else frozenset(range(int(L[0]), int(L[1]) + 1) if isinstance(L, list) else [int(L)])
            return ("keys", lens, frozenset(alpha) if alpha else None, False)
        if "permutation" in d: return ("perm",)
        raise ValueError(f"unknown domain {d}")
    return ("set", frozenset([_canon(_norm(value))]))


def _norm(v): return None if v == {} else v


def params(spec):
    """[(op, {param: domain})] for each step, with defaults filled in."""
    steps, vars_, how = _steps_vars(spec); out = []
    for s in steps:
        ps = {k: _dom(v, vars_, how) for k, v in s.items() if k != "op"}
        for k, dv in DEFAULTS.items():
            if k not in ps and s.get("op") in ("vigenere", "stream", "recurrence", "progressive", "shift", "affine", "substitution", "autokey", "difference"):
                if k == "literal" and s["op"] in ("shift", "affine", "substitution", "autokey", "difference"): continue
                if k == "skip" and s["op"] != "stream": continue
                ps[k] = ("set", frozenset([_canon(dv)]))
        out.append((s["op"], ps))
    return out


def _vals(d):
    if d[0] == "set": return {json.loads(x) for x in d[1]} if all(not x.startswith(("{", "[")) for x in d[1]) else None
    return None


def compare(c, r):
    """(fully covered?, description of what of candidate domain c is NOT in record domain r)."""
    if c[0] == "set" and r[0] == "set":
        miss = c[1] - r[1]
        return (not miss), ([json.loads(x) for x in sorted(miss)] if miss else None)
    if c[0] == "range" and r[0] == "range":
        lo, hi = max(c[1], r[1]), min(c[2], r[2])
        if lo > hi: return False, f"{c[1]}..{c[2]}"
        gaps = ([f"{c[1]}..{r[1] - 1}"] if c[1] < r[1] else []) + ([f"{r[2] + 1}..{c[2]}"] if c[2] > r[2] else [])
        return (not gaps), (", ".join(gaps) if gaps else None)
    if c[0] == "set" and r[0] == "range":
        vs = [json.loads(x) for x in c[1]]
        miss = [v for v in vs if not (isinstance(v, int) and r[1] <= v <= r[2])]
        return (not miss), (miss or None)
    if c[0] == "range" and r[0] == "set":
        have = {json.loads(x) for x in r[1]}
        miss = [v for v in range(c[1], c[2] + 1) if v not in have]
        return (not miss), (f"{len(miss)} of {c[2] - c[1] + 1} values" if miss else None)
    if c[0] == "keys" and r[0] == "keys":
        miss = c[1] - r[1]
        alpha_ok = r[2] is None or (c[2] is not None and c[2] <= r[2])
        return (not miss and alpha_ok), ((f"key lengths {sorted(miss, key=str)}" if miss else "") + ("" if alpha_ok else " other key alphabets")) or None
    if c[0] == "set" and r[0] == "keys":          # explicit keys against every key of some lengths
        ks = [json.loads(x) for x in c[1]]
        miss = [k for k in ks if not (isinstance(k, list) and (len(k) in r[1] or "n" in r[1]))]
        return (not miss), (f"{len(miss)} of the keys (lengths {sorted({len(k) for k in miss if isinstance(k, list)})})" if miss else None)
    if c[0] == "keys" and r[0] == "set":          # every key of some lengths against a list of specific keys (words)
        ks = [k for k in map(json.loads, r[1]) if isinstance(k, list) and len(k) in c[1]]
        return False, f"only {len(ks)} specific keys (words) of those lengths were tried, not every key"
    if c[0] == "perm" and r[0] == "perm": return True, None
    if c[0] == "set" and r[0] == "perm": return True, None
    return False, "a different kind of value"


def overlaps(c, r):
    """Does the record try at least some of what the candidate proposes for this parameter?"""
    if "perm" in (c[0], r[0]): return True
    if c[0] == "set" and r[0] == "set": return bool(c[1] & r[1])
    if c[0] == "range" and r[0] == "range": return max(c[1], r[1]) <= min(c[2], r[2])
    if c[0] == "set" and r[0] == "range": return any(isinstance(v, int) and r[1] <= v <= r[2] for v in map(json.loads, c[1]))
    if c[0] == "range" and r[0] == "set": return any(isinstance(v, int) and c[1] <= v <= c[2] for v in map(json.loads, r[1]))
    if c[0] == "keys" and r[0] == "keys": return bool(c[1] & r[1])
    if c[0] == "set" and r[0] == "keys": return any(isinstance(k, list) and len(k) in r[1] for k in map(json.loads, c[1]))
    if c[0] == "keys" and r[0] == "set": return any(isinstance(k, list) and len(k) in c[1] for k in map(json.loads, r[1]))
    return False

def match(cand, rec_params):
    """None if the op sequence differs or the record shares nothing with the proposal; else (all covered, {step.param: missing})."""
    if [op for op, _ in cand] != [op for op, _ in rec_params]: return None
    ok, miss = True, {}
    for i, ((op, cp), (_, rp)) in enumerate(zip(cand, rec_params)):
        for k, cd in cp.items():
            rd = rp.get(k)
            if rd is None or not overlaps(cd, rd): return None
            full, m = compare(cd, rd)
            if not full: ok = False; miss[f"{op}.{k}"] = m
        for k, rd in rp.items():                  # a parameter only the record sets (key restarts, a retry rule): another variant
            if k not in cp and not (rd[0] == "set" and _canon(None) in rd[1]): return None
    return ok, miss


def _region_txt(r):
    return ", ".join(f"{k} {v}" for k, v in r.items())


def tried(spec, region, records=None, tasks=None):
    """The report, as a dict: tried / partly / kind_tested / elsewhere / planned / claimed lists."""
    recs = records if records is not None else R.load_all()
    tasks = tasks if tasks is not None else TK.load()
    cand = params(spec); reg = _canon(region); c = corpus.load(); a, b = c.span(region); n = b - a
    out = {k: [] for k in ("tried", "partly", "kind_tested", "elsewhere", "planned", "claimed")}
    groups = {}                                     # searches: one family on one region, chunks united
    for r in recs:
        if r.get("kind") != "search": continue
        lo, hi = R.shard(r)
        ca, cb = c.span(r["region"])
        if (hi - lo) * (cb - ca) > R.FULL_BUDGET: continue      # sampled, not replayed in full: not coverage
        g = groups.setdefault((_canon(r["family"]), _canon(r["region"])), {"family": r["family"], "region": r["region"], "ivs": [], "ids": [], "out": set()})
        g["ivs"].append((lo, hi)); g["ids"].append(r["id"]); g["out"].add(r["outcome"])
    for g in groups.values():
        try: m = match(cand, params(g["family"]))
        except (KeyError, ValueError): continue
        if m is None: continue
        size = F.size(g["family"]); ivs = sorted(g["ivs"]); cov, end = 0, 0
        for lo, hi in ivs:
            lo = max(lo, end)
            if hi > lo: cov += hi - lo; end = hi
        item = {"records": g["ids"][:6] + (["..."] if len(g["ids"]) > 6 else []), "family_size": size, "covered_keys": cov,
                "outcome": "lead" if "lead" in g["out"] else "dead_end", "missing": m[1], "region": g["region"]}
        if _canon(g["region"]) != reg: out["elsewhere"].append(item); continue
        if m[0] and cov == size: out["tried"].append(item)
        else:
            if cov < size: item["missing"] = {**m[1], "keys of that family": f"{size - cov:,} of {size:,} not run yet"}
            out["partly"].append(item)
    for r in recs:
        if r.get("kind") == "class_test" and _canon(r["region"]) == reg:
            try: m = match(cand, params({"cipher": r["cipher"]}))
            except (KeyError, ValueError): continue
            if m is not None and m[0]:
                out["kind_tested"].append({"record": r["id"], "statistic": r["statistic"], "outcome": r["outcome"]})
        if r.get("kind") == "idea" and _canon(r["region"]) == reg and r["test"]["kind"] == "class_test":
            try: m = match(cand, params({"cipher": r["test"]["cipher"]}))
            except (KeyError, ValueError): continue
            if m is not None and m[0]: out["kind_tested"].append({"record": r["id"], "statistic": r["test"]["statistic"], "outcome": "idea"})
        if r.get("kind") == "report":
            ops = {op for op, _ in cand} - {"atbash", "reverse"}
            words = {"vigenere": "vigen", "stream": "stream", "recurrence": "recurrence", "progressive": "progressive", "autokey": "autokey",
                     "affine": "affine", "substitution": "alphabet", "difference": "chain"}
            text = (r["method"] + " " + r["result"]).lower()
            if ops and all(words.get(o, o) in text for o in ops): out["claimed"].append({"record": r["id"], "by": r["source"].get("by")})
    done = {t["id"] for t in tasks if t["kind"] == "search" and any(r.get("task") == t["id"] for r in recs)
            and TK.done_by(t, [(r, {"status": "verified"}) for r in recs if r.get("task") == t["id"]])}
    for t in tasks:
        if t["kind"] == "search" and _canon(t["region"]) == reg and t["id"] not in done:
            try: m = match(cand, params(t["family"]))
            except (KeyError, ValueError): continue
            if m is not None: out["planned"].append({"task": t["id"], "covers_all": m[0], "missing": m[1]})
    return out


def text(rep):
    L = []
    def miss(m): return "; ".join(f"{k}: {v}" for k, v in m.items()) if m else ""
    def run(it):
        return (f"all {it['family_size']:,} keys run" if it["covered_keys"] == it["family_size"]
                else f"{it['covered_keys']:,} of {it['family_size']:,} keys run so far")
    for it in rep["tried"]:
        L.append(f"TRIED       {it['records'][0]}{' (+ more chunks)' if len(it['records']) > 1 else ''}: {run(it)}, {it['outcome'].replace('_', ' ')}")
    if rep["tried"] and rep["partly"]:
        L.append(f"            ({len(rep['partly'])} smaller searches overlap it: {', '.join(it['records'][0] for it in rep['partly'])})")
    for it in ([] if rep["tried"] else rep["partly"]):
        L.append(f"PARTLY      {it['records'][0]}{' (+ more chunks)' if len(it['records']) > 1 else ''}: {run(it)}, {it['outcome'].replace('_', ' ')}"
                 f"\n            NOT covered (the variant still open): {miss(it['missing'])}")
    for it in rep["kind_tested"]:
        L.append(f"KIND TESTED {it['record']}: a class test of a kind containing this ({it['statistic']}): "
                 + {"excluded": "RULED OUT here", "not_excluded": "not ruled out by that test", "idea": "an idea's test"}[it["outcome"]])
    segs = sorted({it["region"]["segment"] for it in rep["elsewhere"] if set(it["region"]) == {"segment"}})
    other = len({_region_txt(it["region"]) for it in rep["elsewhere"] if set(it["region"]) != {"segment"}})
    if segs or other:
        L.append("ELSEWHERE   the same kind of search on " + (f"sections {', '.join(map(str, segs))}" if segs else "")
                 + (f"{' and ' if segs else ''}{other} page ranges" if other else ""))
    for it in rep["planned"]:
        L.append(f"PLANNED     task {it['task']}" + ("" if it["covers_all"] else f" (partly; would not cover {miss(it['missing'])})"))
    for it in rep["claimed"][:3]:
        L.append(f"CLAIMED     report {it['record']} by {it['by']} (not checked)")
    if len(rep["claimed"]) > 3: L.append(f"            and {len(rep['claimed']) - 3} more reports")
    if not any(rep.values()): L.append("NOTHING     no record, task or report matches: as far as this repository knows, it is untried here.")
    return "\n".join(L)
