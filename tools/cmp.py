"""Regression check, step 2: compare two recordings made by check.py.

Frames must match exactly. Soundtracks may differ by up to 2 LSB on a few hundred samples: float rounding inside
Chromium varies from run to run (the same build recorded twice differs that much). Anything larger is reported. A
season only one recording has (a new one, or one the reference build lacks) is listed, not counted. Exits 1 if
anything differs.

example: python3 cmp.py ref.json new.json
"""
import base64, json, sys
from array import array

a, b = (json.load(open(f)) for f in sys.argv[1:3])
bad = frames = 0
for k in sorted(a.keys() & b.keys()):
    if k.endswith(" audio"):
        x, y = array("h", base64.b64decode(a[k])), array("h", base64.b64decode(b[k]))
        d = [abs(p - q) for p, q in zip(x, y)]
        big = sum(v > 2 for v in d) + abs(len(x) - len(y))
        print(f"{k}: {len(x)} samples, max diff {max(d, default=0)}, {sum(0 < v <= 2 for v in d)} within 2 LSB, {big} larger")
        bad += big > 0
    else:
        frames += 1
        if a[k] != b[k]:
            print("frame differs:", k); bad += 1
only = {}
for k in a.keys() ^ b.keys():
    only.setdefault((sys.argv[1] if k in a else sys.argv[2], k.split()[0]), []).append(k)
for (f, season), ks in sorted(only.items()):
    print(f"{season}: only in {f} ({len(ks)} entries)")
print(f"{frames} frames compared, {bad} differences")
sys.exit(1 if bad else 0)
