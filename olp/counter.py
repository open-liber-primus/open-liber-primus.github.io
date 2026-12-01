"""Counterexamples: attack a claim that closes a branch with one concrete candidate, checked by machine.

Two kinds of claim can be attacked this way (the other assumptions, olp/data/assumptions.json, need a person: open
an issue with the "Assumption challenge" template and replayable evidence).

  kind:<id> SEGMENT @member.json
      Claim: this kind of cipher did not make the section, because its simulated members never reach the section's
      value of the test statistic. A counterexample is ONE member of the kind, every variable given a value inside
      its domain ({"vars": {"name": value, ...}}), that does reach it on English of the section's length. It is run
      on WINDOWS windows spread over the solved pages' English, so it cannot be tuned to one passage, and must reach
      the real value on at least half of them. COUNTEREXAMPLE means that part of the kind survives: the kind is not
      ruled out as a whole.

  independent-key @key.json
      Claim (the bound on the Analyses page): a key that ignores the plaintext leaves at least as many repeated
      neighbours as the plaintext's rarest step between neighbours. A counterexample is a key rule that leaves fewer,
      on the solved pages' English, averaged over every starting point (a key that ignores the text cannot know where
      the text starts; a key used over and over is averaged over its whole period, so tuning it to this text gains nothing). Key rules: {"key": [numbers]} used over and over, or {"stream": name, "skip": k} from
      the library's streams.

Both print the numbers and a verdict (COUNTEREXAMPLE or HOLDS). A COUNTEREXAMPLE goes to an issue with the candidate
file and the command; a HOLDS is a failed attack, and saying so in a topic's discussion is useful too.
"""
import glob, json, os
from . import classtest as CT, corpus, power as P, records as R, stats as ST, transforms as T
from .runes import N

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WINDOWS = 20


def _kind(kind_id):
    for c in json.load(open(os.path.join(ROOT, "olp", "data", "classes.json"), encoding="utf-8"))["classes"]:
        if c["id"] == kind_id: return c
    raise ValueError(f"no kind {kind_id!r} in olp/data/classes.json")


def member_problems(cl, vals, n):
    """Reasons a member is not a member of the kind ([] if it is). n: the region's length (for keys of length "n")."""
    want = set(cl["cipher"]["vars"]); bad = []
    if set(vals) != want: return [f"give exactly the kind's variables {sorted(want)} (got {sorted(vals)})"]
    for name, d in cl["cipher"]["vars"].items():
        v = vals[name]
        if "range" in d:
            if not (isinstance(v, int) and d["range"][0] <= v <= d["range"][1]): bad.append(f"{name} must be an integer in {d['range']}")
        elif "values" in d:
            if v not in d["values"]: bad.append(f"{name} must be one of {d['values']}")
        elif "key" in d:
            k = d["key"]; L = k["length"]; alpha = set(k.get("alphabet", range(N)))
            ok_len = isinstance(v, list) and ((len(v) == n) if L == "n" else (L[0] <= len(v) <= L[1]) if isinstance(L, list) else len(v) == int(L))
            if not (ok_len and v and all(isinstance(x, int) and x in alpha for x in v)):
                bad.append(f"{name} must be a key of length {L} over {sorted(alpha) if 'alphabet' in k else '0..28'}")
        elif "permutation" in d:
            if not (isinstance(v, list) and sorted(v, key=str) == sorted(range(N), key=str) and all(isinstance(x, int) for x in v)): bad.append(f"{name} must be an ordering of 0..28")
    return bad


def _test(cl, region):
    """The class-test record of this kind on this region: it fixes the statistic's parameters and direction."""
    key = R.canon([cl["cipher"], cl["statistic"]])
    for f in sorted(glob.glob(os.path.join(ROOT, "records", "classtests", "*.json"))):
        r = json.load(open(f, encoding="utf-8"))
        if R.canon(r["region"]) == R.canon(region) and R.canon([r["cipher"], r["statistic"]]) == key: return r
    raise ValueError(f"no class test of kind {cl['id']!r} on {region}: nothing to attack there")


def kind(kind_id, segment, member):
    """Run one member of a kind on English windows of the section's length; compare with the real section."""
    cl = _kind(kind_id); c = corpus.load(); region = {"segment": int(segment)}; a, b = c.span(region); n = b - a
    vals = member.get("vars", {}); bad = member_problems(cl, vals, n)
    if bad: return {"claim": f"kind:{kind_id}", "region": region, "verdict": "NOT A MEMBER", "problems": bad}
    rec = _test(cl, region)
    f = ST.STATS[rec["statistic"]]; how = rec.get("reduce"); pos = list(range(a, b)); tail = rec["tail"]
    real = CT.reduce_value(f(c.runes[a:b], pos, c, rec["params"]), how)
    text = P.control_text(); L = len(text); steps = CT.fill(cl["cipher"]["steps"], vals); got = []
    for j in range(WINDOWS):
        o = j * L // WINDOWS; plain = [text[(o + i) % L] for i in range(n)]
        got.append(CT.reduce_value(f(CT.encipher(steps, plain, pos), pos, c, rec["params"]), how))
    reach = sum(1 for s in got if (s <= real if tail == "low" else s >= real))
    return {"claim": f"kind:{kind_id}", "region": region, "statistic": rec["statistic"], "record": rec["id"], "real": real,
            "member_on_english": {"min": min(got), "max": max(got), "mean": sum(got) / len(got)}, "windows": WINDOWS,
            "reach": reach, "verdict": "COUNTEREXAMPLE" if reach * 2 >= WINDOWS else "HOLDS"}


def _key_terms(spec, need):
    if "key" in spec:
        k = spec["key"]
        if not (isinstance(k, list) and 1 <= len(k) <= 100000 and all(isinstance(x, int) for x in k)): raise ValueError("key must be a list of 1..100000 integers")
        return [k[i % len(k)] % N for i in range(need)]
    if "stream" in spec:
        if spec["stream"] not in T.STREAMS: raise ValueError(f"unknown stream {spec['stream']!r}; known: {sorted(T.STREAMS)}")
        it = T.STREAMS[spec["stream"]](); skip = int(spec.get("skip", 0))
        if not 0 <= skip <= 100000: raise ValueError("skip must be 0..100000")
        for _ in range(skip): next(it)
        return [next(it) % N for _ in range(need)]
    raise ValueError('give {"key": [numbers]} or {"stream": name, "skip": k}')


def independent_key(spec):
    """Average share of repeated neighbours the key leaves on the solved pages' English, over every starting point,
    against the least the bound allows (the rarest step between neighbouring plaintext runes).

    Over every starting point the average is exactly sum_d P(plain step d) * Q(key step -d), with Q the key's own step
    frequencies, so it is computed that way: a key used over and over is averaged over its whole period (a key built
    for this one text gains nothing); a library stream over its first 20,000 steps."""
    text = P.control_text(); n = len(text); pairs = n - 1
    steps = [0] * N
    for i in range(1, n): steps[(text[i] - text[i - 1]) % N] += 1
    rarest = min(steps) / pairs
    if "key" in spec:
        k = _key_terms(spec, len(spec["key"])); L = len(k)
        ks = [(k[(i + 1) % L] - k[i]) % N for i in range(L)]                  # steps round the whole period
    else:
        k = _key_terms(spec, 20001); ks = [(k[i + 1] - k[i]) % N for i in range(20000)]
    Q = [0] * N
    for s in ks: Q[s] += 1
    rate = sum(steps[d] / pairs * Q[(-d) % N] / len(ks) for d in range(N))
    return {"claim": "independent-key", "key": spec, "averaged_over": "the key's whole period" if "key" in spec else "20,000 steps of the stream",
            "rate": rate, "least_allowed": rarest, "verdict": "COUNTEREXAMPLE" if rate < rarest - 1e-12 else "HOLDS"}


def text(res):
    if res["verdict"] == "NOT A MEMBER":
        return "NOT A MEMBER of the kind:\n  " + "\n  ".join(res["problems"])
    if res["claim"] == "independent-key":
        return (f"{res['verdict']}: this key leaves {res['rate'] * 100:.2f}% repeated neighbours on the solved pages' English "
                f"(averaged over every starting point, {res['averaged_over']}); the bound says no key that ignores the plaintext can go below "
                f"{res['least_allowed'] * 100:.2f}% (the rarest step between neighbouring plaintext runes).")
    m = res["member_on_english"]
    return (f"{res['verdict']}: on section {res['region']['segment']} the real {res['statistic']} is {res['real']:.4g}; this member "
            f"gives {m['min']:.4g} to {m['max']:.4g} (mean {m['mean']:.4g}) on {res['windows']} windows of English, and reaches the "
            f"real value on {res['reach']} of them (a counterexample needs at least half).")
