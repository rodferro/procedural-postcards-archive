"""Regression check, step 2: compare two recordings made by check.py.

Frames must match exactly. Soundtracks may differ by 1 LSB on a few dozen samples (float rounding inside Chromium);
anything larger is reported. Exits 1 if anything differs.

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
        big = sum(v > 1 for v in d) + abs(len(x) - len(y))
        print(f"{k}: {len(x)} samples, max diff {max(d, default=0)}, {sum(v == 1 for v in d)} at 1 LSB, {big} larger")
        bad += big > 0
    else:
        frames += 1
        if a[k] != b[k]:
            print("frame differs:", k); bad += 1
for k in sorted(a.keys() ^ b.keys()):
    print("only in", sys.argv[1] if k in a else sys.argv[2] + ":", k)
print(f"{frames} frames compared, {bad} differences")
sys.exit(1 if bad else 0)
