---
title: Keys from a two-term rule (linear recurrences)
tags: recurrence, fibonacci, lfsr, linear recurrence, period
status: ruled out
summary: Each key number is a fixed mix of the two before it, like Fibonacci. Ruled out on sections 9, 11 and 15 by a period test, on 7–15 together by the general bound; brute force runs on the rest.
ops: recurrence
keywords: recurrence, fibonacci, lagged
related: number-streams
---
## What it is
k(n+1) = a·k(n) + b·k(n−1) mod 29 for some a, b and a starting pair. Every such key repeats with a period dividing 840 or 812.

## What was tried
- Coincidences at every possible period, per section [record:measure-seg15-recurrence-periods].
- Brute force over all 707,281 keys where the period test is weak [task:bruteforce-seg07-recurrence2].

## What follows
- Ruled out on sections 9, 11 and 15 by a class test of the whole family [kind:recurrence2].
- Ruled out on sections 7–15 together as a key independent of the plaintext [analysis:independent-key].

[figure:kind:recurrence2]

## Still open
- Longer rules (three or more terms), with periods too long for the test [task:tool-lfg-op].
