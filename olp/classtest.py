"""Class tests: can a whole class of ciphers have produced this text?

A class is written like a search family: decryption steps whose parameters are variables. Here each variable is
DRAWN at random instead of enumerated, and the steps are run backwards (each op's inverse, in reverse order) to
ENCRYPT English: windows of the solved pages' plaintext, as long as the region. A statistic is measured on each
simulated ciphertext and on the real one. If the real value lies beyond what the class produces in (nearly) every
draw, the class did not make this text, under the stated assumptions (English like the solved pages; the class as
written). The draws are seeded by the record's definition, so anyone replays exactly the same simulation.

Draw domains (variables):
  {"range": [lo, hi]}                       an integer, uniform
  {"values": [v1, v2, ...]}                 one of the values, uniform
  {"key": {"length": L | [lo, hi] | "n", "alphabet": [..] (optional)}}
                                            a key of L runes ("n": as long as the region), each uniform over the
                                            alphabet (default all 29)
  {"permutation": {}}                       a random ordering of the 29 runes (a mixed alphabet)
"""
import hashlib, json, math, random
from . import corpus, power as P, stats as ST, transforms as T
from .runes import N

MIN_DRAWS, MAX_DRAWS = 99, 1000
EXCLUDE_P = 0.01                     # excluded when at most 1% of draws (add-one) reach the real value
FIELDS = ("cipher", "statistic", "params", "reduce", "draws", "tail")   # the definition: it alone seeds the draws


def draw(vars_, rng, n):
    out = {}
    for name in sorted(vars_):
        d = vars_[name]
        if "range" in d: lo, hi = d["range"]; out[name] = rng.randint(int(lo), int(hi))
        elif "values" in d: out[name] = d["values"][rng.randrange(len(d["values"]))]
        elif "key" in d:
            k = d["key"]; L = k["length"]; alpha = k.get("alphabet", list(range(N)))
            L = n if L == "n" else (rng.randint(int(L[0]), int(L[1])) if isinstance(L, list) else int(L))
            if L < 1: raise ValueError("key length must be at least 1")
            out[name] = [alpha[rng.randrange(len(alpha))] for _ in range(L)]
        elif "permutation" in d: p = list(range(N)); rng.shuffle(p); out[name] = p
        else: raise ValueError(f"unknown draw domain for {name!r}")
    return out


def fill(steps, vals):
    def f(x):
        if isinstance(x, dict):
            if set(x) == {"var"}: return vals[x["var"]]
            return {k: f(v) for k, v in x.items()}
        if isinstance(x, list): return [f(v) for v in x]
        return x
    return f(steps)


def encipher(steps, plain, positions):
    """Run a decryption recipe backwards: the inverse of each step, last step first."""
    out = list(plain)
    for s in reversed(steps): out = T.invert(s, out, positions)
    return out


def reduce_value(v, how):
    if how is None:
        if not isinstance(v, (int, float)): raise ValueError("a statistic with several values needs reduce")
        return v
    if not isinstance(v, dict): raise ValueError("reduce applies to a statistic with several values")
    if how == "max": return max(v.values())
    if how == "min": return min(v.values())
    return v[str(how)]


def seed(rec):
    return hashlib.sha256(json.dumps({k: rec.get(k) for k in ("region",) + FIELDS}, sort_keys=True,
                                     separators=(",", ":")).encode()).hexdigest()


def run(rec, keep=False):
    """Recompute a class test: the real value, the simulated values and the verdict (keep=True also returns every
    simulated value, for plots)."""
    c = corpus.load(); a, b = c.span(rec["region"]); n = b - a; pos = list(range(a, b))
    name = rec["statistic"]
    if name not in ST.STATS: raise ValueError(f"unknown statistic {name!r}")
    f = ST.STATS[name]; how = rec.get("reduce"); K = int(rec["draws"])
    if not MIN_DRAWS <= K <= MAX_DRAWS: raise ValueError(f"draws must be {MIN_DRAWS}..{MAX_DRAWS}")
    if rec["tail"] not in ("high", "low"): raise ValueError("tail must be high or low")
    real = reduce_value(f(c.runes[a:b], pos, c, rec["params"]), how)
    text = P.control_text(); L = len(text); rng = random.Random(seed(rec)); sims = []
    for _ in range(K):
        o = rng.randrange(L); plain = [text[(o + i) % L] for i in range(n)]
        steps = fill(rec["cipher"]["steps"], draw(rec["cipher"]["vars"], rng, n))
        sims.append(reduce_value(f(encipher(steps, plain, pos), pos, c, rec["params"]), how))
    # tail "low": the class pushes the statistic UP (e.g. IoC), so the real text is excluded if it sits below
    # nearly all draws; "high" the other way round.
    reach = sum(1 for s in sims if (s <= real if rec["tail"] == "low" else s >= real))
    p = (reach + 1) / (K + 1); mean = sum(sims) / K; sd = math.sqrt(sum((s - mean) ** 2 for s in sims) / K)
    out = {"value": round(real, 6), "p_value": round(p, 6), "outcome": "excluded" if p <= EXCLUDE_P else "not_excluded",
           "simulated": {"min": round(min(sims), 6), "max": round(max(sims), 6), "mean": round(mean, 6), "sd": round(sd, 6)}}
    if keep: out["sims"] = sims
    return out
