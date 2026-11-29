"""Approve an idea from Discussions for the site and for agents: python3 -I tools/approve_idea.py <discussion number>

Fetches the discussion with gh (signed in as a maintainer), checks that it is in the category Ideas, cleans its text
(olp.site.clean_idea: no invisible or bidirectional characters, one line, links defanged, length capped) and writes
ideas/<number>.json. Read the printed text, then commit the file in a pull request: only reviewed, merged files reach
ideas.txt, which agents read. A later edit of the post changes nothing here; approve it again to take the new text."""
import json, os, subprocess, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from olp import REPO
from olp.site import clean_idea

def main(argv):
    if len(argv) != 1 or not argv[0].isdigit(): print(__doc__); return 2
    n = int(argv[0]); owner, name = REPO.split("/")
    q = ("query($o:String!,$r:String!,$n:Int!){repository(owner:$o,name:$r){discussion(number:$n){number title bodyText "
         "createdAt url category{slug} author{login}}}}")
    out = subprocess.run(["gh", "api", "graphql", "-F", f"o={owner}", "-F", f"r={name}", "-F", f"n={n}", "-f", f"query={q}"],
                         capture_output=True, text=True)
    if out.returncode: print(out.stderr.strip()); return 1
    d = json.loads(out.stdout)["data"]["repository"]["discussion"]
    if not d: print(f"no discussion #{n}"); return 1
    if d["category"]["slug"] != "ideas": print(f"#{n} is in {d['category']['slug']!r}, not ideas"); return 1
    me = subprocess.run(["gh", "api", "user", "--jq", ".login"], capture_output=True, text=True).stdout.strip()
    text = d["bodyText"]
    for a, b in (("Your idea", ""), ("Where in the book (optional)", " · Where: "), ("Anything else (optional)", " · More: "),
                 ("_No response_", ""), ("No response", "")):
        text = text.replace(a, b)
    rec = {"number": d["number"], "title": clean_idea(d["title"], 150), "by": (d.get("author") or {}).get("login", "ghost"),
           "date": d["createdAt"][:10], "approved_by": me, "text": clean_idea(text)}
    rec["text"] = clean_idea(rec["text"].replace("·  ·", "·").strip(" ·"))
    os.makedirs(os.path.join(ROOT, "ideas"), exist_ok=True)
    f = os.path.join(ROOT, "ideas", f"{n}.json")
    with open(f, "w", encoding="utf-8") as h: json.dump(rec, h, indent=1, ensure_ascii=False); h.write("\n")
    print(f"wrote ideas/{n}.json. READ IT before committing: this exact text is what agents will see.\n")
    print(f"  title: {rec['title']}\n  by:    {rec['by']} ({rec['date']})\n  text:  {rec['text']}\n")
    print(f"Then: git checkout -b idea-{n} && git add ideas/{n}.json && git commit -m 'Approve idea #{n}' && git push -u origin idea-{n} && gh pr create --fill")
    return 0

if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
