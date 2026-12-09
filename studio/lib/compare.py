"""Review sheets for artistic studies: side-by-side builds at native 320x180 and 640x360 (nearest-neighbour
enlargement only), a diagnostic quantisation, and matching detail crops.

The diagnostic quantisation is the WebGL page's own treatment (13 levels per channel, 4x4 Bayer ordered dither) on
the display-referred PNG. It is a quick probe of pixel-art potential, not the Phase 1 finishing stage."""
import numpy as np
from PIL import Image
from .build import labelled
from .infra import BUILDS, STUDIO

BAYER = np.array([0, 8, 2, 10, 12, 4, 14, 6, 3, 11, 1, 9, 15, 7, 13, 5], float).reshape(4, 4)


def crop_boxes(scene="mountain-lake"):
    """Normalised detail-crop boxes (x0, y0, x1, y1 from the top-left), from the scene's finish.json."""
    import json
    return json.loads((STUDIO / f"scenes/{scene}/finish.json").read_text())["_review_crops"]


def diagnostic(im, levels=13):
    a = np.asarray(im.convert("RGB"), float) / 255
    h, w = a.shape[:2]
    # WebGL's dither grid is anchored at the bottom-left
    d = (BAYER[(h - 1 - np.arange(h))[:, None] % 4, np.arange(w)[None, :] % 4] + 0.5) / 16
    q = np.floor(a * levels + d[..., None]) / levels
    return Image.fromarray((q.clip(0, 1) * 255 + 0.5).astype(np.uint8))


def sources(builds, scene="mountain-lake"):
    ref = Image.open(STUDIO / f"scenes/{scene}/reference/webgl-320x180.png").convert("RGB")
    out = [("WebGL reference", {320: ref})]
    for name, label in builds:
        if ":" in name:   # "finish-ID:F3n-ss" (finished images) or "passes-ID:native" (raw passes, display sRGB)
            build, tag = name.split(":")
            if build.startswith("passes-"):
                from .finish import load
                d = BUILDS / scene / build / "passes"
                out.append((label, {320: Image.fromarray(load(d, "native-320")[0]), 640: Image.fromarray(load(d, "native-640")[0])}))
            else:
                f = BUILDS / scene / build / "final"
                out.append((label, {r: Image.open(f / f"{tag}-{r}.png").convert("RGB") for r in (320, 640)}))
            continue
        b = BUILDS / scene / name / "raw"
        out.append((label, {320: Image.open(b / "preview-320x180.png").convert("RGB"),
                            640: Image.open(b / "preview-640x360.png").convert("RGB")}))
    return out


def up(im, size):
    k = size[0] // im.width
    return im.resize((im.width * k, im.height * k), Image.NEAREST)


def sheet(builds, path, title, diag=True):
    """Rows: reference, then each build. Columns: 320 raw, 640 raw, 320 diagnostic, 640 diagnostic."""
    S = (1280, 720)
    panels = []
    for label, ims in sources(builds):
        for res in (320, 640):
            for d_ in ((False, True) if diag else (False,)):
                diag_ = d_
                if res not in ims or (diag_ and label == "WebGL reference"):
                    panels.append((Image.new("RGB", S, "#101820"), ""))
                    continue
                im = diagnostic(ims[res]) if diag_ and label != "WebGL reference" else ims[res]
                im = up(im, S)
                tag = f"{label}  {res}x{res * 9 // 16}" + ("  diagnostic quantisation" if diag_ and label != "WebGL reference" else "")
                panels.append((im, tag))
    labelled(panels, 4 if diag else 2, title, path)


def crops(builds, path, title, diag=True):
    rows = []
    for label, ims in sources(builds):
        for res, im in sorted(ims.items()):
            for d_ in ((False, True) if label != "WebGL reference" and diag else (False,)):
                src = diagnostic(im) if d_ else im
                rows.append((f"{label} {res}" + (" diag" if d_ else ""), src))
    panels = []
    boxes = crop_boxes()
    for rlabel, im in rows:
        for name, (x0, y0, x1, y1) in boxes.items():
            box = (round(x0 * im.width), round(y0 * im.height), round(x1 * im.width), round(y1 * im.height))
            c = im.crop(box)
            k = 4 if im.width == 320 else 2
            c = c.resize((c.width * k, c.height * k), Image.NEAREST)
            canvas = Image.new("RGB", (int(0.5 * 1280) + 8, int(0.68 * 720) + 8), "#101820")
            canvas.paste(c, (0, 0))
            panels.append((canvas, f"{rlabel}: {name}"))
    labelled(panels, len(boxes), title, path)
