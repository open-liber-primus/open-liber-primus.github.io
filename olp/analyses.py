"""Analyses: arguments that close whole branches at once, recomputed from pinned data and records, and attacked
with simulations before they are believed.

doublet_bound()  No key independent of the plaintext made the unsolved pages, unless it is nearly constant-step.

  Claim. Let c_i = s(p_i + k_i) (mod 29) for a fixed one-to-one map s (or none), with a key k that does not depend
  on the plaintext p. Then
      P(c_i = c_(i-1)) = P(p_i - p_(i-1) = -(k_i - k_(i-1))) = sum_d P(plain step = d) * P(key step = -d).
  This is an average of the plaintext's step frequencies, weighted by how often the key takes each step. So:
    - for ANY such key it is at least the rarest plaintext step;
    - if the key takes no single step more than half the time, it is at least the average of the two rarest steps.
  A key that takes one step more than half the time is close to k_i = k_0 + i*d, which repeats every 29 runes; the
  period measurement (no repeating key up to 100) rules that out separately.

  Plaintext. Step frequencies come from the solved pages (2,977 runes of this book's own English; the cautious
  model) and from pinned English (758,514 pairs of Walden and the Meditations; a check). Each rate is lowered by 3.5
  standard errors before use. Pairs touching an F rune are dropped, in case F is copied unencrypted.

  Attack. The claim is tested by simulation: the solved pages' English is encrypted with random independent keys
  (one-time pads, repeating keys, and the worst case, constant-step keys) and the share of equal neighbours is
  counted. The proof predicts the worst case sits exactly at the rarest step, and every other key above it.
"""
import json, math, os, random
from .runes import N, INDEX

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
Z = 3.5                              # standard errors below each estimate: covers choosing among 29 values
CLOSE_P = 0.01


def _steps(runes):
    d = [0] * N
    for i in range(1, len(runes)): d[(runes[i] - runes[i - 1]) % N] += 1
    return d


def english_differences():
    """Step counts p_i - p_(i-1) mod 29 over neighbouring runes of the pinned English reference."""
    d = json.load(open(os.path.join(ROOT, "olp", "data", "english3.json"), encoding="utf-8"))
    diff = [0] * N; pairs = {}
    for k, c in d["counts"].items():
        a, b, _ = map(int, k.split(",")); pairs[(a, b)] = pairs.get((a, b), 0) + c
    for (a, b), c in pairs.items(): diff[(b - a) % N] += c
    return diff


def _model(diff):
    tot = sum(diff); s = sorted(diff)
    return {"pairs": tot, "rarest": s[0] / tot, "two_rarest": (s[0] + s[1]) / 2 / tot,
            "bound_any": (s[0] - Z * math.sqrt(s[0])) / tot,
            "bound_spread": ((s[0] + s[1]) / 2 - Z * math.sqrt((s[0] + s[1]) / 4)) / tot}


def _binom_le(k, n, p):
    """P(X <= k) for X ~ Binomial(n, p), in log space."""
    if p <= 0: return 1.0
    t = [math.lgamma(n + 1) - math.lgamma(j + 1) - math.lgamma(n - j + 1) + j * math.log(p) + (n - j) * math.log1p(-p) for j in range(k + 1)]
    m = max(t); return math.exp(m) * sum(math.exp(x - m) for x in t)


def attack(plain, draws=200, seed="olp-doublet-attack"):
    """Encrypt the plaintext with random independent keys; the lowest share of equal neighbours for each kind of key."""
    rng = random.Random(seed); n = len(plain); out = {}
    def rate(k): c = [(plain[i] + k[i]) % N for i in range(n)]; return sum(1 for i in range(1, n) if c[i] == c[i - 1]) / (n - 1)
    def otp(): return [rng.randrange(N) for _ in range(n)]
    def rep():
        L = rng.randint(1, 60); kk = [rng.randrange(N) for _ in range(L)]; return [kk[i % L] for i in range(n)]
    def const():
        s = rng.randrange(N); return [(s * i) % N for i in range(n)]
    for name, gen in (("one-time pad", otp), ("repeating key, 1-60 runes", rep), ("constant step (the worst case)", const)):
        rs = [rate(gen()) for _ in range(draws)]; out[name] = {"lowest": min(rs), "mean": sum(rs) / len(rs)}
    return out


def doublet_bound(records):
    """The bound per region, under the cautious plaintext model, with the attack's results."""
    from . import corpus, power as P
    plain = P.control_text()
    solved, eng = _model(_steps(plain)), _model(english_differences())
    by = {r["id"]: r for r in records}; c = corpus.load(); F = INDEX["ᚠ"]
    regions = [("measure-unsolved-doublets", {"segments": [7, 15]})] + \
              [(f"classtest-seg{s:02d}-repeating-key-doublets", {"segment": s}) for s in (7, 8, 9, 11, 12, 13, 14, 15)] + \
              [("classtest-seg01-repeating-key-doublets", {"segment": 1}), ("classtest-seg05-repeating-key-doublets", {"segment": 5}),
               ("classtest-seg16-prime-streams-doublets", {"segment": 16})]      # controls: solved with independent keys
    rows = []
    for rid, region in regions:
        r = by.get(rid)
        if r is None: continue
        a, b = c.span(region); runes = c.runes[a:b]; n = b - a
        pairs = n - 1; keep = (pairs - sum(1 for i in range(1, n) if runes[i] == F or runes[i - 1] == F)) / pairs
        bound = solved["bound_spread"] * keep; obs = int(r["value"]); p = _binom_le(obs, pairs, bound)
        rows.append({"region": region, "record": rid, "runes": n, "observed": obs, "control": region.get("segment") in (1, 5, 16),
                     "least_expected": round(pairs * bound, 1), "p": p, "closed": p <= CLOSE_P,
                     "p_english_reference": _binom_le(obs, pairs, eng["bound_spread"] * keep)})
    return {"solved_pages": solved, "english_reference": eng, "z": Z, "regions": rows, "attack": attack(plain)}


def chain_bound(records):
    """No chain cipher with a key that ignores the plaintext made sections 7-15 (repeating key or not).

    Claim. Let c_i = c_(i-1) + p_i + k_i (mod 29) with k independent of p, the key's letters drawn with frequencies Q.
    Undoing the chain (each rune minus the one before) gives d_i = p_i + k_i, whose letters have frequencies P*Q (P the
    plaintext's). The cipher repeats a rune exactly when d_i = 0, with chance r(Q) = sum_x P(x) Q(-x). Few repeats force
    Q onto the negatives of rare plaintext runes, which makes P*Q uneven. For every repeat rate the least unevenness
    (IoC of P*Q) is a convex problem; sweeping its Lagrange multiplier traces the whole trade-off curve.

    Test. For each point of the curve, the chance of seeing as few repeats as the pages (binomial) AND a differenced
    text as even as theirs (normal, spread measured on random text of the same length and repeats). The cipher gets
    its best point: the headline is the largest such chance. Closed when it is at most CLOSE_P.

    Plaintext. The solved pages' English (cautious: it never uses some rare runes, which helps the cipher); the pinned
    English reference as a check. Attack: chain ciphers keyed at the optimum, on English, land on the curve.
    Controls: true chain ciphers on English (random keys, and keys at the optimum) must stay open.
    """
    import random as _r
    from . import power as PW, stats as ST
    by = {r["id"]: r for r in records}
    if "measure-unsolved-differenced-ioc" not in by or "measure-unsolved-doublets" not in by: return None   # records not merged yet
    obs = by["measure-unsolved-differenced-ioc"]["value"]; n = 12956; pairs = n - 1; k_obs = int(by["measure-unsolved-doublets"]["value"])
    if (obs, k_obs) in _CHAIN: return _CHAIN[(obs, k_obs)]
    rep_obs = k_obs / pairs

    def frontier(Pp):
        """(repeat rate, least IoC, Q) along a grid of repeat limits 0.60%..1.50% and beyond, each the least-uneven key
        letters allowed (exponentiated gradient with a hinge penalty, warm-started from the previous limit)."""
        conv = lambda Q: [sum(Pp[x] * Q[(y - x) % N] for x in range(N)) for y in range(N)]
        rep_ = lambda Q: sum(Pp[x] * Q[(-x) % N] for x in range(N))
        pts, start = [], [1 / N] * N
        for limit in [0.06 - 0.005 * i for i in range(10)] + [0.0150 - 0.0005 * i for i in range(19)]:
            best = None
            for lam in (5, 20, 80):
                Q = list(start)
                for _ in range(500):
                    d = conv(Q); g = [2 * N * sum(d[(x + q) % N] * Pp[x] for x in range(N)) for q in range(N)]
                    if rep_(Q) > limit:
                        for q in range(N): g[q] += lam * Pp[(-q) % N]
                    w = [Q[q] * math.exp(-0.5 * g[q]) for q in range(N)]; s_ = sum(w); Q = [v / s_ for v in w]
                v = N * sum(x * x for x in conv(Q))
                if rep_(Q) <= limit * 1.02 and (best is None or v < best[1]): best = (rep_(Q), v, Q)
            if best: pts.append(best); start = best[2]
        return pts

    def chance_sd(m, rep_share, seed):
        rng = _r.Random(seed); vals = []
        for _ in range(200):
            cnt = [0] * N
            for _ in range(m): cnt[0 if rng.random() < rep_share else 1 + rng.randrange(N - 1)] += 1
            vals.append(N * sum(c * (c - 1) for c in cnt) / (m * (m - 1)))
        mu_ = sum(vals) / len(vals); return mu_, math.sqrt(sum((v - mu_) ** 2 for v in vals) / len(vals))

    def phi(z): return 0.5 * math.erfc(-z / math.sqrt(2))
    def best_chance(pts, k, npairs, ioc, sd):
        """The cipher's best point on the curve: the largest chance of so few repeats and so even a differenced text."""
        return max(((_binom_le(k, npairs, r) * phi((ioc - least) / sd)), r, least) for r, least, _ in pts)

    t = PW.control_text(); Ps = [t.count(x) / len(t) for x in range(N)]
    fs, fr = frontier(Ps), frontier(ST.english_unigram())
    m_, sd = chance_sd(n, rep_obs, "olp-chain-bound")
    p_s, r_s, l_s = best_chance(fs, k_obs, pairs, obs, sd); p_r, r_r, l_r = best_chance(fr, k_obs, pairs, obs, sd)
    rng = _r.Random("olp-chain-attack"); L = len(t)
    def chain_text(Q):
        cum = [sum(Q[:i + 1]) for i in range(N)]
        def one():
            u = rng.random(); return next((i for i in range(N) if cum[i] >= u), N - 1)
        k = [one() for _ in range(L)]
        return [(t[i] + k[i]) % N for i in range(L)]           # the differenced text d = p + k
    def stats_of(d):
        cnt = [0] * N
        for x in d: cnt[x] += 1
        return sum(1 for x in d if x == 0), N * sum(c * (c - 1) for c in cnt) / (len(d) * (len(d) - 1))
    near = min(fs, key=lambda p_: abs(p_[0] - rep_obs))      # the optimum at the pages' own repeat rate
    att = [stats_of(chain_text(near[2])) for _ in range(20)]
    _, sd_short = chance_sd(L, rep_obs, "olp-chain-control")
    controls = []
    for name, Q in (("random key", [1 / N] * N), ("key at the optimum", near[2])):
        k_c, ioc_c = stats_of(chain_text(Q))
        controls.append({"name": name, "repeats": k_c / (L - 1), "ioc": ioc_c,
                         "chance": best_chance(fs, k_c, L - 1, ioc_c, sd_short)[0]})
    _CHAIN[(obs, k_obs)] = {
        "observed_ioc": obs, "repeat_share": rep_obs, "chance_mean": m_, "chance_sd": sd,
        "least_ioc_at_observed_rate": near[1], "frontier": [(r, l) for r, l, _ in fs],
        "weakest": {"chance": p_s, "repeat_rate": r_s, "least_ioc": l_s},
        "weakest_reference": {"chance": p_r, "repeat_rate": r_r, "least_ioc": l_r},
        "attack": {"repeats_mean": sum(a for a, _ in att) / len(att) / L, "ioc_mean": sum(b for _, b in att) / len(att),
                   "ioc_min": min(b for _, b in att)},
        "controls": controls, "closed": p_s <= CLOSE_P}
    return _CHAIN[(obs, k_obs)]


_CHAIN = {}


KEY_OPS = {"vigenere", "stream", "shift", "progressive", "recurrence"}   # a key that ignores the text
MAP_OPS = {"atbash", "affine", "substitution"}                         # a fixed letter swap
ORDER_OPS = {"reverse"}                                                # keeps neighbours next to each other


def family_argument(steps):
    """Does the proof close this search family? (argument id, reason) or (None, reason).

    The proof covers c = s(p + k): a key that ignores the text, with any fixed swap s applied AFTER the key. In a
    decryption recipe that means every swap comes before every key step (it undoes the outer layer first). A swap
    after a key step in the recipe is a swap before the key in encryption (Quagmire-type): it changes the plaintext's
    step frequencies, so the bound does not apply. A step that reads the text (autokey, difference) is not covered;
    neither is any op this function does not know."""
    ops = [s.get("op") for s in steps if isinstance(s, dict)]
    if any(isinstance(s, dict) and "retry" in s for s in steps):
        return None, "the key reacts to the text (collision-retry rule, #25): no argument here covers it"
    if ops == ["autokey"]:
        return "repeated-neighbours", ("plaintext autokey leaves 2.4-5.4% repeated neighbours on English for every primer of 1-20 runes; "
                                       "the class test rules it out on all 8 unsolved sections")
    if ops == ["difference"]:
        return "repeated-neighbours", ("ciphertext autokey: undoing it leaves the plaintext itself, but the differenced text is as even as "
                                       "random runes, and its repeated neighbours rule it out on 7 of 8 sections")
    if ops and ops[0] == "difference" and steps[0].get("mode", "sub") == "sub" and ops[1:] and set(ops[1:]) <= KEY_OPS | MAP_OPS:
        if any(o in MAP_OPS for o in ops[1:]) and ops[-1] in MAP_OPS:
            return None, "a chain cipher with a letter swap inside: the chain proof does not cover it"
        return "chain-key", ("a chain cipher whose key ignores the plaintext: to repeat as rarely as these pages, the key must use "
                             "letters that make the differenced text uneven, and it is not (the second proof on Analyses), for "
                             "sections 7-15 together; one measurement task per section checks each alone")
    unknown = [o for o in ops if o not in KEY_OPS | MAP_OPS | ORDER_OPS]
    if unknown: return None, f"the key depends on the text or the step is not covered by the proof ({', '.join(sorted(set(unknown)))})"
    if not any(o in KEY_OPS for o in ops):
        return "flat-frequencies", "no key: a fixed letter swap or reordering keeps English's uneven rune counts, and the unsolved pages are flat"
    first_key = min(i for i, o in enumerate(ops) if o in KEY_OPS)
    if any(o in MAP_OPS for o in ops[first_key:]): return None, "a letter swap before the key (Quagmire-type) changes the plaintext's steps; the proof does not cover it"
    return "independent-key", ("the key ignores the plaintext: the proof rules such keys out for sections 7-15 together, not for "
                               "one section alone; a search of one section can still pay off only if that section uses a different "
                               "kind of cipher from the other unsolved sections (assumption A12)")


def text(res):
    s, e = res["solved_pages"], res["english_reference"]
    L = [f"Plaintext steps, solved pages ({s['pairs']:,} pairs): rarest {s['rarest'] * 100:.2f}%, two rarest {s['two_rarest'] * 100:.2f}%, "
         f"cautious bound {s['bound_spread'] * 100:.2f}%.",
         f"Check, pinned English ({e['pairs']:,} pairs): rarest {e['rarest'] * 100:.2f}%, cautious bound {e['bound_spread'] * 100:.2f}%.",
         "Attack (solved pages' English, random independent keys): "
         + "; ".join(f"{k}: lowest {v['lowest'] * 100:.2f}%" for k, v in res["attack"].items()),
         "region                  runes  observed  least possible  chance    closed"]
    for r in res["regions"]:
        reg = "sections 7-15" if "segments" in r["region"] else f"section {r['region']['segment']}"
        L.append(f"{reg + (' (control)' if r['control'] else ''):22s} {r['runes']:6,} {r['observed']:9d} {r['least_expected']:15.1f}  "
                 f"{r['p']:.1e}   {'yes' if r['closed'] else 'no'}")
    return "\n".join(L)
