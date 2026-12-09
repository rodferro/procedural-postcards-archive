"""Stylised (banded) shading: a light value in 0..1 goes through a constant colour ramp of authored tones.

Milestone 1A.2 study. Where the light value comes from is the experiment:
- "authored" (Cycles): an explicit art light, independent of the sun lamp. Terrain uses the `light` attribute the
  terrain generator bakes from a smoothed heightfield (shape abstraction at a chosen scale, plus cast shadow); trees
  and canopies use their geometry normals. The surface is emissive, so the lake reflects the stylised colours.
- "eevee": EEVEE's real lighting (sun lamp and shadows, world fill) read back with Shader to RGB.
Palettes are display-sRGB hex lists from dark to light; `stops` are the ramp positions where each tone starts."""
import math
from .. import util

AOVS = False   # set by the `passes` mode: add custom AOV outputs (kept out of preview builds and their signatures)


def art_vector(light):
    az, el = light
    return util.sun_vector(az, el)


def tones(n, value, palette, stops):
    """Constant ramp: palette[i] from stops[i] on (stops[0] is 0)."""
    return n.ramp(value, [(s, util.rgba(c)) for s, c in zip(stops, palette)], interpolation="CONSTANT")


def emit(n, color):
    return n.new("ShaderNodeEmission", {"Color": color, "Strength": 1.0}).outputs[0]


def normal_light(n, light, mode, normal=None, eevee_scale=4.0):
    """0..1 light value from a surface normal: dot(N, L) * .5 + .5 ("authored") or EEVEE's diffuse lighting."""
    if mode == "eevee":
        d = n.new("ShaderNodeBsdfDiffuse", {"Color": (1, 1, 1, 1)})
        if normal is not None:
            n.put(normal, d.inputs["Normal"])
        rgb = n.new("ShaderNodeShaderToRGB", {0: d.outputs[0]}).outputs["Color"]
        bw = n.new("ShaderNodeRGBToBW", {0: rgb}).outputs[0]
        return n.math("MINIMUM", n.math("DIVIDE", bw, eevee_scale), 1.0)
    v = art_vector(light)
    geo = n.new("ShaderNodeNewGeometry")
    nrm = normal if normal is not None else geo.outputs["Normal"]
    d = n.new("ShaderNodeVectorMath", {0: nrm, 1: v}, operation="DOT_PRODUCT").outputs["Value"]
    return n.math("ADD", n.math("MULTIPLY", d, 0.5), 0.5)


def foliage_material(name, s, mode, light, rim=None):
    """Trees and canopies: tone = normal light, darkened by the vertex colour (inner shade, per-tree tint), through
    the palette. Trunks (vertex colours redder than green) get their own flat tone. Optional `rim`: a stepped,
    broken highlight on the sun-side edge ({"color", "amount", "power", "break_scale", "break_cover", "sun_vector"})."""
    m, n = util.material(name)
    vc = n.new("ShaderNodeVertexColor", layer_name="col").outputs["Color"]
    ref = util.srgb(s.get("foliage", "#ffffff"))      # vertex colours relative to the generator's foliage colour
    ref = 0.2126 * ref[0] + 0.7152 * ref[1] + 0.0722 * ref[2]
    lum = n.math("DIVIDE", n.new("ShaderNodeRGBToBW", {0: vc}).outputs[0], ref)
    val = n.math("ADD", n.math("MULTIPLY", normal_light(n, light, mode, eevee_scale=s.get("eevee_scale", 4.0)), s.get("w_light", 0.8)),
                 n.math("MULTIPLY", n.math("MINIMUM", lum, 1.5), s.get("w_color", 0.3)))
    val = n.math("ADD", val, s.get("bias", 0.0))
    col = tones(n, val, s["palette"], s["stops"])
    if rim:
        sx, sy = rim["sun_vector"][0], rim["sun_vector"][1]
        if "azimuth_deg" in rim:   # 1B: the rim's side direction, set apart from the (backlit) sun's
            sx, sy = math.sin(math.radians(rim["azimuth_deg"])), math.cos(math.radians(rim["azimuth_deg"]))
        k = math.hypot(sx, sy)
        geo = n.new("ShaderNodeNewGeometry")
        facing = n.new("ShaderNodeLayerWeight", {"Blend": 0.5}).outputs["Facing"]
        side = n.new("ShaderNodeVectorMath", {0: geo.outputs["Normal"], 1: (sx / k, sy / k, 0.0)},
                     operation="DOT_PRODUCT").outputs["Value"]
        amount = n.math("MULTIPLY", n.math("POWER", facing, rim["power"]), n.math("MAXIMUM", side, 0.0))
        # broken, not continuous: only some branch clusters catch the edge light
        br = n.new("ShaderNodeTexNoise", {"Vector": geo.outputs["Position"], "Scale": rim["break_scale"], "Detail": 0.0},
                   noise_dimensions="3D").outputs["Fac"]
        # noise spans roughly 0.3..0.7: `break_threshold` (1B) is explicit; 1 - break_cover (1A.2) rarely fired
        gate = n.math("GREATER_THAN", br, rim["break_threshold"] if "break_threshold" in rim else 1 - rim["break_cover"])
        on = n.math("MULTIPLY", n.math("GREATER_THAN", amount, rim["amount"]), gate)
        if "min_z" in rim:         # 1B: keep highlights off the lowest branches (they read as debris on the bank)
            zz = n.new("ShaderNodeSeparateXYZ", {0: geo.outputs["Position"]}).outputs["Z"]
            on = n.math("MULTIPLY", on, n.math("GREATER_THAN", zz, rim["min_z"]))
        col = n.mix_rgb(on, col, util.rgba(rim["color"]))
        if AOVS:   # finishing pass: where the accent fires, so palette reduction can protect it
            n.new("ShaderNodeOutputAOV", {"Value": on}, aov_name="accent")
    trunk = n.math("GREATER_THAN", n.new("ShaderNodeSeparateColor", {0: vc}).outputs[0],
                   n.math("MULTIPLY", n.new("ShaderNodeSeparateColor", {0: vc}).outputs[1], 1.1))
    col = n.mix_rgb(trunk, col, util.rgba(s.get("trunk", "#2a1e18")))
    return m, n, emit(n, col), n.new("ShaderNodeOutputMaterial")


def terrain_light(n, light, mode, eevee_scale=4.0):
    """Terrain light value: the baked `light` attribute (authored), or EEVEE's lighting on the real surface."""
    if mode == "eevee":
        return normal_light(n, light, mode, eevee_scale=eevee_scale)
    return n.new("ShaderNodeAttribute", attribute_name="light").outputs["Fac"]
