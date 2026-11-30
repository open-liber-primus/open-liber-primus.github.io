"""The statistics library: named, deterministic measurements on a region. Adding one is a reviewed code change.
Each takes (runes, positions, corpus, params) and returns a number (or a list/dict of numbers)."""
import json, math, os
from .runes import N, PRIMES

_ENG = None
def english_unigram():
    """Rune frequencies of the English reference texts (from olp/data/english3.json), smoothed so none is zero."""
    global _ENG
    if _ENG is None:
        d = json.load(open(os.path.join(os.path.dirname(__file__), "data", "english3.json")))
        f = [0.5] * N
        for k, cnt in d["counts"].items(): f[int(k.split(",")[2])] += cnt
        t = sum(f); _ENG = [x / t for x in f]
    return _ENG

def ioc(r, pos, c, p):
    """Index of coincidence, normalised so uniform random text gives about 1.0 (English runes: about 1.7-1.8)."""
    n = len(r); f = [0] * N
    for x in r: f[x] += 1
    return round(N * sum(k * (k - 1) for k in f) / (n * (n - 1)), 6) if n > 1 else 0.0

def doublets(r, pos, c, p):
    """How many adjacent pairs are the same rune (expected about (n-1)/29 for random text)."""
    return sum(1 for i in range(1, len(r)) if r[i] == r[i - 1])

def lag_coincidences(r, pos, c, p):
    """For each lag k in params["lags"], how many i have r[i] == r[i+k] (a Vigenere key length shows as a peak)."""
    return {str(k): sum(1 for i in range(len(r) - k) if r[i] == r[i + k]) for k in p["lags"]}

def frequencies(r, pos, c, p):
    """Count of each rune, by index 0..28."""
    f = [0] * N
    for x in r: f[x] += 1
    return f

def word_lengths(r, pos, c, p):
    """Histogram of word lengths (by the transcription's word marks) in the region: {length: count}."""
    a = pos[0]; h = {}
    for L in c.words(a, pos[-1] + 1): h[str(L)] = h.get(str(L), 0) + 1
    return dict(sorted(h.items(), key=lambda kv: int(kv[0])))

def prime_sum(r, pos, c, p):
    """Sum of the Gematria prime values of the region (the solved pages use such sums, e.g. for page numbers)."""
    return sum(PRIMES[x] for x in r)

def unigram_distance(r, pos, c, p):
    """How far the region's rune frequencies are from a reference, in bits (KL divergence): params {"to": "uniform"}
    (0 for perfectly flat; English text is about 0.45) or {"to": "english"} (0 for English-like frequencies). Test a
    claim about it with a null of random runes: --null K high --null-model uniform."""
    n = len(r); f = [0] * N
    for x in r: f[x] += 1
    ref = [1 / N] * N if p.get("to", "uniform") == "uniform" else english_unigram()
    if p.get("to", "uniform") not in ("uniform", "english"): raise ValueError("unigram_distance: to must be uniform or english")
    return round(sum(k / n * math.log2((k / n) / q) for k, q in zip(f, ref) if k), 6) if n else 0.0

def periodic_ioc(r, pos, c, p):
    """For each period k in params["periods"]: the mean index of coincidence of the k columns r[j::k] (normalised as
    `ioc`, random about 1). A periodic key of length k leaves each column monoalphabetic, so its period and multiples
    rise toward English (about 1.7-1.8); a flat profile rules periodic keys up to that length out."""
    out = {}
    for k in p["periods"]:
        k = int(k); cols = [r[j::k] for j in range(k)]
        vals = [ioc(col, None, c, {}) for col in cols if len(col) > 1]
        out[str(k)] = round(sum(vals) / len(vals), 6) if vals else 0.0
    return out

def repeated_ngrams(r, pos, c, p):
    """How many n-grams (params["n"], default 3) repeat one seen earlier in the region. Random runes give few; a
    periodic key over English plaintext gives more (the Kasiski signal). Test with --null K high --null-model uniform."""
    n = int(p.get("n", 3)); seen = set(); rep = 0
    for i in range(len(r) - n + 1):
        g = tuple(r[i:i + n])
        if g in seen: rep += 1
        else: seen.add(g)
    return rep

def repeat_spacings(r, pos, c, p):
    """Kasiski: for every pair of equal n-grams (params["n"], default 3), which factors 2..params["max"] (default 30)
    divide their distance; {factor: count}. A key length shows as a factor well above its neighbours."""
    n, mx = int(p.get("n", 3)), int(p.get("max", 30)); at = {}; out = {str(f): 0 for f in range(2, mx + 1)}
    for i in range(len(r) - n + 1): at.setdefault(tuple(r[i:i + n]), []).append(i)
    for idx in at.values():
        for a in range(len(idx)):
            for b in range(a + 1, len(idx)):
                d = idx[b] - idx[a]
                for f in range(2, mx + 1):
                    if d % f == 0: out[str(f)] += 1
    return out

def depth_ioc(r, pos, c, p):
    """Depth test between this region and another (params {"other": region, "max_offset": K, default 0}): the largest,
    over offsets 0..K, of the index of coincidence of (this[i] - other[i + offset]) mod 29. If both were enciphered
    with the same stretch of key, the key cancels and the differences carry plaintext structure (above 1); otherwise
    they look random (about 1). Test with --null K high --null-model uniform."""
    a, b = c.span(p["other"]); o = c.runes[a:b]; best = 0.0
    for d in range(int(p.get("max_offset", 0)) + 1):
        m = min(len(r), len(o) - d)
        if m > 1: best = max(best, ioc([(r[i] - o[i + d]) % N for i in range(m)], None, c, {}))
    return round(best, 6)

def adjacent_mi(r, pos, c, p):
    """Mutual information, in bits, of the pairs (r[i], r[i + lag]) (params {"lag": k, default 1, "offdiag": true by
    default: pairs of equal runes are dropped, so a doublet rule cannot count}). Under any fixed substitution
    (monoalphabetic, homophonic, a keyword alphabet: each cipher rune stands for one plaintext letter) the value is at
    least the plaintext's own, because the plaintext is a function of the ciphertext (about 0.8 bits for English runes
    at lag 1). Independent runes give only the small-sample bias, about 28^2 / (2 n ln 2) bits (0.09 at 13,000
    runes, 1.1 at 500), so compare with a null: --null K high."""
    lag, off = int(p.get("lag", 1)), p.get("offdiag", True)
    if lag < 1: raise ValueError("adjacent_mi: lag must be at least 1")
    J = [0] * (N * N); A = [0] * N; B = [0] * N; n = 0
    for i in range(len(r) - lag):
        x, y = r[i], r[i + lag]
        if off and x == y: continue
        J[x * N + y] += 1; A[x] += 1; B[y] += 1; n += 1
    if n == 0: return 0.0
    mi = sum(v * math.log2(v * n / (A[k // N] * B[k % N])) for k, v in enumerate(J) if v) / n
    return round(mi, 6)

def adjacent_mi_profile(r, pos, c, p):
    """adjacent_mi at each lag in params["lags"] (offdiag as there): {lag: bits}. A ciphertext autokey at lag L under
    any fixed alphabet shows as a peak of several tenths of a bit at L; independent runes sit at the small-sample bias at
    every lag (proposal #344)."""
    return {str(k): adjacent_mi(r, pos, c, {"lag": k, "offdiag": p.get("offdiag", True)}) for k in p["lags"]}

def lag_z(r, pos, c, p):
    """For each lag k in params["lags"]: how far the share of equal runes k apart is above 1/29, in standard
    deviations (z). A key that repeats every P runes lifts z at every multiple of P (to about +4 or more on a long
    section), so the largest z over well-chosen lags tests a whole family of periodic keys at once."""
    out = {}
    for k in p["lags"]:
        m = len(r) - k
        if m < 1: continue
        hits = sum(1 for i in range(m) if r[i] == r[i + k])
        out[str(k)] = round((hits - m / N) / math.sqrt(m * (1 / N) * (1 - 1 / N)), 6)
    return out

def entropy(r, pos, c, p):
    """Shannon entropy of the rune frequencies in bits (uniform: log2 29 = 4.858; English runes about 4.2). Ported from
    mavicmed/lphelper's statistics."""
    n = len(r); f = [0] * N
    for x in r: f[x] += 1
    return round(-sum(k / n * math.log2(k / n) for k in f if k), 6) if n else 0.0

STATS = {f.__name__: f for f in (ioc, doublets, lag_coincidences, frequencies, word_lengths, prime_sum, unigram_distance,
                                 periodic_ioc, repeated_ngrams, repeat_spacings, depth_ioc, adjacent_mi, entropy, adjacent_mi_profile, lag_z)}
