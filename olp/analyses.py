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
    Undoing the chain gives d_i = c_i - c_(i-1) = p_i + k_i, whose letters have frequencies P*Q (P the plaintext's).
    The cipher repeats a rune exactly when d_i = 0, with chance sum_x P(x) Q(-x). Keeping that as low as the unsolved
    pages (0.66%) forces Q onto the negatives of rare plaintext runes, which makes P*Q uneven. The least unevenness
    possible is a convex problem (minimise the IoC of P*Q under the repeat limit), solved here exactly enough by
    exponentiated gradient. The differenced unsolved text is far more even than that least value.

    Plaintext. The solved pages' English (cautious: it never uses some rare runes, which helps the cipher) and the
    pinned English reference (a check). Chance spread: random text of the same length and the same share of zero
    differences. Attack: encrypt the solved pages' English with chain ciphers whose key letters are drawn from the
    optimal Q; their repeats and differenced IoC must sit at the bound.
    """
    import random as _r
    from . import power as PW, stats as ST
    by = {r["id"]: r for r in records}
    obs = by["measure-unsolved-differenced-ioc"]["value"]; n = 12956; rep_obs = by["measure-unsolved-doublets"]["value"] / (n - 1)
    if (obs, rep_obs) in _CHAIN: return _CHAIN[(obs, rep_obs)]
    def least(Pp, limit):
        conv = lambda Q: [sum(Pp[x] * Q[(y - x) % N] for x in range(N)) for y in range(N)]
        rep_ = lambda Q: sum(Pp[x] * Q[(-x) % N] for x in range(N))
        best = None
        for lam in (5, 20, 80, 320):
            Q = [1 / N] * N
            for _ in range(3000):
                d = conv(Q); g = [2 * N * sum(d[(x + q) % N] * Pp[x] for x in range(N)) for q in range(N)]
                if rep_(Q) > limit:
                    for q in range(N): g[q] += lam * Pp[(-q) % N]
                w = [Q[q] * math.exp(-0.5 * g[q]) for q in range(N)]; s = sum(w); Q = [v / s for v in w]
            v = N * sum(x * x for x in conv(Q))
            if rep_(Q) <= limit * 1.02 and (best is None or v < best[0]): best = (v, rep_(Q), Q)
        return best
    t = PW.control_text(); Ps = [t.count(x) / len(t) for x in range(N)]
    solved, ref = least(Ps, rep_obs), least(ST.english_unigram(), rep_obs)
    rng = _r.Random("olp-chain-bound"); vals = []
    for _ in range(200):
        cnt = [0] * N
        for _ in range(n): cnt[0 if rng.random() < rep_obs else 1 + rng.randrange(N - 1)] += 1
        vals.append(N * sum(k * (k - 1) for k in cnt) / (n * (n - 1)))
    m = sum(vals) / len(vals); sd = math.sqrt(sum((v - m) ** 2 for v in vals) / len(vals))
    Q = solved[2]; cum = [sum(Q[:i + 1]) for i in range(N)]; att = []
    for _ in range(20):                                   # attack: chain ciphers keyed from the optimal Q, on English
        k = [next((i for i in range(N) if cum[i] >= u), N - 1) for u in (rng.random() for _ in range(len(t)))]
        d = [(t[i] + k[i]) % N for i in range(len(t))]
        cnt = [0] * N
        for x in d: cnt[x] += 1
        att.append((sum(1 for x in d if x == 0) / len(d), N * sum(c * (c - 1) for c in cnt) / (len(d) * (len(d) - 1))))
    _CHAIN[(obs, rep_obs)] = {"observed_ioc": obs, "repeat_share": rep_obs, "least_ioc_solved": solved[0], "least_ioc_reference": ref[0],
            "chance_mean": m, "chance_sd": sd, "z_solved": (solved[0] - obs) / sd, "z_reference": (ref[0] - obs) / sd,
            "attack": {"repeats_mean": sum(a for a, _ in att) / len(att), "ioc_min": min(b for _, b in att), "ioc_mean": sum(b for _, b in att) / len(att)},
            "closed": (solved[0] - obs) / sd >= 3.5}
    return _CHAIN[(obs, rep_obs)]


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
    if ops == ["autokey"]:
        return "repeated-neighbours", ("plaintext autokey leaves 2.4-5.4% repeated neighbours on English for every primer of 1-20 runes; "
                                       "the class test rules it out on all 8 unsolved sections")
    if ops == ["difference"]:
        return "repeated-neighbours", ("ciphertext autokey: undoing it leaves the plaintext itself, but the differenced text is as even as "
                                       "random runes, and its repeated neighbours rule it out on 7 of 8 sections")
    if ops and ops[0] == "difference" and ops[1:] and set(ops[1:]) <= KEY_OPS | MAP_OPS:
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
