"""Verify routine record pull requests with main's code; label them, or merge them; send everything else to a person.
Usage: python3 -I tools/automerge.py [--mode report|label|merge] [PR numbers...]   (no numbers: every open pull request)
  report  (default) print what it would do, change nothing
  label   add `verified-routine` and a comment with the exact one-line merge command; a person merges
  merge   merge it (squash, pinned to the checked head commit)
Run it from a checkout of main: it uses main's code, tasks and records, and reads the pull request's files as data
(git show); nothing from the pull request is ever run.

A pull request qualifies only when ALL of these hold:
  - it is open, not a draft, and labelled neither `needs-person` nor `hold`;
  - every changed path is an ADDED regular file records/searches/, records/measurements/ or records/classtests/<id>.json
    (at most MAX_FILES of them, each at most 64 KB); nothing else is touched;
  - each record: id = file name, author = the pull request's author, a proof id seen nowhere on main or in the
    same pull request, and EITHER a `task` that exists on main and that the record matches (a measurement: the task's
    statistic, params and null; a search: the task's family and region, whole or exactly one shard of its grid)
    OR an `idea` on main whose committed test the record runs exactly (kind, region and definition);
  - a full replay with main's code says VERIFIED (not SPOT-CHECKED), and no search is a lead;
  - (merge mode) its author has had fewer than MAX_PER_DAY pull requests merged in the last 24 hours, or fewer than
    MAX_CHUNKS_PER_DAY when every record is one chunk of a brute-force task (a task with shard_size): those are
    the bulk of the work, each is replayed in full, and a task has hundreds of them.
Because a record must match a task written by a maintainer, a pull request controls almost nothing the checker
runs: the family, region, statistic and shard come from main; only the claimed best, score and outcome come from
the pull request, and those are recomputed. Otherwise: label `needs-person` and one comment saying why.
Solutions, leads, new tasks, library, tool and workflow changes always go to a person."""
import json, os, re, subprocess, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, ROOT)
from olp import records as R, tasks as TK, family as F

MAX_FILES = 20
MAX_PER_DAY = 40            # merges per author per 24 h before a person is asked (a flood of valid work is still fine)
MAX_CHUNKS_PER_DAY = 400    # the same, when every record in the pull request is one chunk of a brute-force task
MARK = "<!-- olp-verified "
PATH = re.compile(r"records/(searches|measurements|classtests)/([A-Za-z0-9][A-Za-z0-9._-]*)\.json")
IDEAS = {}                  # idea id -> idea record on main: a record that runs exactly an idea's test qualifies like a task's

def sh(*a, check=True):
    return subprocess.run(a, capture_output=True, text=True, check=check, cwd=ROOT).stdout

def gh_json(*a): return json.loads(sh("gh", *a))

def clean(x):
    """Pull request text (paths) shown back in a comment: no markdown, mentions or links can survive."""
    return re.sub(r"[^A-Za-z0-9._/-]", "?", str(x))[:120]

def matches(task, rec):
    if task["kind"] == "measure": return TK.satisfies(task, rec, "verified")
    if task["kind"] != "search" or rec.get("kind") != "search": return False
    if R.canon(task["region"]) != R.canon(rec.get("region")) or R.canon(task["family"]) != R.canon(rec.get("family")): return False
    if "range" not in rec: return True
    r = rec["range"]
    return isinstance(r, list) and all(type(x) is int for x in r) and tuple(r) in set(TK.shards(task, F.size(task["family"])))

def judge(pr, tasks, existing):
    """(ok, reasons) for one pull request. Reads its files as data only."""
    n, sha, author = pr["number"], pr["head"]["sha"], pr["user"]["login"]
    sh("git", "fetch", "--no-tags", "-q", "origin", f"+refs/pull/{n}/head:refs/olp/pr{n}")
    if sh("git", "rev-parse", f"refs/olp/pr{n}").strip() != sha: return False, ["the branch moved while it was being checked; the next run will look again"], True, MAX_PER_DAY
    base = sh("git", "merge-base", "HEAD", sha).strip()
    raw = sh("git", "diff", "--raw", "--no-renames", "-z", f"{base}..{sha}").split("\0")
    entries, reasons = [], []
    for i in range(0, len(raw) - 1, 2):
        meta, path = raw[i].split(), raw[i + 1]
        if not meta: continue
        new_mode, status = meta[1], meta[4]
        m = PATH.fullmatch(path)
        if status != "A" or new_mode != "100644" or not m:
            reasons.append(f"changes `{clean(path)}` ({clean(status)}): only new record files under records/searches or records/measurements are merged automatically")
        else: entries.append((path, m.group(2)))
    if not entries and not reasons: reasons.append("adds no records")
    if len(entries) > MAX_FILES: reasons.append(f"{len(entries)} records; at most {MAX_FILES} per pull request are merged automatically")
    if reasons: return False, reasons, False, MAX_PER_DAY
    seen = set(existing); by_id = {t["id"]: t for t in tasks}; chunks = True
    for path, stem in entries:
        if int(sh("git", "cat-file", "-s", f"{sha}:{path}")) > 64 * 1024: reasons.append(f"`{stem}` is larger than 64 KB"); continue
        try:
            rec = json.loads(sh("git", "show", f"{sha}:{path}"))
            reasons += record_reasons(rec, stem, author, seen, by_id); chunks = chunks and is_chunk(rec, by_id)
        except (ValueError, KeyError, TypeError, AttributeError) as e: reasons.append(f"`{stem}`: malformed ({type(e).__name__})")
    return not reasons, reasons, False, MAX_CHUNKS_PER_DAY if chunks else MAX_PER_DAY

def is_chunk(rec, by_id):
    """One chunk of a brute-force task: a search with a range, for a task that has shard_size (matches() has
    already checked that the range is exactly one shard of the task's grid)."""
    t = by_id.get(rec.get("task")) if isinstance(rec, dict) else None
    return bool(t and t["kind"] == "search" and t.get("shard_size") and rec.get("kind") == "search" and "range" in rec)

def record_reasons(rec, stem, author, seen, by_id):
    """Why one record cannot be merged automatically ([] if it can)."""
    reasons = []
    if not isinstance(rec, dict): return [f"`{stem}` is not a record"]
    if rec.get("id") != stem: reasons.append(f"`{stem}`: id differs from the file name")
    if rec.get("author") != author: reasons.append(f"`{stem}`: author must be the pull request's author")
    pid = R.proof_id(rec)
    if pid in seen: reasons.append(f"`{stem}`: the same claim is already on main or in this pull request (proof {pid[:16]})")
    seen.add(pid)
    idea = IDEAS.get(rec.get("idea"))
    if idea is not None:                      # the test an idea on main committed to: the record decides the idea
        from olp import ideas as I
        t_ = idea["test"]
        if rec.get("kind") != t_["kind"] or I.definition(rec["kind"], rec.get("region"), rec) != I.definition(t_["kind"], idea["region"], t_):
            return reasons + [f"`{stem}`: is not exactly the test of idea `{clean(idea['id'])}` (kind, region or definition differ)"]
    else:
        t = by_id.get(rec.get("task"))
        if t is None: return reasons + [f"`{stem}`: names no task or idea on main (free-form records are welcome; a person merges them)"]
        if not matches(t, rec): return reasons + [f"`{stem}`: does not match task `{t['id']}` (region, family/statistic, or shard grid)"]
    res = R.check(rec, replay=True)
    why = re.sub(r"[^A-Za-z0-9 .,:;=_/+-]", "?", str(res.get('reason', '')))[:200]
    if res["status"] != "verified": return reasons + [f"`{stem}`: {res['status'].upper()} {why}".strip()]
    if rec.get("kind") == "search" and rec.get("outcome") == "lead": reasons.append(f"`{stem}` is a LEAD: a person should look at it")
    if rec.get("kind") == "search" and rec.get("structure_outcome") == "lead": reasons.append(f"`{stem}` is a STRUCTURE LEAD (letter frequencies far from random, any language): a person should look at it")
    return reasons

def merged_today(repo, login):
    import datetime
    since = (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=1)).strftime("%Y-%m-%dT%H:%M:%SZ")
    q = f"repo:{repo} is:pr is:merged author:{login} merged:>={since}"
    return gh_json("api", "-X", "GET", "search/issues", "-f", f"q={q}")["total_count"]

_PERM = {}
def is_maintainer(repo, login):
    """A maintainer's own pull requests that are not routine get the label but no comment: the reason is in the checks,
    and a bot comment would only land in their notifications (a label does not notify)."""
    if login not in _PERM:
        try: _PERM[login] = gh_json("api", f"repos/{repo}/collaborators/{login}/permission").get("permission") in ("admin", "maintain")
        except (subprocess.CalledProcessError, ValueError): _PERM[login] = False
    return _PERM[login]

def verified_shas(repo, n):
    return {c["body"].split(MARK, 1)[1][:40] for c in gh_json("api", f"repos/{repo}/issues/{n}/comments?per_page=100")
            if c["body"].startswith(MARK)}

def main(argv):
    mode = argv[argv.index("--mode") + 1] if "--mode" in argv else "report"
    if mode not in ("report", "label", "merge"): print("mode must be report, label or merge"); return 2
    nums = {int(x) for x in argv if x.isdigit()}
    allrecs = R.load_all(); tasks = TK.load(); existing = {R.proof_id(r) for r in allrecs}
    IDEAS.update({r["id"]: r for r in allrecs if r.get("kind") == "idea"})
    repo = os.environ.get("GITHUB_REPOSITORY") or gh_json("repo", "view", "--json", "nameWithOwner")["nameWithOwner"]
    prs = gh_json("api", f"repos/{repo}/pulls?state=open&per_page=100")
    merged = 0
    for pr in prs:
        n, sha = pr["number"], pr["head"]["sha"]; labels = {l["name"] for l in pr["labels"]}
        if (nums and n not in nums) or pr.get("draft") or labels & {"needs-person", "hold"}: continue
        if mode == "label" and "verified-routine" in labels and sha in verified_shas(repo, n): continue   # this exact commit is done
        try: ok, reasons, retry, cap = judge(pr, tasks, existing)
        except (subprocess.CalledProcessError, OSError) as e:      # one bad pull request must not stop the sweep
            print(f"#{n}: skipped (could not read it)"); continue
        if ok and mode == "merge" and merged_today(repo, pr["user"]["login"]) >= cap:
            ok, reasons = False, [f"its author already had {cap} pull requests merged automatically in 24 hours"]
        if ok:
            print(f"#{n}: QUALIFIES")
            if mode == "label":
                sh("gh", "pr", "edit", str(n), "--add-label", "verified-routine")
                sh("gh", "pr", "comment", str(n), "--body", f"{MARK}{sha} -->\nChecked with main's code at commit `{sha[:12]}`: "
                   "only new records, each doing a task's job, all VERIFIED by a full replay, no lead. A maintainer can merge with\n\n"
                   f"    gh pr merge {n} --squash --match-head-commit {sha}\n\n(the command refuses if anything was pushed after this check)")
            elif mode == "merge":
                sh("gh", "pr", "merge", str(n), "--squash", "--match-head-commit", sha)
                merged += 1      # bring the merged records into this checkout, so a later PR repeating them is caught
                sh("git", "fetch", "-q", "origin", "main"); sh("git", "merge", "-q", "--ff-only", "origin/main")
                existing = {R.proof_id(r) for r in R.load_all()}
        elif retry: print(f"#{n}: skipped (the branch moved during the check)")
        else:
            print(f"#{n}: NEEDS A PERSON\n  " + "\n  ".join(reasons))
            if mode != "report":
                body = ("Not routine, so a maintainer will look. Why:\n" + "\n".join(f"- {r}" for r in reasons[:15])
                        + "\n\n(tools/automerge.py, checked with main's code. After a fix, a maintainer removes `needs-person` and "
                        "the next sweep looks again.)")
                if "verified-routine" in labels: sh("gh", "pr", "edit", str(n), "--remove-label", "verified-routine")
                sh("gh", "pr", "edit", str(n), "--add-label", "needs-person")
                if not is_maintainer(repo, pr["user"]["login"]): sh("gh", "pr", "comment", str(n), "--body", body)
    if merged and os.environ.get("GITHUB_ACTIONS"):
        sh("gh", "workflow", "run", "check.yml", "--ref", "main", "-f", "full=false")   # merges by the Actions token start no push run
    print(f"{merged} merged")
    return 0

if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
