---
title: Autokey and chain ciphers (the text keys itself)
tags: autokey, feedback, self-keying, chain, mixed alphabet
status: partly ruled out
summary: Each rune is keyed by an earlier rune of the plaintext or of the ciphertext. Plaintext autokey, ciphertext autokey and chain ciphers with a key that ignores the plaintext are ruled out; a feedback rule that changes the key only sometimes is open.
ops: autokey, difference
keywords: autokey, chain cipher
related: missing-repeats, mixed-alphabets
---
## What it is
Instead of a separate key, the message keys itself: each rune is shifted by the plain rune (plaintext autokey) or by the encrypted rune (ciphertext autokey) some places before it. A chain cipher adds a key as well: each cipher rune is the previous cipher rune plus the plain rune plus a key rune.

## What was tried
- Plaintext autokey with a one-rune start, by position or by prime value, on every unsolved section: failed [record:search-seg12-autokey1].
- Ciphertext autokey (undone by taking differences) with shifts and streams: failed [record:seg12-chain-streams].

## What follows
- Plaintext autokey looking back 1 to 20 runes, adding or subtracting, by index or by prime, leaves 2.4–5.4% repeated neighbours on English. Every unsolved section has far fewer: ruled out on all eight [kind:autokey-plain-doublets]. With secret alphabets around it, it is ruled out too [kind:autokey-mixed].

[figure:kind:autokey-plain-doublets]

- Ciphertext autokey repeats a rune exactly when the plain rune is ᚠ, 1.6% of English: ruled out on 7 of 8 sections [kind:ciphertext-autokey-doublets].
- A chain cipher can hide its repeats if the key uses the right letters, so repeated neighbours alone do not decide it [kind:chain-key-doublets]. Undoing the chain does: it leaves plaintext plus key. To repeat as rarely as these pages, the key must use letters that make that uneven, and it is as even as random text: no chain cipher with a key that ignores the plaintext, repeating or not, made sections 7–15 [analysis:chain-key].

[figure:analysis:chain-key]

- A repeating key would also show at its length after undoing the chain; none does up to 100 [fact:chain-flat]. One measurement task per section checks each alone [task:measure-seg12-differenced-periodic-ioc].

- Neighbouring runes do not predict each other [fact:no-neighbour-information].

## Still open
- Feedback rules that change the key only sometimes, for example when a repeat would appear: this fits the missing repeats by construction [topic:missing-repeats]. Testing it needs rule-aware decoding [task:tool-collision-skip-op].
- A chain whose key reacts to the text, or a chain inside secret alphabets: not covered by these tests.
