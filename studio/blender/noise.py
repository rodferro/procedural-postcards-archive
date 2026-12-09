"""Small deterministic value noise in NumPy (no bpy), for heightfields and placement.

Integer lattice hashing on uint32 keeps results identical on every platform; inputs are kept small by construction
(coordinates are divided by feature scales before they reach the lattice)."""
import numpy as np

_M = np.uint32(0x9E3779B1)


def _hash(ix, iy, seed):
    with np.errstate(over="ignore"):
        h = (ix.astype(np.int64).astype(np.uint32) * np.uint32(0x8DA6B343)) ^ \
            (iy.astype(np.int64).astype(np.uint32) * np.uint32(0xD8163841)) ^ np.uint32(seed & 0xFFFFFFFF)
        h ^= h >> np.uint32(13)
        h *= _M
        h ^= h >> np.uint32(16)
        h *= np.uint32(0x85EBCA6B)
        h ^= h >> np.uint32(15)
    return h.astype(np.float64) / 4294967296.0


def value2(x, y, seed):
    x, y = np.asarray(x, np.float64), np.asarray(y, np.float64)
    ix, iy = np.floor(x), np.floor(y)
    fx, fy = x - ix, y - iy
    ux, uy = fx * fx * (3 - 2 * fx), fy * fy * (3 - 2 * fy)
    a, b = _hash(ix, iy, seed), _hash(ix + 1, iy, seed)
    c, d = _hash(ix, iy + 1, seed), _hash(ix + 1, iy + 1, seed)
    return (a + (b - a) * ux) + ((c + (d - c) * ux) - (a + (b - a) * ux)) * uy


def value1(x, seed):
    return value2(x, np.zeros_like(np.asarray(x, np.float64)) + 0.5, seed)


def fbm2(x, y, seed, octaves=5, lacunarity=2.03, gain=0.5):
    s, a, norm = 0.0, 0.5, 0.0
    for i in range(octaves):
        s = s + a * value2(x, y, seed + 1013 * i)
        norm += a
        x, y, a = x * lacunarity + 1.7, y * lacunarity + 9.2, a * gain
    return s / norm


def ridged2(x, y, seed, octaves=5, lacunarity=2.1, gain=0.48, sharpness=2.0):
    s, a, norm = 0.0, 0.55, 0.0
    for i in range(octaves):
        r = 1 - np.abs(value2(x, y, seed + 7919 * i) * 2 - 1)
        s = s + a * r ** sharpness
        norm += a
        x, y, a = x * lacunarity + 3.1, y * lacunarity + 5.7, a * gain
    return s / norm


def smoothstep(e0, e1, x):
    t = np.clip((np.asarray(x, np.float64) - e0) / (e1 - e0), 0, 1)
    return t * t * (3 - 2 * t)


# Blender's Noise Texture (Fac) at the detail levels Studio uses stays roughly within 0.3..0.7, so a threshold outside
# this range turns an effect off (or on everywhere) without any error. That silently disabled the 1A.1/1A.2 water
# streaks and the 1A.2 rim; explicit thresholds are now checked, legacy derived ones only warned about.
NOISE_FAC_RANGE = (0.3, 0.7)
WARNINGS = []


def check_threshold(value, name, strict=True):
    lo, hi = NOISE_FAC_RANGE
    if lo <= value <= hi:
        return value
    msg = f"{name} = {value:.3f} is outside the noise range {lo}..{hi}: the effect would be disabled or saturated"
    if strict:
        raise ValueError(msg)
    WARNINGS.append(msg)
    return value
