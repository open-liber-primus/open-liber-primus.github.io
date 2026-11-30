---
title: Repeating keys (Vigenère and relatives)
tags: vigenere, repeating key, polyalphabetic, periodic, interrupter
status: ruled out
summary: A key word used over and over. Ruled out on every unsolved section for keys of 1–60 runes, with or without the F rule of the solved pages, and by a general argument for any length.
ops: vigenere, progressive
keywords: vigen, repeating key, periodic
related: alberti-cipher, mixed-alphabets, number-streams
---
## What it is
Each rune is shifted by the next rune of a key word, which starts again when it runs out. Solved sections 1 and 5 use it (DIVINITY and FIRFUMFERENFE), section 1 skipping some F runes.

## What was tried
- Every key of 1–4 runes on every unsolved section, plus word lists of themed words: all failed [record:search-seg12-vigenere3] (one family per section; tried.txt lists them all).
- Class tests with random keys: ruled out for 1–20 runes with or without skipped F runes, and 21–60 runes without [kind:vigenere-1-20-plain] [kind:vigenere-1-20-f-skip] [kind:vigenere-21-60-plain].

[figure:kind:vigenere-1-20-f-skip]

## What follows
- No sign of a repeating key of any length up to 100 [fact:no-repeating-key].
- Keys of 1–60 runes, with or without the F rule, are ruled out on every unsolved section by the repeated-neighbours test [kind:repeating-key-doublets].
- More generally, any key that ignores the plaintext is ruled out on sections 7–15 together [analysis:independent-key].

[figure:fact:no-repeating-key]

[quote:murphy-no-period]

[figure:kind:repeating-key-doublets]

## Still open
- Long keys with the F rule are hidden from the period test [kind:vigenere-21-60-f-skip], but not from the repeated-neighbours test above.
- A key that changes depending on the text: see [topic:missing-repeats].
