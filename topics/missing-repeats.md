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
A collision rule: when the next rune would repeat the previous one, the encryptor moves the key on and encrypts again, most of the time (about 4 times in 5). It reproduces the rate and leaves everything else random-looking [issue:25]. Rule-free key searches cannot see such a cipher; it needs rule-aware decoding [task:tool-collision-skip-op], which unlocks tests of repeating keys and streams under the rule [task:search-seg12-streams-retry].

## How to help
Build the rule-aware decoder, or propose another text-dependent rule that fits 86 and is testable.
