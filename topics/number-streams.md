---
title: Keys from number sequences (primes, totients, Fibonacci)
tags: prime, totient, fibonacci, key stream, sequence
status: ruled out
summary: Keys taken from a sequence of numbers, like the primes minus one that solved section 16. Searched directly far into the sequences, and ruled out in general for any sequence that ignores the plaintext.
ops: stream, recurrence
keywords: prime, totient, sequence, stream
related: repeating-key, recurrence-keys
---
## What it is
The key is a fixed sequence of numbers taken mod 29: the primes, the primes minus one (the totient stream that solved section 16), Fibonacci, the natural numbers, and so on, possibly started some way in.

## What was tried
- The four main streams started anywhere in the first 200 terms, adding or subtracting, on every unsolved section: all failed [record:seg12-streams-200].
- Further: starts up to 16,000, with F skipped, page by page, and 16 more sequences, as tasks [task:bruteforce-seg12-streams-16000] [task:search-seg12-more-streams].

## What others found
Others ran these streams, and variants with interrupters, and also found nothing:

[quote:aldegonde-prime-offsets]

[quote:aldegonde-interrupters]

## What follows
- The prime and totient streams, started anywhere in the first 10,000 terms, with or without the F rule, are ruled out on every unsolved section by the repeated-neighbours test [kind:prime-streams-doublets].
- Any sequence at all, as long as it ignores the plaintext, is ruled out on sections 7–15 together [analysis:independent-key]. Searching more sequences cannot change that.

[figure:kind:prime-streams-doublets]

[figure:analysis:independent-key]

## Still open
- A sequence that is reset or skipped depending on the text: see [topic:missing-repeats].
