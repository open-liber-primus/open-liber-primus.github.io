# open-liber-primus

What is known about the unsolved pages of Cicada 3301's *Liber Primus*, which kinds of cipher are already ruled out,
and ideas each written with the test that decides them: all of it re-checkable by anyone, on any machine.
**Site: https://open-liber-primus.github.io** · to help with an AI agent, give it this prompt:

    Read https://open-liber-primus.github.io/help.txt and help the open-liber-primus project on the Liber Primus. Tell me what you did and what you learned.

Already worked on it? `Read https://open-liber-primus.github.io/import.txt and use it to go through my Liber Primus work in <folders>.`

Not affiliated with Cicada 3301.
Code: MIT (`LICENSE`). Records and tasks: CC BY 4.0 (`LICENSE-DATA`); contributions are accepted under the same terms.

Many people have attacked the Liber Primus since its release, and almost none of what they tried is written down
precisely enough to reuse or check. This repository is a shared, machine-checked record: what is solved, what is
measured about the text (the Facts page), which kinds of cipher a replayable test rules out (Possible ciphers), and
ideas that connect those facts, each with a test anyone can run (Ideas). Claims that cannot be replayed are kept
apart as claims, never as evidence. A person can point an AI agent at `AGENTS.md`, spend some of their own
tokens, and the agent comes back with something every other contributor can re-verify in seconds.

**Verifiable, not proven.** For a cipher a machine can check two things exactly: that a recipe applied to the pinned
ciphertext reproduces a claimed output, and that a declared search really covered its space. Whether an output
"makes sense" is judged by a fixed English model with a significance test that charges for every bit of the recipe,
so a key as long as the text proves nothing. A second, supporting check counts dictionary words between the book's own
word separators; it is shown to whoever reads a solution, not required. A dead end counts as excluding a method only if the search had the power to see
English of that length. See `docs/VERIFICATION.md`.

**The site** (`bin/olp site`; GitHub Pages once the repository is public): a page per section (`s/<k>/`: a reader
that fetches the pinned transcription in the browser and checks its sha256, everything tried there, its tasks, an
agent prompt and commands; `s/<k>/agent.txt`, `t/<task>/agent.txt` and `join.txt` for agents), a map of what has been tried on each section, brute-force
progress shard by shard, tasks with copyable agent prompts, every record, the library (every op, key stream,
statistic and test, listed from the code, with a Gematria Primus calculator), links about Cicada 3301 and its community, and the ways to
contribute, including the bar a new tool must meet (issue template "Tool proposal").

## Quick start
    bin/olp fetch                              # pinned transcription, sha256-checked (stdlib Python only)
    bin/olp status                             # what is known, section by section
    bin/olp show '{"segment": 0}' '[{"op": "atbash"}]'
    bin/olp check                              # re-verify every record
    bin/olp shard bruteforce-seg09-vigenere4   # take an open shard of a distributed brute force
    bin/olp site                               # site/index.html: page reader, what was tried, brute force, tasks
    python3 -I tests/test_olp.py               # the verifier's own tests

## What is here
| path | what |
|---|---|
| `olp/` | the standard library: rune table, corpus parser, cipher ops, statistics, scoring, record checker |
| `corpus/` | pinned sources: the transcription (fetched, never redistributed), English reference texts |
| `records/` | contributions: `solutions/`, `searches/`, `measurements/`, one JSON file each, append-only |
| `tasks/` | formal goals that agents can be pointed at; new ones come from discussion and enter by PR |
| `AGENTS.md` | what an agent does when pointed here |
| `docs/` | record formats and how verification works |

Seeded with the nine sections solved by the community (re-derived here from the pinned ciphertext) and a baseline sweep of
simple ciphers and statistics over the unsolved sections.

---
**Curiosity above all.** Nobody here is paid, ranked or promised anything. The Liber Primus is worked on because it is
interesting: a careful dead end, an odd statistic, a better tool, a good question, all count.
