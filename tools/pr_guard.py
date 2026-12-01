"""CI guard for pull requests. Usage: python3 -I tools/pr_guard.py <base-sha> <pr-author>
- records are append-only: a PR may add records, never modify or delete one;
- every added record must name the PR author as its author (credit follows the PR, nothing else);
- an added record may not repeat the proof id of an existing record (the same claim twice);
- a PR that changes the library (olp/, tests/, corpus/, tools/, .github/) is flagged for human review: its
  record checks ran with the PR's own code, so they prove nothing until a person has read that code;
- size: an added record is at most 64 KB and no file in a PR may exceed 1 MB (the repository stays small; images
  and data belong in Discussions or external hosting, see docs/MAINTAINING.md)."""
import json, os, re, subprocess, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, ROOT)
from olp.records import proof_id
base, author = sys.argv[1], sys.argv[2]
PR = os.environ.get("PR_DIR", ".")        # the pull request checkout (this script runs from the trusted base)
diff = subprocess.run(["git", "-C", PR, "diff", "--name-status", f"{base}...HEAD"], capture_output=True, text=True, check=True).stdout
bad, added, lib = [], [], []
MAX_RECORD, MAX_FILE = 64 * 1024, 1024 * 1024
for line in diff.splitlines():
    st, path = line.split("\t")[0], line.split("\t")[-1]
    full = os.path.join(PR, path)
    if st != "D" and os.path.isfile(full) and os.path.getsize(full) > (MAX_RECORD if path.startswith("records/") else MAX_FILE):
        bad.append(f"{path}: {os.path.getsize(full):,} bytes is too large (records: 64 KB, other files: 1 MB)")
    if path.startswith("records/"):
        if st != "A": bad.append(f"{path}: records are append-only ({st})")
        elif not re.fullmatch(r"records/(solutions|searches|measurements|reports|classtests|ideas)/[A-Za-z0-9][A-Za-z0-9._-]*\.json", path):
            bad.append(f"{path}: record files are records/<kind>/<id>.json with letters, digits, '.', '_', '-' only")
        else: added.append(path)
    elif path.split("/")[0] in ("olp", "tests", "corpus", "tools", ".github", "bin") or path == "olp_cli.py": lib.append(path)
existing = {}
for d in ("solutions", "searches", "measurements", "reports", "classtests", "ideas"):
    dd = os.path.join(ROOT, "records", d)
    for f in (os.listdir(dd) if os.path.isdir(dd) else []):
        if f.endswith(".json") and f"records/{d}/{f}" not in added: existing[proof_id(json.load(open(os.path.join(dd, f), encoding="utf-8")))] = f"records/{d}/{f}"
for p in added:
    r = json.load(open(os.path.join(PR, p), encoding="utf-8"))
    if r.get("author") != author: bad.append(f"{p}: author is {r.get('author')!r}, but the pull request is by {author!r}")
    if proof_id(r) in existing: bad.append(f"{p}: same claim as {existing[proof_id(r)]} (proof id {proof_id(r)[:16]})")
for b in bad: print("GUARD FAIL", b)
if lib: print("NEEDS HUMAN REVIEW (library change):", ", ".join(lib))
print("added records:", " ".join(added) or "none")
open(os.environ.get("GITHUB_OUTPUT", os.devnull), "a").write(f"added={' '.join(os.path.join(PR, p) for p in added)}\nlibrary={'yes' if lib else ''}\n")
sys.exit(1 if bad else 0)
