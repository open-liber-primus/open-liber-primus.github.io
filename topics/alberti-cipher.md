---
title: Alberti cipher (cipher disk)
tags: alberti, cipher disk, polyalphabetic, mixed alphabet, rotation
status: partly ruled out
summary: A disk of runes that turns against a fixed ring. With 29 positions, the fixed ring in rune order and a turning schedule that ignores the plaintext, it is ruled out on sections 7–15 together; a secret order on the fixed ring, 30- or 31-position disks, and disks turned by the text itself are open.
ops:
keywords: alberti, cipher disk
related: repeating-key, mixed-alphabets, missing-repeats
---
## What it is
Two rings: a fixed outer ring and an inner ring of runes in a secret order. Each letter is found on the outer ring and read off the inner ring, which is turned now and then. With 29 positions and the outer ring in rune order, turning the inner ring by k is the same as adding k and then applying a fixed letter swap: c = s(p + k).

## What was tried
- A disk that never turns is a shift, or an atbash then a shift for a mirrored disk: every one of them failed on every unsolved section [record:seg12-shift-family] (one record per section).
- A disk turned by a repeating schedule is a repeating key under a letter swap: ruled out for schedules of 1–20 runes on every unsolved section [kind:quagmire-1-20-plain] [kind:quagmire-1-20-f-skip].
- A rough version of a 31-position disk, approximated with 29 positions and turned by the marginalia sequences, is planned [task:search-pages54-69-marginalia-keys].

[figure:kind:quagmire-1-20-plain]

## What follows
- **Any 29-position disk with the outer ring in rune order, whose turning ignores the plaintext, is ruled out** on sections 7–15 taken together, whatever the schedule: it is of the form c = s(p + k), which cannot avoid repeated neighbours the way these pages do [analysis:independent-key] [fact:few-doublets].
- A disk held still for several runes in a row would show as runes repeating at short distances; the lag counts allow at most about 2 runes per position [record:unsolved-lags] (argument in that record's notes).

[figure:analysis:independent-key]

## Still open
- A secret order on the outer ring too: that is a letter swap before the key, not covered by the bound [topic:mixed-alphabets].
- Disks with 30 or 31 positions: not the mod-29 algebra above. Needs the disk op [task:tool-alberti-op].
- A disk turned by the text itself (for example after every vowel, or when a repeat would appear): the bound does not apply. See [topic:missing-repeats].
- The Discord solver's specific reading of the last pages needs their exact disk orders and rules, published, to be replayed [issue:299].
