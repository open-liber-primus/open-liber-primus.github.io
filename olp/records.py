"""Records are the contributions; `check` re-derives every claim in one from the pinned corpus.

Common fields: id (= file name without .json), kind, region, author (GitHub handle), agent, model, date,
optional task (a task id), optional notes (free text: shown, never verified).
kind "solution":    recipe (list of steps), output_sha256 (of the output runes, see output_hash).
                    VERIFIED when the output reproduces and passes BOTH tests after paying the recipe's bits:
                    the trigram test (olp/score.py) and the dictionary-word test at the word marks (olp/words.py).
kind "search":      family, size, best {index, score}, outcome "dead_end" | "lead", optional range [lo, hi)
                    (a SHARD: only members lo..hi-1; brute force is split into shards that anyone can take).
                    Replayed in full when (members x region length) <= FULL_BUDGET, otherwise a sample seeded by the
                    proof id (SPOT-CHECKED: the submitter knows that seed, so a sampled search is a claim, never
                    counted as coverage). The best member must reproduce its score, no replayed member may beat
                    it, and outcome must match: "lead" iff the best is significant after paying log2(size) bits,
                    where size is the WHOLE family, also for a shard (slicing a search must not lower the charge).
                    The result carries `power` (olp/power.py): whether a dead end excludes the family or is
                    inconclusive.
                    Optional (new searches carry them): best_structure {index, G} and structure_outcome
                    "dead_end" | "lead": the member with the most letter-frequency structure (olp/structure.py; ties
                    go to the lowest index) and whether it is significant. A STRUCTURE LEAD is language-independent:
                    it never closes a task, is never merged without a person, and is never a solution.
kind "measurement": statistic, params, value, optional null {"shuffles": K, "tail": "high"|"low", "p_value": p,
                    optional "model": "shuffle" (default) | "uniform"}: p = share of K seeded shuffles of the region
                    (or, with "uniform", of K seeded random-rune sequences of the same length) at least as extreme,
                    add-one smoothed. Shuffles keep the frequencies, so frequency statistics need "uniform".
kind "report":      method, claim, result, source {"by", "url" (with "commit" and "path" for a repository, so the site
                    links the exact file) or, for a source with no web page, "where" ("check cicada discord, solving cicada
                    section"); optional "date"}: an experiment someone
                    ran (here or elsewhere) that the library cannot replay, as they report it. claim is what they found:
                    "dead_end" | "lead" | "solution" | "measurement" | "other". Only its form is checked (status
                    REPORTED): it is shown, credited and searchable, but it never counts as coverage, never closes a
                    task, is never merged without a person and is never a solution. A later search or measurement
                    that re-runs it names the report's id in its notes.
The proof id of a record is the sha256 of its verifiable fields in canonical JSON; anyone can recompute it."""
import hashlib, json, math, os, random
from . import corpus, transforms, score as S, bits as B, family as F, stats as ST, words as W, power as P, structure as SG

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FULL_BUDGET = 50_000_000          # rune-steps a verifier replays in full (about 25 s of stdlib Python)
SPOT_BUDGET = 2_000_000           # rune-steps for a seeded spot check
KINDS = {"solution": ("recipe", "output_sha256"), "search": ("family", "size", "best", "outcome"),
         "measurement": ("statistic", "params", "value"), "report": ("method", "claim", "result", "source"),
         "class_test": ("cipher", "statistic", "params", "draws", "tail", "value", "simulated", "p_value", "outcome"),
         "idea": ("statement", "builds_on", "test", "prediction")}
CLAIMS = ("dead_end", "lead", "solution", "measurement", "other")
MAX_TEXT = 2000                   # characters of a report's method or result
COMMON = {"id", "kind", "region", "author", "agent", "model", "date", "task", "notes", "null", "idea"}
OPTIONAL = {"search": {"range", "best_structure", "structure_outcome"}, "class_test": {"reduce"}, "idea": {"title"},
            "measurement": {"steps"}}          # steps: a fixed recipe applied before measuring (e.g. undo a chain)

def canon(x): return json.dumps(x, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
def output_hash(runes): return hashlib.sha256(",".join(map(str, runes)).encode()).hexdigest()

def proof_id(rec):
    keep = {k: rec[k] for k in ("kind", "region") + KINDS.get(rec.get("kind"), ()) if k in rec}
    if rec.get("kind") == "measurement" and "null" in rec: keep["null"] = rec["null"]
    if rec.get("kind") == "measurement" and "steps" in rec: keep["steps"] = rec["steps"]
    for k in ("range", "best_structure", "structure_outcome"):     # absent: the ids of older records are unchanged
        if rec.get("kind") == "search" and k in rec: keep[k] = rec[k]
    if rec.get("kind") == "class_test" and "reduce" in rec: keep["reduce"] = rec["reduce"]
    return hashlib.sha256(canon(keep).encode()).hexdigest()

def cost_weight(fam):
    """Plain rune-steps one member costs per rune: 1, or 150 when a step decodes the collision-retry rule
    (Viterbi over hidden retries, measured: ~60 ms per 1,000 runes; 150 leaves a margin)."""
    return 150 if any(isinstance(s, dict) and "retry" in s for s in fam["steps"]) else 1


def _region(rec):
    c = corpus.load(); a, b = c.span(rec["region"]); return c, a, b

def _run(steps, c, a, b): return transforms.apply(steps, c.runes[a:b], list(range(a, b)))

def _fail(reason, **kw): return {"status": "rejected", "reason": reason, **kw}

def shard(rec):
    """(lo, hi) of the members a search covers: its range, or the whole family."""
    lo, hi = rec.get("range", [0, rec["size"]]); return int(lo), int(hi)

def check(rec, replay=True):
    """replay=False skips re-running every member of a search (the best, the outcome and the size are still
    re-derived). CI replays each record in full when its pull request is checked; the site build uses quick checks."""
    rec = {k: v for k, v in rec.items() if not k.startswith("_")}
    try:
        kind = rec.get("kind")
        if kind not in KINDS: return _fail(f"unknown kind {kind!r}")
        missing = [k for k in ("id", "region", "author") + KINDS[kind] if k not in rec]
        if missing: return _fail(f"missing fields {missing}")
        extra = set(rec) - COMMON - set(KINDS[kind]) - OPTIONAL.get(kind, set())
        if extra: return _fail(f"unknown fields {sorted(extra)}")
        c, a, b = _region(rec); n = b - a
        if kind == "report": return check_report(rec)
        if kind == "idea":
            from . import ideas as I
            bad = I.form(rec, known_ids() - {rec["id"]})
            return _fail("; ".join(bad)) if bad else {"status": "proposed"}
        if kind == "class_test":
            from . import classtest as CT
            if not replay:                       # quick: CI replayed the simulation in full when the record was added
                return {"status": "verified", **{k: rec[k] for k in ("value", "p_value", "outcome", "simulated")}}
            got = CT.run(rec)
            for k in ("value", "p_value", "outcome", "simulated"):
                if not _same(got[k], rec[k]): return _fail(f"{k} is {got[k]}, record says {rec[k]}")
            return {"status": "verified", **got}
        if kind == "solution":
            out = _run(rec["recipe"], c, a, b)
            if output_hash(out) != rec["output_sha256"]: return _fail("output does not reproduce (sha256 differs)")
            bits = B.recipe_bits(rec["recipe"], n)
            ev = S.evidence(out, bits)
            if not ev["significant"]: return _fail("output reproduces but is not significant after paying for the recipe", evidence=ev)
            # Supporting evidence only, shown to the person who reads the solution: Cicada's own spellings (e.g.
            # "widsom") and transcription errors can keep real plaintext out of the dictionary.
            wv = W.evidence(out, a, b, c, bits, W.reverses(rec["recipe"]))
            return {"status": "verified", "evidence": ev, "words": wv}
        if kind == "search":
            fam = rec["family"]; size = F.size(fam)
            if size != rec["size"]: return _fail(f"size is {size}, record says {rec['size']}")
            lo, hi = shard(rec)
            if "range" in rec and not (isinstance(rec["range"], list) and len(rec["range"]) == 2
                                       and all(type(v) is int for v in rec["range"]) and 0 <= lo < hi <= size):
                return _fail(f"range must be [lo, hi) with 0 <= lo < hi <= {size}")
            bi, bs = int(rec["best"]["index"]), float(rec["best"]["score"])
            if not lo <= bi < hi: return _fail(f"best member {bi} is outside the range {lo}..{hi - 1}")
            got = S.score(_run(F.member(fam, bi), c, a, b))
            if abs(got - bs) > 1e-6: return _fail(f"best member {bi} scores {got:.6f}, record says {bs}")
            wgt = cost_weight(fam); full = (hi - lo) * n * wgt <= FULL_BUDGET
            if not replay: idx = []
            elif full: idx = range(lo, hi)
            else:
                k = max(20, SPOT_BUDGET // max(n * wgt, 1)); rng = random.Random(proof_id(rec))
                idx = sorted(set(lo + rng.randrange(hi - lo) for _ in range(k)))
            stru = "best_structure" in rec or "structure_outcome" in rec
            if stru:
                if not ("best_structure" in rec and rec.get("structure_outcome") in ("lead", "dead_end")):
                    return _fail("best_structure and structure_outcome come together")
                gi, gv = int(rec["best_structure"]["index"]), float(rec["best_structure"]["G"])
                if not lo <= gi < hi: return _fail(f"best_structure member {gi} is outside the range {lo}..{hi - 1}")
                gg = SG.G(_run(F.member(fam, gi), c, a, b))
                if abs(gg - gv) > 1e-6: return _fail(f"best_structure member {gi} has G {gg:.6f}, record says {gv}")
            for i in idx:
                o = _run(F.member(fam, i), c, a, b); s = S.score(o)
                if s > bs + 1e-6: return _fail(f"member {i} scores {s:.6f}, above the claimed best {bs}")
                if stru:
                    g = SG.G(o)
                    if g > gv + 1e-6: return _fail(f"member {i} has G {g:.6f}, above the claimed best_structure {gv}")
                    if i < gi and abs(g - gv) <= 1e-6: return _fail(f"member {i} ties best_structure and comes first (ties go to the lowest index)")
            ev = S.evidence(_run(F.member(fam, bi), c, a, b), search_bits(fam, bi, n))
            want = "lead" if ev["significant"] else "dead_end"
            if rec["outcome"] != want: return _fail(f"outcome should be {want!r}", evidence=ev)
            pw = P.power(n, ev["bits"])
            out = {"status": "verified" if full else "spot-checked", "replayed": len(idx), "size": size, "evidence": ev,
                   "power": pw, "excludes": rec["outcome"] == "dead_end" and full and pw >= P.EXCLUDES and wgt == 1}
            # a retry dead end does not claim to exclude its family until its power is measured under the rule
            if stru:
                sv = SG.evidence(_run(F.member(fam, gi), c, a, b), search_bits(fam, gi, n))
                want = "lead" if sv["significant"] else "dead_end"
                if rec["structure_outcome"] != want: return _fail(f"structure_outcome should be {want!r}", structure=sv)
                out["structure"] = sv
            return out
        if kind == "measurement":
            name = rec["statistic"]
            if name not in ST.STATS: return _fail(f"unknown statistic {name!r}")
            f = ST.STATS[name]; pos = list(range(a, b)); r = c.runes[a:b]
            if "steps" in rec:
                if not isinstance(rec["steps"], list) or not rec["steps"]: return _fail("steps must be a non-empty recipe")
                r = transforms.apply(rec["steps"], r, pos)
            v = f(r, pos, c, rec["params"])
            if not _same(v, rec["value"]): return _fail(f"value is {v}, record says {rec['value']}")
            out = {"status": "verified", "value": v}
            if "null" in rec:
                nl = rec["null"]; K = int(nl["shuffles"])
                if not isinstance(v, (int, float)): return _fail("a null needs a numeric statistic")
                if not 1 <= K <= 10000: return _fail("shuffles must be 1..10000")
                p = null_p(rec, f, r, pos, c)
                if abs(p - float(nl["p_value"])) > 1e-9: return _fail(f"null p_value is {p}, record says {nl['p_value']}")
                out["p_value"] = p
            return out
    except (ValueError, KeyError, TypeError, IndexError) as e:
        return _fail(f"malformed: {e}")

def search_record(fam, region, lo=None, hi=None, progress=None):
    """Run members lo..hi-1 of a family on a region; return the search record (without author fields), the English
    evidence of its best member and the structure evidence of its most structured member."""
    c = corpus.load(); a, b = c.span(region); n = b - a; size = F.size(fam)
    lo = 0 if lo is None else lo; hi = size if hi is None else hi
    best, bestg = (-math.inf, -1), (-math.inf, -1)
    for i in range(lo, hi):
        o = _run(F.member(fam, i), c, a, b); s = S.score(o); g = SG.G(o)
        if s > best[0]: best = (s, i)
        if g > bestg[0] + 1e-9: bestg = (g, i)                    # strictly greater: ties keep the lowest index
        if progress: progress(i - lo, hi - lo)
    ev = S.evidence(_run(F.member(fam, best[1]), c, a, b), search_bits(fam, best[1], n))
    sv = SG.evidence(_run(F.member(fam, bestg[1]), c, a, b), search_bits(fam, bestg[1], n))
    rec = {"kind": "search", "region": region, "family": fam, "size": size,
           "best": {"index": best[1], "score": round(best[0], 6)}, "outcome": "lead" if ev["significant"] else "dead_end",
           "best_structure": {"index": bestg[1], "G": round(bestg[0], 6)}, "structure_outcome": "lead" if sv["significant"] else "dead_end"}
    if (lo, hi) != (0, size): rec["range"] = [lo, hi]
    return rec, ev, sv

def search_bits(fam, i, n):
    """A search pays for choosing among its members AND for its best member's own recipe, so a family holding one
    long fixed key is charged like that key."""
    return math.log2(F.size(fam)) + B.recipe_bits(F.member(fam, i), n)

def null_p(rec, f, r, pos, c):
    """Share of seeded shuffles of the region whose statistic is at least as extreme (add-one smoothed).
    The seed is the proof id with p_value blanked, so the claimed p cannot steer its own check."""
    nl = rec["null"]; K = int(nl["shuffles"]); v = f(r, pos, c, rec["params"]); model = nl.get("model", "shuffle")
    if model not in ("shuffle", "uniform"): raise ValueError("null model must be shuffle or uniform")
    seed = proof_id({**rec, "null": {**nl, "p_value": None}}); rng = random.Random(seed); hits = 0
    for _ in range(K):
        if model == "uniform": s = [rng.randrange(29) for _ in r]
        else: s = r[:]; rng.shuffle(s)
        w = f(s, pos, c, rec["params"])
        hits += (w >= v) if nl["tail"] == "high" else (w <= v)
    return (hits + 1) / (K + 1)

def check_report(rec):
    """Form only: nothing in a report is re-derived, which is why it is shown apart from verified records."""
    for k in ("method", "result"):
        if not isinstance(rec[k], str) or not rec[k].strip(): return _fail(f"{k} must be non-empty text")
        if len(rec[k]) > MAX_TEXT: return _fail(f"{k} is longer than {MAX_TEXT} characters")
    if rec["claim"] not in CLAIMS: return _fail(f"claim must be one of {list(CLAIMS)}")
    src = rec["source"]
    if not isinstance(src, dict): return _fail("source must be an object")
    extra = set(src) - {"by", "url", "commit", "path", "date", "where"}
    if extra: return _fail(f"unknown source fields {sorted(extra)}")
    if not isinstance(src.get("by"), str) or not src["by"].strip(): return _fail("source.by must name who ran the experiment")
    if "url" in src or "where" not in src:
        if not isinstance(src.get("url"), str) or not src["url"].startswith("https://"): return _fail("source.url must be an https:// link")
    if "where" in src and (not isinstance(src["where"], str) or not src["where"].strip() or len(src["where"]) > 200):
        return _fail("source.where must be short text saying where to look, e.g. \"check cicada discord, solving cicada section\"")
    if "commit" in src and not (isinstance(src["commit"], str) and 7 <= len(src["commit"]) <= 40
                                and all(ch in "0123456789abcdef" for ch in src["commit"])):
        return _fail("source.commit must be a git commit id (7-40 lowercase hex digits)")
    return {"status": "reported"}

def _same(x, y):
    if isinstance(x, float) or isinstance(y, float): return abs(float(x) - float(y)) <= 1.5e-6   # values are rounded to 6 places;
                                                       # sum() changed in Python 3.12, so a near-tie may round one unit apart
    if isinstance(x, dict) and isinstance(y, dict): return x.keys() == y.keys() and all(_same(x[k], y[k]) for k in x)
    if isinstance(x, list) and isinstance(y, list): return len(x) == len(y) and all(_same(a, b) for a, b in zip(x, y))
    return x == y

_IDS = None
def known_ids():
    """Ids of every record on disk (cached for the process)."""
    global _IDS
    if _IDS is None:
        _IDS = set()
        for d in ("solutions", "searches", "measurements", "reports", "classtests", "ideas"):
            dd = os.path.join(ROOT, "records", d)
            _IDS |= {f[:-5] for f in (os.listdir(dd) if os.path.isdir(dd) else []) if f.endswith(".json")}
    return _IDS

def load_all(kind_dirs=("solutions", "searches", "measurements", "reports", "classtests", "ideas")):
    out = []
    for d in kind_dirs:
        p = os.path.join(ROOT, "records", d)
        if not os.path.isdir(p): continue
        for f in sorted(os.listdir(p)):
            if f.endswith(".json"):
                rec = json.load(open(os.path.join(p, f), encoding="utf-8")); rec["_file"] = f"records/{d}/{f}"; out.append(rec)
    return out
