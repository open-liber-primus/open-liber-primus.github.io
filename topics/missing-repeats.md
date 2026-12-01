---
title: The missing repeats (the main open lead)
tags: doublets, repeats, collision rule, lead, open question
status: open
summary: A rune is followed by itself only a fifth as often as chance. No key that ignores the plaintext can do that, so whatever made the pages reacts to the text. A rule that changes the key whenever a repeat would appear fits the numbers.
ops:
keywords: collision, doublet, retry
related: autokey, repeating-key, number-streams, alberti-cipher
---
## What is observed
86 repeated neighbours in 12,956 runes, against about 447 for random runes [fact:few-doublets]. Only the very next rune is affected [fact:neighbours-only]. The solved pages show the normal rate.

[figure:fact:few-doublets]

[figure:fact:neighbours-only]

Solvers have known this for years; the community wiki has said so since 2022, and recent work measures the same:

[quote:wiki-doublets]

[quote:aldegonde-doublets]

[quote:leo-doublets]

[quote:flarez-doublets]

## What follows
- No key that ignores the plaintext can produce this, on sections 7–15 together: a proof with numbers [analysis:independent-key].
- So the key, or the choice of rune, depends on the text: a feedback rule of some kind. Plain autokey does not fit [topic:autokey].

[figure:analysis:independent-key]

## The best-fitting idea
A collision rule: when the next rune would repeat the previous one, the encryptor moves the key on and encrypts again, most of the time (about 4 times in 5). It reproduces the rate and leaves everything else random-looking [issue:25].

The other text-dependent ciphers the library can express are ruled out: plaintext autokey [kind:autokey-plain-doublets], ciphertext autokey [kind:ciphertext-autokey-doublets] and chain ciphers with a key that ignores the plaintext [analysis:chain-key]. See [topic:autokey].

Under the rule, prime and totient key streams fit every unsolved section, both by the repeats [kind:streams-retry-doublets] and by the flat rune counts [kind:streams-retry-ioc].

[figure:kind:streams-retry-doublets]

Short repeating keys (4 to 13 runes) do not: retries shift their phase but keep their letters, so the counts stay uneven and they are ruled out on every section with or without the rule [kind:short-keys-retry-ioc]. (Simulation, not yet a record: under the rule the naturals leave their constant key step in the text after undoing a chain, and Fibonacci its 14-term cycle.) Rule-free searches cannot see this cipher at all: with the right key they score like random runes, because the key falls out of step at the first retry.

The rule-aware decoder now exists (`retry` on the `vigenere` and `stream` steps, [task:tool-collision-skip-op]). With the right key it recovers 99.8% of the runes. It unlocks searches of the streams under the rule, section by section [task:search-seg12-streams-retry].

## How to help
Run the stream searches under the rule once they unlock (chunks of about 20 s, `bin/olp next`). Or propose another rule that reacts to the text, fits the 86 repeats, and can be tested.
