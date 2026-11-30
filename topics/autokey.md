---
title: Autokey (the text keys itself)
tags: autokey, feedback, self-keying, mixed alphabet
status: partly ruled out
summary: Each rune is keyed by an earlier rune of the plaintext or of the ciphertext. Plaintext autokey with secret alphabets is ruled out; ciphertext autokey is very unlikely; other feedback rules are open.
ops: autokey, difference
keywords: autokey
related: missing-repeats, mixed-alphabets
---
## What it is
Instead of a separate key, the message keys itself: each rune is shifted by the plain rune (plaintext autokey) or the encrypted rune (ciphertext autokey) some places before it.

## What was tried
- Plaintext autokey with a one-rune start, by position or by prime value, on every unsolved section: failed [record:search-seg12-autokey1].
- Ciphertext autokey (undone by taking differences) with shifts and streams: failed [record:seg12-chain-streams].

## What follows
- Plaintext autokey looking back 1–20 runes, inside secret alphabets, is ruled out on every unsolved section [kind:autokey-mixed].
- Ciphertext autokey under any fixed alphabet would make neighbouring runes predict each other; they don't, so it is very unlikely [fact:no-neighbour-information].

[figure:kind:autokey-mixed]

[figure:fact:no-neighbour-information]

## Still open
- Feedback rules that change the key only sometimes, for example when a repeat would appear: this fits the missing repeats [topic:missing-repeats].
