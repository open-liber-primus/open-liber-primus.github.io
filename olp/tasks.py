"""Tasks: formal goals anyone (or any agent) can be pointed at. A task is data in tasks/<id>.json:
  id, title, kind ("solve" | "search" | "measure" | "tool"), region, statement (plain words), depends_on [task ids: needed first,
  the task waits for them], optional after [task ids: best done after, never blocks], optional fields [extra tags, e.g. "Visual"],
  proposed_by, and for search a fixed family, for measure a statistic + params (+ optional null {shuffles, tail}).
A task is DONE when a record passes `olp check` and matches it:
  solve   -> a VERIFIED solution on the same region
  search  -> every member of the family on that region is covered by fully replayed (VERIFIED) searches with the
             same family (canonical JSON), whole or in shards (`range`); or one of them is a lead.
             A search task may set `shard_size`: brute force split into chunks anyone can take (`olp shard`).
             Sampled (SPOT-CHECKED) searches are shown as claims and never count as coverage.
  measure -> a VERIFIED measurement on the same region, statistic and params (and the same null settings)
  tool    -> a new op, statistic, option or data file the library lacks. It is a code change, read by a person, so it is
             done when its "landed" field names the merged pull request (set in that pull request). The runs it unlocks
             are listed in its statement and become measure/search tasks once it lands.
New tasks come from discussion (Discord, issues) and enter by pull request, reviewed by a person."""
import hashlib, json, os
from .records import ROOT, canon, shard

def load():
    d = os.path.join(ROOT, "tasks"); out = []
    for f in sorted(os.listdir(d)):
        if f.endswith(".json"): out.append(json.load(open(os.path.join(d, f), encoding="utf-8")))
    return out

def satisfies(task, rec, status):
    if canon(task["region"]) != canon(rec.get("region")): return False
    if task["kind"] == "solve": return rec.get("kind") == "solution" and status == "verified"
    if task["kind"] == "search":   # one record that covers the whole family by itself; shards: see done_by
        return rec.get("kind") == "search" and status == "verified" and "range" not in rec and canon(task["family"]) == canon(rec.get("family"))
    if task["kind"] == "measure":
        if rec.get("kind") != "measurement" or status != "verified": return False
        if task["statistic"] != rec.get("statistic") or canon(task["params"]) != canon(rec.get("params")): return False
        if canon(task.get("steps")) != canon(rec.get("steps")): return False      # measured after the same recipe (or none)
        if "null" in task:
            n = rec.get("null") or {}
            return (n.get("shuffles") == task["null"]["shuffles"] and n.get("tail") == task["null"]["tail"]
                    and n.get("model", "shuffle") == task["null"].get("model", "shuffle"))
        return True
    return False

def family_id(fam, region):
    """The hash naming one brute-force space: a family on a region. Shards of it share this id."""
    return hashlib.sha256(canon({"family": fam, "region": region}).encode()).hexdigest()[:16]

def coverage(task, pairs):
    """For a search task: merged covered intervals, members covered, lead record ids, sampled (claimed) record ids.
    pairs = [(record, check result)]."""
    ivs, leads, claimed, by = [], [], [], []
    for r, res in pairs:
        if r.get("kind") != "search" or res["status"] == "rejected": continue
        if canon(r["region"]) != canon(task["region"]) or canon(r["family"]) != canon(task["family"]): continue
        if r["outcome"] == "lead": leads.append(r["id"])
        if res["status"] == "verified": ivs.append(shard(r)); by.append(r["id"])
        else: claimed.append(r["id"])
    merged = []
    for lo, hi in sorted(ivs):
        if merged and lo <= merged[-1][1]: merged[-1][1] = max(merged[-1][1], hi)
        else: merged.append([lo, hi])
    return {"intervals": merged, "covered": sum(hi - lo for lo, hi in merged), "leads": leads, "claimed": claimed, "records": by}

def shards(task, size):
    """The task's shard grid [(lo, hi)], from shard_size (one shard if absent)."""
    s = int(task.get("shard_size", size)); return [(lo, min(lo + s, size)) for lo in range(0, size, s)]

def done_by(task, pairs):
    if task["kind"] == "tool": return [task["landed"]] if task.get("landed") else []
    if task["kind"] == "search":
        from .family import size
        cv = coverage(task, pairs)
        if cv["leads"]: return cv["leads"]
        return cv["records"] if cv["covered"] == size(task["family"]) else []
    return [r["id"] for r, res in pairs if res["status"] != "rejected" and satisfies(task, r, res["status"])]

def order(tasks):
    """Topological order (dependencies first; ties by id). Raises on unknown ids or cycles."""
    ids = {t["id"]: t for t in tasks}; done, out, mark = set(), [], set()
    def visit(i, stack=()):
        if i in done: return
        if i in stack: raise ValueError(f"task cycle through {i}")
        if i not in ids: raise ValueError(f"unknown task {i}")
        for d in sorted(ids[i].get("depends_on", [])): visit(d, stack + (i,))
        done.add(i); out.append(ids[i])
    for i in sorted(ids): visit(i)
    return out
