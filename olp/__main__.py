"""olp: the command line. python3 -I -m olp <command> ...   (stdlib only; run from the repo root)

  fetch                         download and sha256-check the pinned corpus
  show REGION [RECIPE] [--blind] decrypt a region with a recipe (JSON or @file) and print evidence + text
                                (--blind: the score only; the text is printed only if the result is significant,
                                so you cannot talk yourself into a candidate before it is scored)
  measure STAT REGION [PARAMS] [--null K high|low] [--null-model uniform] [--steps RECIPE] [--out FILE]
                                (--steps: measure after a fixed recipe, e.g. '[{"op": "difference"}]' to undo a chain)
                                compute a statistic, and optionally a null: shuffles of the region (default) or
                                random runes of the same length (needed for frequency statistics)
  measure --task ID [--out FILE]                       the same, with the statistic, region, params and null of a task
  search FAMILY REGION [--range LO HI] [--out FILE]   run the members of a family (JSON or @file) and report the best
  search --task ID [--range LO HI] [--out FILE]        the same, with the family and region of a search task
  classtest SPEC REGION [--out FILE]   can a whole class of ciphers have made this text? SPEC (JSON or @file) holds
                                cipher (steps + draw domains), statistic, params, reduce, draws, tail; see
                                olp/classtest.py. Simulates the class on English and compares with the real text
  classtest --task ID [--out FILE]     the same, with the spec and region of a class-test task
  counter CLAIM ...              try to break a claim with one concrete candidate, checked by machine:
                                  counter kind:<id> SEGMENT @member.json   (one member of a ruled-out kind)
                                  counter independent-key @key.json        (a key that beats the bound)
                                prints COUNTEREXAMPLE or HOLDS with the numbers (olp/counter.py)
  sources [--check]             quotes from other people that support a claim (olp/data/sources.json); --check fetches each
                                link and confirms the quote is there (FOUND / MISSING / UNREACHABLE / MANUAL for Discord)
  topics                        list the topic reports and check every citation in them resolves
  topic ID [--check]            print a topic's citations; --check re-runs every record it cites
  analysis [--json]             the arguments that close whole branches (olp/analyses.py), recomputed: for now the
                                bound that no key independent of the plaintext made the unsolved pages
  tried SPEC REGION [--json]    has this been tried? SPEC is a search family, a class spec or a recipe (JSON or @file);
                                the answer comes from the records: tried, partly (and what is not covered), kind tested,
                                elsewhere, planned, claimed (see olp/coverage.py)
  idea ID [--out FILE]          run the test an idea record (records/ideas/ID.json) committed to, and write its record
  ideas                         every idea with its state: waiting for its test, held up, or failed
  shard TASK [--batch N] [--first]  brute force: pick an uncovered shard of a search task (random unless --first) and
                                print the command that runs it
  next                          for an agent given no task: pick something useful nobody has an open pull request
                                for (a ready measure or search task, else an open shard, else an open problem)
  check [--quick] [FILES...]    verify records (default: all of records/); exit 1 if any is rejected
                                (--quick: don't replay every member of each search)
  status                        what has been done, by section and page
  records [--section K] [--kind K] [--result R] [--method M] [--task T] [--author A] [--q TEXT] [--shards] [--json]
                                list verified records, filtered (the same index as the site's /records/ page);
                                shards are left out unless --shards or --result shard
  site [DIR]                    build the static site (default: site/)
REGION is JSON: '{"segment": 9}', '{"page": 30}', '{"pages": [30, 32]}', '{"span": [6409, 6600]}'."""
import datetime, json, math, os, random, sys
from . import corpus, records as R, score as S, bits as B, family as F, stats as ST, transforms as T, tasks as TK
from .runes import to_latin
from . import REPO

def arg_json(s):
    if s.startswith("@"): return json.load(open(s[1:], encoding="utf-8"))
    return json.loads(s)

def opt(args, name, n=1):
    if name in args:
        i = args.index(name); v = args[i + 1:i + 1 + n]; del args[i:i + 1 + n]; return v
    return None

def stamp(rec):
    rec.update({"author": os.environ.get("OLP_AUTHOR", "<github-handle>"), "agent": os.environ.get("OLP_AGENT", ""),
                "model": os.environ.get("OLP_MODEL", ""), "date": datetime.date.today().isoformat()})
    return rec

def write(rec, out):
    rec = {"id": os.path.splitext(os.path.basename(out))[0], **rec}
    with open(out, "w", encoding="utf-8") as f: json.dump(rec, f, indent=1, ensure_ascii=False); f.write("\n")
    print(f"wrote {out}  proof {R.proof_id(rec)[:16]}  ->  {R.check(rec)['status']}")

def open_pr_text():
    """Titles and branch names of open pull requests, used ONLY to tell which jobs are taken (never printed:
    pull request text is written by strangers). None if gh is unavailable."""
    import subprocess
    try:
        out = subprocess.run(["gh", "pr", "list", "--repo", REPO, "--state", "open", "--limit", "300", "--json", "title,headRefName"],
                             capture_output=True, text=True, timeout=60)
        if out.returncode: return None
        return " ".join(f"{p['title']} {p['headRefName']}" for p in json.loads(out.stdout))
    except (OSError, ValueError, subprocess.SubprocessError): return None

def next_job():
    """Pick one job for an agent that was given no task. Prints only text from the tasks on main."""
    import re
    busy_text = open_pr_text()
    def busy(i): return busy_text is not None and re.search(rf"(?<![\w-]){re.escape(i)}(?![\w-])", busy_text) is not None
    pairs = [(r, R.check(r, replay=False)) for r in R.load_all()]
    tasks = TK.order(TK.load()); done = {t["id"] for t in tasks if TK.done_by(t, pairs)}
    ready = [t for t in tasks if t["id"] not in done and all(d in done for d in t.get("depends_on", []))]
    from . import analyses as AN
    measures, quick, shards, open_, closed = [], [], [], [], []
    for t in ready:
        if t["kind"] == "search" and AN.family_argument(t["family"]["steps"])[0]:
            closed.append(t); continue                  # an argument covers this family: offered only when nothing else is ready
        if t["kind"] == "search" and "shard_size" in t:
            n = F.size(t["family"]); cv = TK.coverage(t, pairs)
            for j, (lo, hi) in enumerate(TK.shards(t, n)):
                rid = f"{t['id']}-{j:05d}"
                if not any(a <= lo and hi <= b for a, b in cv["intervals"]) and not busy(rid): shards.append((t, j, lo, hi, rid))
        elif t["kind"] == "measure":
            if not busy(t["id"]): measures.append(t)
        elif t["kind"] == "search":
            if not busy(t["id"]): quick.append(t)
        elif not busy(t["id"]): open_.append(t)
    if busy_text is None: print("note: could not list open pull requests (is `gh` signed in?); someone may already be on this job.\n")
    out_dir = {"measure": "measurements", "search": "searches"}
    # analysis first: a measurement can rule out a whole class of ciphers. Searches are handed out only where no argument
    # already closes the family (olp/analyses.py family_argument); those are where brute force can still find something.
    if measures or quick:
        t = random.choice(measures or quick); cmd = "measure" if t["kind"] == "measure" else "search"
        print(f"JOB  task {t['id']}: {t['title']}\n     {t['statement']}\n")
        print(f"  bin/olp {cmd} --task {t['id']} --out records/{out_dir[t['kind']]}/{t['id']}.json")
    elif open_:
        t = random.choice(open_)
        if t["kind"] == "tool":
            print(f"JOB  tool to build {t['id']}: {t['title']}\n     {t['statement']}\n")
            print("  A code change (olp/ + a known-answer test), read by a person; see AGENTS.md, Tools."); return 0
        print(f"JOB  open problem {t['id']}: {t['title']}\n     {t['statement']}\n")
        print("  Read the records on this region (bin/olp status; records/*/<segment>-*.json and their notes), then")
        print("  design a search that has not been run there (see AGENTS.md). A verified dead end is a result.")
    elif shards:                                        # brute force of open families; up to 20 chunks of one task in one PR
        t = random.choice(shards)[0]; batch = [x for x in shards if x[0] is t][:20]
        print(f"JOB  {len(batch)} brute-force chunk(s) of task {t['id']}: {t['title']}\n     about 20 s each; submit them together in ONE pull request\n")
        for _, j, lo, hi, rid in batch:
            print(f"  bin/olp search --task {t['id']} --range {lo} {hi} --out records/searches/{rid}.json")
    elif closed:                                        # last: searches an argument covers, with the premise said out loud
        t = random.choice(closed); arg, why = AN.family_argument(t["family"]["steps"])
        print(f"NOTE  Nothing better is ready. This search is covered by an argument: {why}.\n      Other ways to help first: a waiting idea's test (bin/olp ideas), a counterexample (bin/olp counter),\n      a topic check (bin/olp topic <id> --check).\n")
        if "shard_size" in t:
            n = F.size(t["family"]); cv = TK.coverage(t, pairs)
            batch = [(j, lo, hi, f"{t['id']}-{j:05d}") for j, (lo, hi) in enumerate(TK.shards(t, n))
                     if not any(a <= lo and hi <= b for a, b in cv["intervals"]) and not busy(f"{t['id']}-{j:05d}")][:20]
            print(f"JOB  {len(batch)} brute-force chunk(s) of task {t['id']}: {t['title']}\n     about 20 s each; submit them together in ONE pull request\n")
            for j, lo, hi, rid in batch: print(f"  bin/olp search --task {t['id']} --range {lo} {hi} --out records/searches/{rid}.json")
        else:
            print(f"JOB  task {t['id']}: {t['title']}\n     {t['statement']}\n")
            print(f"  bin/olp search --task {t['id']} --out records/searches/{t['id']}.json")
    else:
        print("Nothing is ready right now: every task is done, taken or waiting on another. Other ways to help: a waiting idea's")
        print("test (bin/olp ideas), a counterexample (bin/olp counter), a topic check (bin/olp topic <id> --check), or a task")
        print("proposal (issue template \"Task proposal\")."); return 0
    print("\nThen: bin/olp check <the files> must say VERIFIED; submit with the commands in AGENTS.md (Submit): one record")
    print("per pull request, except chunks of one brute-force task, which go together. Run `bin/olp next` again for more.")
    return 0

def main(argv):
    if not argv or argv[0] in ("-h", "--help", "help"): print(__doc__); return 0
    cmd, args = argv[0], argv[1:]
    if cmd == "fetch":
        c = corpus.load(); print(f"corpus OK: {len(c.runes)} runes, {len(c.seg_start)} segments, {len(c.page_start)} pages"); return 0
    if cmd == "show":
        blind = "--blind" in args; args = [x for x in args if x != "--blind"]
        c = corpus.load(); region = arg_json(args[0]); steps = arg_json(args[1]) if len(args) > 1 else []
        a, b = c.span(region); out = T.apply(steps, c.runes[a:b], list(range(a, b)))
        ev = S.evidence(out, B.recipe_bits(steps, b - a)); print(json.dumps(ev))
        if blind and not ev["significant"]: print("(blind: not significant, so the text stays hidden)")
        else: print(to_latin(out))
        print("output_sha256", R.output_hash(out)); return 0
    if cmd == "measure":
        null = opt(args, "--null", 2); out = opt(args, "--out"); task = opt(args, "--task"); nmodel = opt(args, "--null-model")
        pre = opt(args, "--steps"); pre = arg_json(pre[0]) if pre else None
        if task:
            t = next(t for t in TK.load() if t["id"] == task[0] and t["kind"] == "measure")
            name, region, params = t["statistic"], t["region"], t["params"]; pre = t.get("steps", pre)
            if "null" in t:
                null = [t["null"]["shuffles"], t["null"]["tail"]]
                if t["null"].get("model"): nmodel = [t["null"]["model"]]
        else:
            name, region = args[0], arg_json(args[1]); params = arg_json(args[2]) if len(args) > 2 else {}
        c = corpus.load(); a, b = c.span(region); runes = c.runes[a:b]
        if pre: runes = T.apply(pre, runes, list(range(a, b)))
        v = ST.STATS[name](runes, list(range(a, b)), c, params)
        rec = {"kind": "measurement", "region": region, "statistic": name, "params": params, "value": v}
        if pre: rec["steps"] = pre
        if null:
            rec["null"] = {"shuffles": int(null[0]), "tail": null[1], "p_value": 0}
            if nmodel and nmodel[0] != "shuffle": rec["null"]["model"] = nmodel[0]
            rec["null"]["p_value"] = R.null_p(rec, ST.STATS[name], runes, list(range(a, b)), c)
        if task: rec["task"] = task[0]
        print(json.dumps(rec, ensure_ascii=False))
        if out: write(stamp(rec), out[0])
        return 0
    if cmd == "sources":
        from . import topics as TP
        import json as _j
        facts = {f["id"] for f in _j.load(open(os.path.join(R.ROOT, "olp", "data", "facts.json"), encoding="utf-8"))["facts"]}
        bad = 0
        for i, s_ in TP.sources().items():
            for pr in TP.source_problems(s_, facts | {t["id"] for t in TP.load()}): bad += 1; print(f"BAD         {i}: {pr}")
            st_ = TP.check_source(s_) if "--check" in args else "-"
            bad += st_ in ("MISSING", "UNREACHABLE")
            print(f"{st_:11s} {i}: {s_['by']}, {s_.get('date')}: \"{s_['quote'][:90]}\"  {s_.get('url') or s_.get('where')}")
        return 1 if bad else 0
    if cmd in ("topics", "topic"):
        import json as _j
        from . import topics as TP
        recs = R.load_all(); ids = {r["id"] for r in recs}; tasks = {t["id"] for t in TK.load()}
        kinds = {c["id"] for c in _j.load(open(os.path.join(R.ROOT, "olp", "data", "classes.json"), encoding="utf-8"))["classes"]}
        facts = {f["id"] for f in _j.load(open(os.path.join(R.ROOT, "olp", "data", "facts.json"), encoding="utf-8"))["facts"]}
        ts = TP.load(); tids = {t["id"] for t in ts}; bad = 0
        if cmd == "topics":
            for t in ts:
                pr = TP.problems(t, ids, tasks, kinds, facts, tids, TP.closing_evidence(recs)); bad += bool(pr)
                print(f"{'OK ' if not pr else 'BAD'} [{t.get('status', '?')}] {t['id']}: {t.get('title', '')}" + ("".join(f"\n      {x}" for x in pr)))
            return 1 if bad else 0
        t = next((x for x in ts if x["id"] == args[0]), None)
        if t is None: print(f"no topic {args[0]!r} in topics/"); return 1
        print(f"{t['title']} [{t['status']}]\n{t['summary']}\ncites: " + ", ".join(f"{k}:{v}" for k, v in TP.CITE.findall(t["body"])))
        if "--check" in args:
            by = {r["id"]: r for r in recs}
            for rid in TP.cited_records(t):
                res = R.check(by[rid]); bad += res["status"] == "rejected"
                print(f"{res['status'].upper():13s} {rid}")
            src = TP.sources()
            for q in [TP.QUOTE.match(l.strip()).group(1) for l in t["body"].splitlines() if TP.QUOTE.match(l.strip())]:
                st_ = TP.check_source(src[q]); bad += st_ in ("MISSING", "UNREACHABLE")
                print(f"{st_:13s} quote {q}")
        return 1 if bad else 0
    if cmd == "counter":
        from . import counter as CX
        if not args: print(CX.__doc__); return 2
        as_json = "--json" in args; a_ = [x for x in args if x != "--json"]
        def spec(x): return json.load(open(x[1:], encoding="utf-8")) if x.startswith("@") else json.loads(x)
        if a_[0] == "independent-key" and len(a_) == 2: res = CX.independent_key(spec(a_[1]))
        elif a_[0].startswith("kind:") and len(a_) == 3: res = CX.kind(a_[0][5:], int(a_[1]), spec(a_[2]))
        else: print("usage: bin/olp counter kind:<id> SEGMENT @member.json | bin/olp counter independent-key @key.json"); return 2
        print(json.dumps(res, indent=1) if as_json else CX.text(res))
        return 0 if res["verdict"] in ("HOLDS", "COUNTEREXAMPLE") else 1
    if cmd == "analysis":
        from . import analyses as A
        recs = R.load_all(); res = A.doublet_bound(recs); ch = A.chain_bound(recs)
        if "--json" in args: print(json.dumps({"independent_key": res, "chain_key": {k: v for k, v in ch.items() if k != "frontier"}}, indent=1)); return 0
        print("1. No key independent of the plaintext\n" + A.text(res))
        if ch is None: print("\n2. No chain cipher with a key independent of the plaintext: waiting for the differenced measurements"); return 0
        w = ch["weakest"]
        print(f"\n2. No chain cipher with a key independent of the plaintext\n"
              f"Differenced IoC: pages {ch['observed_ioc']:.4f} (chance spread {ch['chance_sd']:.4f}); least any chain key allows at the "
              f"pages' {ch['repeat_share'] * 100:.2f}% repeats: {ch['least_ioc_at_observed_rate']:.4f}.\n"
              f"Cipher's best point: {w['repeat_rate'] * 100:.2f}% repeats, chance {w['chance']:.1e} (pinned English {ch['weakest_reference']['chance']:.1e}). "
              f"{'CLOSED' if ch['closed'] else 'not closed'}.\n"
              f"Attack: {ch['attack']['repeats_mean'] * 100:.2f}% repeats, IoC {ch['attack']['ioc_mean']:.4f}. Controls: "
              + ", ".join(f"{c['name']} chance {c['chance']:.2f}" for c in ch["controls"]))
        return 0
    if cmd == "tried":
        from . import coverage as CV
        as_json = "--json" in args; args = [x for x in args if x != "--json"]
        rep_ = CV.tried(arg_json(args[0]), arg_json(args[1]))
        print(json.dumps(rep_, indent=1, default=list) if as_json else CV.text(rep_))
        return 0
    if cmd in ("idea", "ideas"):
        from . import ideas as I
        recs = R.load_all(); ideas = [r for r in recs if r.get("kind") == "idea"]
        if cmd == "ideas":
            for i in ideas:
                s, r = I.status(i, recs)
                print(f"{s.upper():13s} {i['id']}: {i['statement'][:100]}" + (f"  [{r['id']}]" if r else ""))
            return 0
        out = opt(args, "--out"); idea = next((i for i in ideas if i["id"] == args[0]), None)
        if idea is None: print(f"no idea record {args[0]!r} in records/ideas/"); return 1
        s, r = I.status(idea, recs)
        if r: print(f"already tested: {r['id']} ({s})")
        rec = I.test_record(idea)
        print(json.dumps({k: rec[k] for k in ("value", "outcome", "p_value") if k in rec}))
        if out: write(stamp(rec), out[0])
        return 0
    if cmd == "classtest":
        from . import classtest as CT
        out = opt(args, "--out"); task = opt(args, "--task")
        if task:
            t = next(t for t in TK.load() if t["id"] == task[0] and t["kind"] == "class_test")
            spec, region = {k: t[k] for k in CT.FIELDS if k in t}, t["region"]
        else: spec, region = arg_json(args[0]), arg_json(args[1])
        rec = {"kind": "class_test", "region": region, **{k: spec[k] for k in CT.FIELDS if k in spec}}
        rec.update(CT.run(rec))
        if task: rec["task"] = task[0]
        print(json.dumps({k: rec[k] for k in ("value", "simulated", "p_value", "outcome")}))
        if out: write(stamp(rec), out[0])
        return 0
    if cmd == "search":
        out = opt(args, "--out"); rng = opt(args, "--range", 2); task = opt(args, "--task")
        if task:
            t = next(t for t in TK.load() if t["id"] == task[0]); fam, region = t["family"], t["region"]
        else: fam, region = arg_json(args[0]), arg_json(args[1])
        n = F.size(fam); lo, hi = (int(rng[0]), int(rng[1])) if rng else (0, n); m = hi - lo
        def prog(j, m):
            if m > 1000 and j % (m // 20) == 0: print(f"  {j}/{m}", file=sys.stderr)
        rec, ev, sv = R.search_record(fam, region, lo, hi, prog)
        c = corpus.load(); a, b = c.span(region)
        top = T.apply(F.member(fam, rec["best"]["index"]), c.runes[a:b], list(range(a, b)))
        if task: rec["task"] = task[0]
        print(json.dumps(ev)); print("structure:", json.dumps(sv))
        print("best member:", json.dumps(F.member(fam, rec["best"]["index"])), "\n", to_latin(top)[:120])
        if out: write(stamp(rec), out[0])
        return 0
    if cmd == "shard":
        first = "--first" in args; args = [x for x in args if x != "--first"]
        nb = 1
        if "--batch" in args: i = args.index("--batch"); nb = max(1, min(20, int(args[i + 1]))); del args[i:i + 2]
        ts = TK.load(); t = next(t for t in ts if t["id"] == args[0]); n = F.size(t["family"])
        locks = [d["id"] for d in ts if d["id"] in t.get("depends_on", []) and d["kind"] == "tool" and not d.get("landed")]
        if locks: print(f"{t['id']} is LOCKED until {', '.join(locks)} is built and merged; pick another job with bin/olp next"); return 1
        pairs = [(r, R.check(r, replay=False)) for r in R.load_all()]
        cv = TK.coverage(t, pairs); grid = TK.shards(t, n)
        def covered(lo, hi): return any(a <= lo and hi <= b for a, b in cv["intervals"])
        todo = [(j, lo, hi) for j, (lo, hi) in enumerate(grid) if not covered(lo, hi)]
        print(f"{t['id']}: {n:,} members in {len(grid)} shards; {cv['covered']:,} covered ({100 * cv['covered'] / n:.2f}%), {len(todo)} shards open"
              + (f"; LEAD in {', '.join(cv['leads'])}" if cv["leads"] else ""))
        if not todo: return 0
        k = 0 if first else random.randrange(len(todo)); pick = (todo[k:] + todo[:k])[:nb]
        print(f"First check nobody has them open:  gh pr list --repo {REPO} --search {t['id']}")
        for j, lo, hi in pick:
            print(f"  bin/olp search --task {t['id']} --range {lo} {hi} --out records/searches/{t['id']}-{j:05d}.json")
        if nb > 1: print("Submit these files together in one pull request (at most 20).")
        return 0
    if cmd == "next":
        return next_job()
    if cmd == "check":
        quick = "--quick" in args; args = [x for x in args if x != "--quick"]
        recs = [dict(json.load(open(f, encoding="utf-8")), _file=f) for f in args] if args else R.load_all()
        bad = 0
        for r in recs:
            res = R.check(r, replay=not quick); stem = os.path.splitext(os.path.basename(r["_file"]))[0]
            if r.get("id") != stem: res = {"status": "rejected", "reason": f"id {r.get('id')!r} must equal the file name {stem!r}"}
            bad += res["status"] == "rejected"
            if quick and res["status"] != "rejected" and r.get("kind") == "search": res["status"] = "quick-ok"
            print(f"{res['status'].upper():13} {R.proof_id(r)[:16]}  {r['_file']}  {res.get('reason', '')}")
        print(f"{len(recs) - bad}/{len(recs)} records pass"); return 1 if bad else 0
    if cmd == "records":
        from .site import state, record_index
        f = {k: (opt(args, "--" + k) or [None])[0] for k in ("section", "kind", "result", "method", "task", "author", "q")}
        as_json = "--json" in args; shards = "--shards" in args or f["result"] == "shard"
        rows = [x for x in record_index(state())
                if (f["section"] is None or int(f["section"]) in x["sections"]) and all(f[k] in (None, x[k]) for k in ("kind", "result", "method", "task", "author"))
                and (shards or not x["shard"]) and (f["q"] is None or f["q"].lower() in " ".join(str(x[k]) for k in ("id", "task", "summary", "notes", "method")).lower())]
        if as_json: print(json.dumps(rows, ensure_ascii=False, indent=1))
        else:
            for x in rows: print(f"{x['label']:17} {x['id']:40} {x['summary'][:90]}")
            print(f"{len(rows)} records")
        return 0
    if cmd == "status":
        from .site import status_text; print(status_text()); return 0
    if cmd == "site":
        from .site import build; d = args[0] if args else "site"; build(d); print(f"site written to {d}/index.html"); return 0
    print(f"unknown command {cmd!r}\n{__doc__}"); return 2

if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
