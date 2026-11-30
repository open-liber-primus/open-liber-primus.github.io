"""The fixed vocabulary of operations a recipe may use. A recipe is data: an ordered list of steps,
each a dict {"op": name, ...params}. Adding an operation is a code change reviewed by a person.

Every op maps (runes, positions) -> runes, where runes are indices 0..28 of the region and positions their
places in the whole book (so position-based rules mean the same thing whatever the region).
Key-consuming ops (vigenere, stream) obey a shared `literal` rule: a rune it selects is copied unchanged and
does not consume the key. literal = {"runes": ["ᚠ"]} (every such cipher rune) or {"positions": [book positions]}."""
import itertools
from .runes import N, INDEX, PRIMES

_PRIME_CACHE = [2]            # primes found so far: a key stream that starts 15,000 terms in costs no more than one at 0

def _primes():
    i = 0
    while True:
        if i == len(_PRIME_CACHE):
            n = _PRIME_CACHE[-1] + 1
            while any(n % q == 0 for q in itertools.takewhile(lambda q: q * q <= n, _PRIME_CACHE)): n += 1
            _PRIME_CACHE.append(n)
        yield _PRIME_CACHE[i]; i += 1

def _fib():
    a, b = 0, 1
    while True: yield a; a, b = b, a + b

def _naturals():
    n = 0
    while True: yield n; n += 1

def _phi(n):
    r, m, d = n, n, 2
    while d * d <= m:
        if m % d == 0:
            while m % d == 0: m //= d
            r -= r // d
        d += 1
    return r - r // m if m > 1 else r

def _is_prime(n): return n > 1 and all(n % d for d in range(2, int(n ** 0.5) + 1))

def _lucas():
    a, b = 2, 1
    while True: yield a; a, b = b, a + b

def _emirps():                                          # primes whose digit reversal is a different prime
    for p in _primes():
        q = int(str(p)[::-1])
        if q != p and _is_prime(q): yield p

def _nth_prime(i):                                      # 1-based: _nth_prime(1) = 2
    while len(_PRIME_CACHE) < i: next(itertools.islice(_primes(), len(_PRIME_CACHE), None))
    return _PRIME_CACHE[i - 1]

def _pi_digits():                                       # 3, 1, 4, 1, 5, ... (Gibbons' unbounded spigot)
    q, r, t, k, n, l = 1, 0, 1, 1, 3, 3
    while True:
        if 4 * q + r - t < n * t:
            yield n
            q, r, n = 10 * q, 10 * (r - n * t), (10 * (3 * q + r)) // t - 10 * n
        else:
            q, r, t, k, n, l = q * k, (2 * q + r) * l, t * l, k + 1, (q * (7 * k + 2) + r * l) // (t * l), l + 2

def _cached(gen):
    """Share one list of terms between all keys: a stream started 1,000 terms in costs no more than one at 0."""
    cache, src = [], gen()
    def g():
        i = 0
        while True:
            if i == len(cache): cache.append(next(src))
            yield cache[i]; i += 1
    return g

def _catalan():
    c, n = 1, 0
    while True: yield c; c = c * 2 * (2 * n + 1) // (n + 2); n += 1

def _gaps():
    it = _primes(); a = next(it)
    for b in it: yield b - a; a = b

STREAMS = {  # name -> generator of integers (reduced mod 29 when used)
    "primes": _primes,                                  # 2, 3, 5, 7, ...
    "totient_primes": lambda: (p - 1 for p in _primes()),   # phi(p) = p - 1 for the prime stream
    "fibonacci": _fib, "naturals": _naturals,
    "phi": _cached(lambda: (_phi(n) for n in itertools.count(1))),                 # 1, 1, 2, 2, 4, 2, 6, ...
    "lucas": _lucas,                                                      # 2, 1, 3, 4, 7, 11, ...
    "squares": lambda: (n * n for n in itertools.count()),                # 0, 1, 4, 9, ...
    "cubes": lambda: (n ** 3 for n in itertools.count()),                 # 0, 1, 8, 27, ...
    "triangular": lambda: (n * (n + 1) // 2 for n in itertools.count()),  # 0, 1, 3, 6, ...
    "pow2": lambda: (pow(2, n, N) for n in itertools.count()),            # 2^n (already mod 29)
    "pow3": lambda: (pow(3, n, N) for n in itertools.count()),            # 3^n (already mod 29)
    "prime_gaps": _cached(_gaps),                                                  # 1, 2, 2, 4, 2, 4, ...
    "emirps": _cached(_emirps),                                                    # 13, 17, 31, 37, 71, ...
    "phi_phi_primes": _cached(lambda: (_phi(p - 1) for p in _primes())),           # phi(phi(p)): 1, 1, 2, 2, 4, ...
    "primes_at_phi": _cached(lambda: (_nth_prime(_phi(n)) for n in itertools.count(1))),   # p_(phi(n)), p_1 = 2
    "p3301": _cached(lambda: (abs(3301 - p) for p in _primes())),                  # |3301 - p|: 3299, 3298, 3296, ...
    "pi_digits": _cached(_pi_digits),                                              # 3, 1, 4, 1, 5, 9, ...
    "catalan": _cached(_catalan),                                                  # 1, 1, 2, 5, 14, 42, ... (libergo)
    "lazy_caterer": lambda: (n * (n + 1) // 2 + 1 for n in itertools.count()),     # 1, 2, 4, 7, 11, ... (libergo)
    "cake": lambda: ((n ** 3 + 5 * n + 6) // 6 for n in itertools.count()),        # 1, 2, 4, 8, 15, 26, ... (libergo)
}

def _literal(rule, positions):
    rule = rule or {}
    runes = {INDEX[r] for r in rule.get("runes", [])}
    pos = set(rule.get("positions", []))
    return lambda i, x: x in runes or (bool(pos) and positions[i] in pos)

def _keyed(runes, positions, keygen, step):
    lit = _literal(step.get("literal"), positions)
    sign = -1 if step.get("mode", "sub") == "sub" else 1
    out, k = [], keygen()
    for i, x in enumerate(runes):
        if lit(i, x): out.append(x); continue
        out.append((x + sign * next(k)) % N)
    return out

def _cycle(key):
    def g():
        while True:
            yield from key
    return g

def op_atbash(runes, positions, step):
    """x -> 28 - x: read the rune table backwards (“invert the gematria”)."""
    return [N - 1 - x for x in runes]

def op_shift(runes, positions, step):
    """x -> x - k (mode sub, the default) or x + k (mode add), mod 29: a Caesar shift along the rune table."""
    k = int(step["k"]) % N
    return [(x - k if step.get("mode", "sub") == "sub" else x + k) % N for x in runes]

def op_vigenere(runes, positions, step):
    """A repeating key of rune indices, subtracted (or added) rune by rune; runes selected by `literal` are copied and
    do not use up a key rune."""
    key = [int(v) % N for v in step["key"]]
    if not key: raise ValueError("vigenere: empty key")
    return _keyed(runes, positions, _cycle(key), step)

def op_stream(runes, positions, step):
    """A key stream from a named number sequence (see STREAMS), mod 29, optionally starting `skip` terms in; obeys
    `literal` like vigenere."""
    name = step["name"]
    if name not in STREAMS: raise ValueError(f"unknown stream {name}")
    skip = int(step.get("skip", 0))
    def g():
        it = STREAMS[name]()
        for _ in range(skip): next(it)
        for v in it: yield v % N
    return _keyed(runes, positions, g, step)

def op_difference(runes, positions, step):
    """d_0 = c_0 and d_i = c_i - c_(i-1) (mode sub, the default) or c_i + c_(i-1) (mode add), mod 29, from the
    runes as they reach this step. First in a recipe it turns a chain cipher c_i = c_(i-1) + p_i + k_i into the
    plain additive cipher d_i = p_i + k_i, so every other op and family can test chain ciphers; alone it inverts a
    ciphertext autokey c_i = p_i + c_(i-1)."""
    sign = -1 if step.get("mode", "sub") == "sub" else 1
    return [x if i == 0 else (x + sign * runes[i - 1]) % N for i, x in enumerate(runes)]

def op_reverse(runes, positions, step):
    """Read the region backwards."""
    return runes[::-1]

def op_recurrence(runes, positions, step):
    """A key stream from the linear recurrence k_0 = s0, k_1 = s1, k_(n+1) = a*k_n + b*k_(n-1) (mod 29); obeys
    `literal` like vigenere. a = b = 1, s0 = 0, s1 = 1 is the `fibonacci` stream. With b = 0 it is first order and
    repeats within 29 terms; any such stream repeats within 29^2 - 1 = 840 terms, too long for periodic IoC to see."""
    a, b, s0, s1 = (int(step[x]) % N for x in ("a", "b", "s0", "s1"))
    def g():
        x, y = s0, s1
        while True:
            yield x; x, y = y, (a * y + b * x) % N
    return _keyed(runes, positions, g, step)

def op_progressive(runes, positions, step):
    """A repeating key that moves on by `step` each time it comes round: the j-th key rune used is
    key[j mod L] + step * floor(j / L) (mod 29), L the key length; obeys `literal` like vigenere (a copied rune uses no
    key rune). step 0 is vigenere. Not periodic with period L (it repeats only after 29 L runes when step is not 0),
    so a flat periodic IoC does not rule it out: the "canon per tonos" reading of issue #318."""
    key = [int(v) % N for v in step["key"]]; s = int(step["step"]) % N
    if not key: raise ValueError("progressive: empty key")
    L = len(key)
    def g():
        j = 0
        while True:
            yield (key[j % L] + s * (j // L)) % N; j += 1
    return _keyed(runes, positions, g, step)

def op_autokey(runes, positions, step):
    """Undo a plaintext autokey: the first L runes are keyed by the primer (L its length), every later rune by the
    plaintext L places back, p_i = c_i - f(p_(i-L)) (mode sub, the default) or c_i + f(p_(i-L)) (mode add), mod 29.
    f is the rune index (map "index", the default) or its Gematria prime mod 29 (map "prime"). The ciphertext
    autokey is `difference`; this is the other kind, where the key comes from the plaintext."""
    primer = [int(v) % N for v in step["primer"]]; L = len(primer)
    if not L: raise ValueError("autokey: empty primer")
    m = step.get("map", "index")
    if m not in ("index", "prime"): raise ValueError("autokey: map must be index or prime")
    sign = -1 if step.get("mode", "sub") == "sub" else 1; out = []
    for i, x in enumerate(runes):
        k = primer[i] if i < L else (out[i - L] if m == "index" else PRIMES[out[i - L]] % N)
        out.append((x + sign * k) % N)
    return out

def op_affine(runes, positions, step):
    """x -> a*x + b mod 29 (mode add), or its inverse p = a^-1 (c - b) (mode sub, the default). 29 is prime, so
    every a in 1..28 is invertible and the 812 (a, b) of one mode are every affine map."""
    a, b = int(step["a"]) % N, int(step["b"]) % N
    if a == 0: raise ValueError("affine: a must not be 0 mod 29")
    if step.get("mode", "sub") == "add": return [(a * x + b) % N for x in runes]
    ai = pow(a, N - 2, N)
    return [(ai * (x - b)) % N for x in runes]

def op_substitution(runes, positions, step):
    """A general monoalphabetic map: mode add sends x to alphabet[x], mode sub (the default) inverts it. alphabet is a
    permutation of 0..28: a keyed alphabet, or a block permutation such as albam, achbi or akhas (ported from
    cmbsolver/cmbsolverwp and ekardnam/LPDecrypter, our own code)."""
    al = [int(v) for v in step["alphabet"]]
    if sorted(al) != list(range(N)): raise ValueError("substitution: alphabet must be a permutation of 0..28")
    if step.get("mode", "sub") == "add": return [al[x] for x in runes]
    inv = [0] * N
    for i, v in enumerate(al): inv[v] = i
    return [inv[x] for x in runes]

OPS = {"atbash": op_atbash, "shift": op_shift, "vigenere": op_vigenere, "stream": op_stream, "reverse": op_reverse,
       "difference": op_difference, "recurrence": op_recurrence, "progressive": op_progressive, "autokey": op_autokey,
       "affine": op_affine, "substitution": op_substitution}
PARAMS = {"atbash": set(), "shift": {"k", "mode"}, "vigenere": {"key", "mode", "literal"},
          "stream": {"name", "skip", "mode", "literal"}, "reverse": set(), "difference": {"mode"}, "recurrence": {"a", "b", "s0", "s1", "mode", "literal"}, "progressive": {"key", "step", "mode", "literal"}, "autokey": {"primer", "map", "mode"}, "affine": {"a", "b", "mode"}, "substitution": {"alphabet", "mode"}}

_FLIP = {"shift", "vigenere", "stream", "recurrence", "progressive", "affine", "substitution"}   # inverse: the other mode

def invert(step, runes, positions):
    """The inverse of one step: encrypts what the step decrypts (used to simulate a cipher on known English).
    Keyed ops, shift, affine and substitution swap mode sub/add; atbash and reverse undo themselves; difference and
    autokey are rebuilt rune by rune."""
    op = step["op"]
    if op in ("atbash", "reverse"): return OPS[op](runes, positions, step)
    if op in _FLIP: return OPS[op](runes, positions, {**step, "mode": "add" if step.get("mode", "sub") == "sub" else "sub"})
    sign = 1 if step.get("mode", "sub") == "sub" else -1
    if op == "difference":                        # d_i = c_i - c_(i-1)  =>  c_i = d_i + c_(i-1)
        out = []
        for i, x in enumerate(runes): out.append(x if i == 0 else (x + sign * out[i - 1]) % N)
        return out
    if op == "autokey":                           # p_i = c_i - f(p_(i-L))  =>  c_i = p_i + f(p_(i-L))
        primer = [int(v) % N for v in step["primer"]]; L = len(primer); m = step.get("map", "index"); out = []
        for i, x in enumerate(runes):
            k = primer[i] if i < L else (runes[i - L] if m == "index" else PRIMES[runes[i - L]] % N)
            out.append((x + sign * k) % N)
        return out
    raise ValueError(f"no inverse for op {op!r}")

def apply(steps, runes, positions):
    for s in steps:
        op = s.get("op")
        if op not in OPS: raise ValueError(f"unknown op {op!r}")
        extra = set(s) - {"op"} - PARAMS[op]
        if extra: raise ValueError(f"{op}: unknown parameters {sorted(extra)}")
        runes = OPS[op](runes, positions, s)
    return runes
