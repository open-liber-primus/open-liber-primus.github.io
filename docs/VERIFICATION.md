# How verification works

**Pinned inputs.** The transcription (`corpus/SOURCE.json`) and the English reference texts (`corpus/REFERENCE.json`)
are fetched by URL and refused unless their sha256 matches. The English model (`olp/data/english3.json`) holds only
rune-trigram counts derived from public-domain books; `tools/build_english.py` rebuilds it.

**Recipes are data.** A recipe is a list of steps from a fixed vocabulary (`olp/transforms.py`: atbash, shift,
vigenere, stream, difference, reverse; plus a `literal` rule for runes left unencrypted). Nothing a contributor submits is executed
as code. Adding an op is a library change, reviewed by a person and tested.

**Significance.** `score` is the mean log2-probability per rune under the trigram model. Its null distribution for
random runes of the same length is sampled with a fixed seed. A result's evidence is
`log10 p_adjusted = log10 P(Z >= z) + bits * log10 2`, where `bits` is what it costs to describe the recipe (every key
rune, every literal position, every parameter); a search pays `log2(size of the family)` plus its best member's
recipe bits, so a one-member family holding a long key is charged like that key. Significant means
`log10 p_adjusted <= -6`. The nine known solutions score between 10^-29 and 10^-473; a key forced to make English out of
300 unsolved runes scores 10^+271 (rejected).

**Supporting evidence: dictionary words at the word marks.** The Liber Primus keeps its word separators through
encryption, so whoever proposes a decryption cannot choose where its words begin and end. Only the word, clause,
paragraph, segment and chapter marks (`- . & $ §`) end a word; a line or page break without one falls inside a word
(on the solved pages every such break cuts one word, "pil/grim"; issue #26). For a solution the checker also counts
how many of these words are in a dictionary (`olp/data/english_words.json`) against what random runes would give
(`olp/words.py`), and shows the result to the person who reads it. It is not a requirement: Cicada's own spellings
(for example "widsom" on segment 1) and transcription errors can keep real plaintext out of any dictionary. All nine
known solutions pass it easily (between 10^-43 and beyond 10^-300). A solution is VERIFIED when it reproduces and
passes the English test above; a person then reads it before it counts.

**Searches.** Members of a family are numbered, so any member can be rebuilt. A search is replayed in full up to 5e7
rune-steps (about 25 s), otherwise on a sample seeded by the record's proof id (status SPOT-CHECKED). The claimed best
must reproduce, no replayed member may beat it, and the outcome (`dead_end` / `lead`) must match its significance.
A sampled search is a *claim*: the submitter knows the seed and could have run only the sampled members, so sampled
searches never count as coverage. Big spaces are split into shards instead.

**Brute force in shards.** A search record may cover only members `range: [lo, hi)` of a family. A shard is judged
as if it were the whole family (it pays `log2` of the full family size), so slicing a search cannot make a lead
easier. A task with `shard_size` defines the grid; `olp shard <task>` picks an open shard; coverage is the union of
fully replayed shards, so overlapping work is not counted twice and two identical shards are the same claim (same
proof id), which the pull-request guard rejects.

**Power: when does a dead end exclude something?** If the true key were in a search, its output would be the
plaintext and the search would report a lead whenever real plaintext of that length clears the bar. `olp/power.py`
tests that without knowing the plaintext: windows of the solved sections' plaintext (which the trigram model never saw)
are scored at the search's bit cost. Power >= 0.95: the dead end EXCLUDES the family on that region; otherwise it is
INCONCLUSIVE (section 10, 9 runes, can never exclude anything). EXCLUDED is narrow on purpose: it rules out keys of
exactly the family's form. The solved sections show why: the DIVINITY and FIRFUMFERENFE keys skip a few unencrypted F
runes, and without those skips the right key is not significant (a test pins this). So a plain-Vigenère dead end says
nothing about Vigenère with skips at unknown places, which is a much larger space. The assumption is explicit: plaintext that is not
English-like (another language, a second layer of encryption) would not be detected.

**Calibration.** The tests run search families on seeded random text and require zero leads, and compare the sampled
null with the normal tail where it can be sampled (`tests/test_olp.py`, class `Unknown`).

**Quick and full checks.** `olp check` replays everything. CI replays each added record in full when its pull request is
checked (with the base commit's code); on `main` and for the site, `--quick` re-derives every best member, outcome,
size and statistic without replaying every key, and a manual "full" run of the workflow replays all of it.

**Measurements.** The statistic is recomputed exactly. A shuffle null, if claimed, is recomputed with a seed derived
from the record, so the claimed p-value cannot steer its own check.

**Class tests: ruling out a whole class of ciphers.** A search tries every key of one family; a class test asks
whether any key of a class could have produced the text at all. The class is written like a search family (the
decryption steps, with variables), but each variable is drawn at random: a key of random length, a random mixed
alphabet, and so on. Each draw encrypts a window of English as long as the region (the solved pages' plaintext,
encrypted by running the decryption steps backwards), and one statistic is measured on it and on the real text. If
the real value lies beyond nearly every draw (p <= 0.01, add-one smoothed, from 99 to 1,000 draws), the class is
ruled out for that region, under two stated assumptions: the plaintext is English like the solved pages, and the
cipher is in the class exactly as written. The draws are seeded by the record's definition, so the claimed numbers
cannot choose their own simulation, and anyone replays the same draws (`olp/classtest.py`, records in
`records/classtests/`). **Calibration rule:** a class must not rule out the true cipher on a solved section. The
tests check this: Vigenère with keys up to 20 runes rules out segment 1 (which IS Vigenère) when the class forgets
that some F runes are skipped, and does not once the class includes that variant. A class written too narrowly rules
out too much; that is why the class's exact definition is part of every result.

**Reports: what was tried but cannot be replayed.** A report (`records/reports/`) records an experiment as its
author describes it: method, claimed outcome, result and source (who ran it, where it is published, at which commit).
The checker checks only its form and recomputes nothing, so a report has its own tier ("reported, not checked"). It
never counts as coverage, never closes a task, is never merged automatically and is never a solution. Reports keep
other people's work visible and credited, and they show what to port next. Once an op can express the experiment,
a search or measurement re-runs it, and that record is the evidence.

**Proof id.** sha256 of the record's verifiable fields in canonical JSON. Anyone can recompute it and re-run
`bin/olp check` locally; no server is involved.

**Limits, stated plainly.** Both tests are English models; a person reads every solution before it is called one.
A "lead" means "far from random under the English model", not "English": on an already-solved section a wrong shift of
the right method can be a weak lead (10^-8.6, against 10^-471 for the right key). The transcription itself may contain errors (e.g. "widsom" in segment 1);
a corrected transcription is a deliberate re-pin, recorded in `corpus/SOURCE.json`.

## A test that does not assume English

`olp/structure.py`: the G statistic of the output's rune frequencies against uniform, with a provable tail bound
(method of types: P(G >= g) <= C(n+28, 28) e^(-g/2)), paying the search's bits plus one bit. Every language has
uneven letter frequencies, and so does a text still under one substitution, so a hit is a STRUCTURE LEAD whatever
the language. New searches record the most structured member (`best_structure`, ties to the lowest index) and
`structure_outcome`; the checker replays both. A structure lead has its own tier, never closes a task, is never
merged automatically and is never a solution. Limits: a remaining polyalphabetic layer flattens frequencies; short
regions cannot reach significance (the bound is conservative); searches recorded before this test claim nothing
about it.

## Descriptive statistics

Measurements describe the ciphertext as it stands; /stats/ compares each across sections with what random runes
(central 95% of seeded samples of the same length) and English (windows of the solved plaintext) give. Statistics for
the questions a cryptanalyst asks first: `ioc`, `doublets`, `unigram_distance` (to uniform or English, in bits),
`periodic_ioc` (a periodic key lifts its period), `repeated_ngrams` and `repeat_spacings` (Kasiski), `lag_coincidences`,
`word_lengths`, `frequencies`, and `depth_ioc` between two sections (if both used the same stretch of key, the key
cancels in the difference). A claim that a value is unusual needs a null: shuffles of the region (default) or, for
statistics that shuffling leaves unchanged (frequencies), random runes: `--null K high --null-model uniform`.
`bin/olp show --blind` prints a candidate's score and hides its text unless it is significant.

