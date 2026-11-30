"""Analyses: arguments that close whole branches at once, with every number recomputed from pinned data and records.

doublet_bound()  No key that is independent of the plaintext can have made the unsolved pages.

  Claim. Let c_i = s(p_i + k_i) (mod 29) for a fixed one-to-one map s (s may be the identity; "minus k" is the
  same with -k), where the key sequence k is independent of the plaintext p. Then
      P(c_i = c_(i-1)) = P(p_i - p_(i-1) = -(k_i - k_(i-1))) = sum_d P(dp = d) P(dk = -d) >= min_d P(dp = d).
  The middle step uses independence; the last holds because the P(dk = -d) add up to 1. So the share of equal
  neighbours can never fall below the plaintext's RAREST neighbour difference, whatever the key: repeating, running
  from any book, a number stream, a random generator, a one-time pad.

  Numbers. The plaintext's neighbour differences are counted in the pinned English reference (758,514 rune pairs from
  Walden and the Meditations, olp/data/english3.json). The rarest is taken minus 3.5 standard errors, which covers
  picking the smallest of 29 estimates. Pairs touching an F rune are removed from the bound, in case F runes are
  copied unkeyed (the F rule). The observed count comes from records. The chance of seeing so few equal neighbours
  if the bound held is a binomial tail.
"""
import json, math, os
from .runes import N, INDEX

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
Z = 3.5                              # standard errors below the rarest estimate: covers choosing the minimum of 29
CLOSE_P = 0.01


def english_differences():
    """Counts of p_i - p_(i-1) mod 29 over neighbouring runes of the pinned English reference."""
    d = json.load(open(os.path.join(ROOT, "olp", "data", "english3.json"), encoding="utf-8"))
    diff = [0] * N; pairs = {}
    for k, c in d["counts"].items():
        a, b, _ = map(int, k.split(",")); pairs[(a, b)] = pairs.get((a, b), 0) + c
    for (a, b), c in pairs.items(): diff[(b - a) % N] += c
    return diff, d.get("sources", [])


def _binom_le(k, n, p):
    """P(X <= k) for X ~ Binomial(n, p), in log space."""
    t = [math.lgamma(n + 1) - math.lgamma(j + 1) - math.lgamma(n - j + 1) + j * math.log(p) + (n - j) * math.log1p(-p) for j in range(k + 1)]
    m = max(t); return math.exp(m) * sum(math.exp(x - m) for x in t)


def doublet_bound(records):
    """The bound, and per region: runes, observed equal neighbours (from a record), the least any independent key
    could give, the chance of so few under it, and whether the branch is closed there."""
    from . import corpus
    diff, sources = english_differences(); tot = sum(diff)
    d_min = min(range(N), key=lambda d: diff[d]); rate = diff[d_min] / tot
    low = (diff[d_min] - Z * math.sqrt(diff[d_min])) / tot
    by = {r["id"]: r for r in records}; c = corpus.load(); F = INDEX["ᚠ"]
    rows = []
    regions = [("measure-unsolved-doublets", {"segments": [7, 15]})] + \
              [(f"classtest-seg{s:02d}-repeating-key-doublets", {"segment": s}) for s in (7, 8, 9, 11, 12, 13, 14, 15)] + \
              [("classtest-seg01-repeating-key-doublets", {"segment": 1}), ("classtest-seg05-repeating-key-doublets", {"segment": 5}),
               ("classtest-seg16-prime-streams-doublets", {"segment": 16})]      # controls: solved with independent keys
    for rid, region in regions:
        r = by.get(rid)
        if r is None: continue
        a, b = c.span(region); runes = c.runes[a:b]; n = b - a
        pairs = n - 1; f_pairs = sum(1 for i in range(1, n) if runes[i] == F or runes[i - 1] == F)
        bound = low * (pairs - f_pairs) / pairs                 # pairs touching F might be copied unkeyed: drop them
        obs = int(r["value"]); p = _binom_le(obs, pairs, bound)
        rows.append({"region": region, "record": rid, "runes": n, "observed": obs, "observed_rate": obs / pairs,
                     "control": region.get("segment") in (1, 5, 16),
                     "least_expected": round(pairs * bound, 1), "bound_rate": bound, "p": p, "closed": p <= CLOSE_P})
    return {"pairs_in_english": tot, "rarest_difference": d_min, "rarest_rate": rate, "rate_lower_bound": low,
            "sources_sha256": sources, "z": Z, "regions": rows}


def text(res):
    L = [f"English reference: {res['pairs_in_english']:,} neighbouring rune pairs. Rarest difference: {res['rarest_difference']} "
         f"({res['rarest_rate'] * 100:.2f}%; lower bound {res['rate_lower_bound'] * 100:.2f}%).",
         "region                  runes  observed  least possible  chance        closed"]
    for r in res["regions"]:
        reg = "sections 7-15" if "segments" in r["region"] else f"section {r['region']['segment']}"
        L.append(f"{reg + (' (control)' if r['control'] else ''):22s} {r['runes']:6,} {r['observed']:9d} {r['least_expected']:15.1f}  {r['p']:.1e}  {'yes' if r['closed'] else 'no'}")
    return "\n".join(L)
