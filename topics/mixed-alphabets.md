---
title: Secret alphabets (Quagmire, Gromark, keyed alphabets)
tags: mixed alphabet, quagmire, gromark, gronsfeld, keyed alphabet, substitution
status: partly ruled out
summary: The runes are swapped by a secret alphabet before or after a key is added. A swap after the key is covered by the general bound; typical swaps before a short repeating key or a digit key are ruled out; a swap chosen to defeat these tests is open.
ops: substitution, affine
keywords: quagmire, gromark, alphabet, affine
related: alberti-cipher, repeating-key, autokey
---
## What it is
A secret ordering of the 29 runes (a keyed alphabet) used before and/or after adding a key, as in the Quagmire and Gromark ciphers.

## What was tried
- All 812 affine swaps (multiply and add) on every unsolved section: planned as a task [task:search-seg12-affine].
- Five traditional block swaps (albam, achbi, akhas and variants) under the four number streams: planned [task:search-seg12-blockperm-streams].

## What follows
- A swap applied after an independent key changes nothing about repeated neighbours: covered by [analysis:independent-key].
- Typical secret alphabets around a repeating key of 1–20 runes are ruled out [kind:quagmire-1-20-plain] [kind:quagmire-1-20-f-skip]; so are digit keys (0–9) under a secret alphabet [kind:gromark-digits].

[figure:kind:quagmire-1-20-plain]

[figure:kind:gromark-digits]

## Still open
- A secret alphabet applied **before** the key, chosen so that one plaintext step becomes rare, together with a matching key: neither the class tests (random alphabets) nor the bound cover it.
