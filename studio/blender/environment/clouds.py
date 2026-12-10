"""Cloud layers as distant vertical cards: flat, two-tone, hard-edged, like the reference's cloud bands.

Each card carries a band (a wavy strip of sky) filled with fbm noise; density above a threshold is cloud. A second
noise lookup slightly higher decides the tone: where the density falls off above, the cloud top is lit, elsewhere it
is the shaded base. Cards are emissive (they don't need the sun), cast no shadows, and are seen in the lake.
Coordinates are in units of the card's height so the look doesn't depend on its distance."""
import bpy
from .. import util

LAYER_DEFAULTS = {
    "distance": 25000.0, "screen_y": [0.55, 1.15], "screen_x": [-0.15, 1.15], "base": 0.33,
    "band_low": 0.12, "band_high": [0.08, 0.22], "wobble": 0.12, "stretch": [2.2, 9.0], "threshold": 0.46,
    "edge": 0.025, "detail": 4.0, "roughness": 0.55, "lit": "#f4f8ff", "shade": "#c4d0e8", "top_offset": 0.35,
    "opacity": 0.92, "distortion": 0.0,
}


def build(layers, frame, rng, col, component):
    objs = []
    for i, lp in enumerate(layers):
        p = dict(LAYER_DEFAULTS); p.update(lp)
        D = p["distance"]
        fh = frame.kh * D                           # metres per screen height at this distance
        x0, x1 = (frame.x(s, D) for s in p["screen_x"])
        z0, z1 = (frame.z(s, D) for s in p["screen_y"])
        import numpy as np
        me = util.mesh_data(f"clouds{i}", np.array([[x0, 0, z0], [x1, 0, z0], [x1, 0, z1], [x0, 0, z1]]),
                            np.array([[0, 1, 2, 3]]))
        m, n = util.material(f"clouds{i}")
        tc = n.new("ShaderNodeTexCoord")
        # local coords in screen-height units, measured from the band's base
        sep = n.new("ShaderNodeSeparateXYZ", {0: tc.outputs["Object"]})
        u = util.anim_add(n, n.math("DIVIDE", sep.outputs["X"], fh), f"clouds{i}.x")   # drift (anim mode only)
        v = n.math("DIVIDE", n.math("SUBTRACT", sep.outputs["Z"], z0), fh)
        off = rng.uniform(-50, 50, 2)
        wob = n.new("ShaderNodeTexNoise", {"W": float(off[0]), "Scale": 3.1, "Detail": 3.0}, noise_dimensions="1D")
        n.put(n.math("ADD", u, float(off[1])), wob.inputs["W"])
        base = n.math("ADD", p["base"], n.math("MULTIPLY", n.math("SUBTRACT", wob.outputs["Fac"], 0.5), 2 * p["wobble"]))
        rel = n.math("SUBTRACT", v, base)
        lo = n.new("ShaderNodeMapRange", {"Value": rel, "From Min": -p["band_low"], "From Max": 0.0},
                   interpolation_type="SMOOTHSTEP").outputs[0]
        hi = n.new("ShaderNodeMapRange", {"Value": rel, "From Min": p["band_high"][0], "From Max": p["band_high"][1],
                                          "To Min": 1.0, "To Max": 0.0}, interpolation_type="SMOOTHSTEP").outputs[0]
        band = n.math("MULTIPLY", lo, hi)
        seed = rng.uniform(-200, 200, 3)

        def density(dv):
            vec = n.new("ShaderNodeCombineXYZ", {0: n.math("MULTIPLY", u, p["stretch"][0]),
                                                 1: n.math("MULTIPLY", n.math("ADD", v, dv), p["stretch"][1]), 2: 0.0})
            mp = n.new("ShaderNodeMapping", {"Vector": vec.outputs[0], "Location": tuple(seed)})
            nz = n.new("ShaderNodeTexNoise", {"Vector": mp.outputs[0], "Scale": 1.0, "Detail": p["detail"],
                                              "Roughness": p["roughness"], "Distortion": p["distortion"]},
                                  noise_dimensions="3D")
            return n.math("MULTIPLY", nz.outputs["Fac"], band)

        d = density(0.0)
        top = density(p["top_offset"] / p["stretch"][1])
        mask = n.new("ShaderNodeMapRange", {"Value": d, "From Min": p["threshold"], "From Max": p["threshold"] + p["edge"]},
                     clamp=True).outputs[0]
        lit = n.math("LESS_THAN", top, n.math("SUBTRACT", d, 0.02))
        color = n.mix_rgb(lit, util.rgba(p["shade"]), util.rgba(p["lit"]))
        em = n.new("ShaderNodeEmission", {"Color": color, "Strength": 1.0})
        tr = n.new("ShaderNodeBsdfTransparent")
        mix = n.new("ShaderNodeMixShader", {0: n.math("MULTIPLY", mask, p["opacity"]), 1: tr.outputs[0], 2: em.outputs[0]})
        out = n.new("ShaderNodeOutputMaterial")
        n.put(mix.outputs[0], out.inputs["Surface"])
        me.materials.append(m)
        o = util.obj(f"clouds{i}", me, col, component, "cloud", location=(0, D, 0))
        o.visible_shadow = False
        o.visible_diffuse = False
        objs.append(o)
    return objs
