"""Ideas: a thought about the text, written down WITH the test that decides it, before the test is run.

An idea record (records/ideas/<id>.json) says what someone thinks, which verified records it builds on, and one
replayable test with a predicted outcome:
  {"kind": "idea", "region": ..., "statement": "plain words",
   "builds_on": ["record-id", ...],
   "test": {"kind": "class_test", "cipher": ..., "statistic": ..., "params": ..., "reduce"?, "draws": ..., "tail": ...}
        or {"kind": "measurement", "statistic": ..., "params": ...},
   "prediction": {"outcome": "excluded" | "not_excluded"}            (class test)
              or {"above": x} | {"below": x}                          (measurement with a single number)}
The test runs on the idea's region. Anyone can run it (bin/olp idea <id> --out ...); the resulting record names the
idea ("idea": id). The site then shows the idea as HELD UP or FAILED, from the records alone. A test record dated
before the idea is shown, but it does not count as a prediction.
"""
from . import classtest as CT, records as R, stats as ST, transforms as T

TEST_FIELDS = {"class_test": CT.FIELDS, "measurement": ("statistic", "params", "steps")}


def form(rec, known_ids):
    """Reasons an idea record is malformed ([] if fine). Checks form only; the test itself is a separate record."""
    bad = []
    if not isinstance(rec.get("statement"), str) or not rec["statement"].strip() or len(rec["statement"]) > R.MAX_TEXT:
        bad.append(f"statement must be plain text, 1-{R.MAX_TEXT} characters")
    b = rec.get("builds_on")
    if not isinstance(b, list) or not b: bad.append("builds_on must list at least one record id")
    else: bad += [f"builds_on names {x!r}, which is not a record" for x in b if x not in known_ids]
    t, p = rec.get("test"), rec.get("prediction")
    if not isinstance(t, dict) or t.get("kind") not in TEST_FIELDS: return bad + ["test.kind must be class_test or measurement"]
    if t.get("statistic") not in ST.STATS: bad.append(f"unknown statistic {t.get('statistic')!r}")
    if t["kind"] == "class_test":
        for s in t.get("cipher", {}).get("steps", []):
            if s.get("op") not in T.OPS: bad.append(f"unknown op {s.get('op')!r}")
        if not (isinstance(p, dict) and set(p) == {"outcome"} and p["outcome"] in ("excluded", "not_excluded")):
            bad.append('prediction must be {"outcome": "excluded"} or {"outcome": "not_excluded"}')
    elif not (isinstance(p, dict) and len(p) == 1 and next(iter(p)) in ("above", "below") and isinstance(next(iter(p.values())), (int, float))):
        bad.append('prediction must be {"above": number} or {"below": number}')
    extra = set(t) - {"kind"} - set(TEST_FIELDS.get(t["kind"], ()))
    if extra: bad.append(f"unknown test fields {sorted(extra)}")
    return bad


def definition(kind, region, x):
    """What makes two tests the same test: kind, region and the defining fields."""
    return R.canon({"kind": kind, "region": region, **{k: x.get(k) for k in TEST_FIELDS[kind]}})


def status(idea, records):
    """(state, record or None): waiting / held_up / failed / tested_before (a test dated before the idea)."""
    t = idea["test"]; want = definition(t["kind"], idea["region"], t)
    for r in records:
        if r.get("kind") != t["kind"] or definition(r["kind"], r["region"], r) != want: continue
        if t["kind"] == "class_test": ok = r["outcome"] == idea["prediction"]["outcome"]
        else:
            v = r["value"]
            if not isinstance(v, (int, float)): continue
            ok = v > idea["prediction"]["above"] if "above" in idea["prediction"] else v < idea["prediction"]["below"]
        if r.get("date", "") < idea.get("date", ""): return "tested_before", r
        return ("held_up" if ok else "failed"), r
    return "waiting", None


def test_record(idea):
    """The record of running an idea's test (without author fields)."""
    t = idea["test"]; rec = {"kind": t["kind"], "region": idea["region"], **{k: t[k] for k in TEST_FIELDS[t["kind"]] if k in t}}
    if t["kind"] == "class_test": rec.update(CT.run(rec))
    else:
        from . import corpus
        c = corpus.load(); a, b = c.span(idea["region"]); runes = c.runes[a:b]
        if t.get("steps"): runes = T.apply(t["steps"], runes, list(range(a, b)))
        rec["value"] = ST.STATS[t["statistic"]](runes, list(range(a, b)), c, t["params"])
    rec["idea"] = idea["id"]
    return rec
