"""Description length of a recipe in bits: what it costs to have chosen it. Every parameter is charged;
an op costs log2(#ops) to name. A key as long as the text costs about as much as the text, so it proves nothing."""
import math
from .runes import N
from .transforms import OPS, STREAMS

L29 = math.log2(N)
def _int(k): return 2 * math.log2(abs(int(k)) + 2)        # self-delimiting integer, ~2 log2 k bits

COST = {   # the charge of each op in words, shown on the site; keep it next to the code that computes it
    "atbash": "the op name only", "reverse": "the op name only",
    "shift": "+ log2 29 for k + 1 for the mode", "vigenere": "+ log2 29 per key rune + the key length + 1 for the mode",
    "stream": "+ which stream + the skip + 1 for the mode", "difference": "+ 1 for the mode",
    "literal": "+ log2 29 per literal rune, or log2(region length) per literal position",
    "recurrence": "+ 4 log2 29 for a, b and the two seeds + 1 for the mode",
    "progressive": "+ log2 29 per key rune + the key length + log2 29 for the step + 1 for the mode",
    "autokey": "+ log2 29 per primer rune + the primer length + 1 for the map + 1 for the mode",
    "affine": "+ log2 28 for a + log2 29 for b + 1 for the mode",
    "substitution": "+ log2(29!) for the alphabet + 1 for the mode",
    "retry": "+ 10 for q + 2n/29 + 10 for the hidden retry decisions (n the region length: a retry is possible about once in 29 runes, "
             "and the decoder picks among those paths)"}

def recipe_bits(steps, region_len):
    b = 0.0
    for s in steps:
        b += math.log2(len(OPS))
        op = s["op"]
        if op == "shift": b += L29 + 1                                     # k and mode
        elif op == "vigenere": b += _int(len(s["key"])) + len(s["key"]) * L29 + 1
        elif op == "stream": b += math.log2(len(STREAMS)) + _int(s.get("skip", 0)) + 1
        elif op == "difference": b += 1                                    # mode
        elif op == "recurrence": b += 4 * L29 + 1                               # a, b, s0, s1 and mode
        elif op == "progressive": b += _int(len(s["key"])) + len(s["key"]) * L29 + L29 + 1   # key, step, mode
        elif op == "autokey": b += _int(len(s["primer"])) + len(s["primer"]) * L29 + 2   # primer, map, mode
        elif op == "affine": b += math.log2(N - 1) + L29 + 1                    # a, b, mode
        elif op == "substitution": b += math.lgamma(N + 1) / math.log(2) + 1    # any of 29! alphabets, mode
        elif op not in ("atbash", "reverse"): raise ValueError(f"no bit cost for op {op!r}: add its charge here and in COST")
        if "retry" in s: b += 10 + 2 * region_len / N + 10                    # q, and every path the decoder could pick
        lit = s.get("literal") or {}
        if lit.get("positions") is not None: b += _int(len(lit["positions"])) + len(lit["positions"]) * math.log2(max(region_len, 2))
        if lit.get("runes"): b += _int(len(lit["runes"])) + len(lit["runes"]) * L29
    return b
