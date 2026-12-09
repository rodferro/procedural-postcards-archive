"""Authored (banded) shading: a light value in 0..1 goes through a constant colour ramp of authored tones.

The light value comes from an explicit art light, independent of the sun lamp. Terrain uses the `light` attribute the
terrain generator bakes from a smoothed heightfield (shape abstraction at a chosen scale, plus cast shadow); trees
and canopies use their geometry normals and vertex colours. Surfaces are emissive, so Cycles' lake reflects the
stylised colours. (1A.2 also studied EEVEE with Shader to RGB and pass-based banding; both were rejected and removed:
see docs/phase1-report.md.) Palettes are display-sRGB hex lists from dark to light; `stops` are the ramp positions
where each tone starts."""
import math
from .. import util, noise


def art_vector(light):
    az, el = light
    return util.sun_vector(az, el)


def tones(n, value, palette, stops):
    """Constant ramp: palette[i] from stops[i] on (stops[0] is 0)."""
    return n.ramp(value, [(s, util.rgba(c)) for s, c in zip(stops, palette)], interpolation="CONSTANT")


def emit(n, color):
    return n.new("ShaderNodeEmission", {"Color": color, "Strength": 1.0}).outputs[0]


def check_mode(mode):
    if mode != "authored":
        raise ValueError(f"style.mode {mode!r}: only 'authored' is supported (EEVEE was a rejected 1A.2 study)")


def normal_light(n, light, normal=None):
    """0..1 light value from a surface normal: dot(N, L) * .5 + .5 for the art light L."""
    v = art_vector(light)
    geo = n.new("ShaderNodeNewGeometry")
    nrm = normal if normal is not None else geo.outputs["Normal"]
    d = n.new("ShaderNodeVectorMath", {0: nrm, 1: v}, operation="DOT_PRODUCT").outputs["Value"]
    return n.math("ADD", n.math("MULTIPLY", d, 0.5), 0.5)


def sun_warm(n, col, value, w, amount):
    """1D: warm the lit tones of a surface near the sun. `w`: {"color", "from" (light value from which a tone counts as
    lit), "near_deg", "steps", "base" (share of the warmth that applies anywhere in view), "sun_vector"}; `amount`
    is this surface's strength. Flat steps of sun proximity keep the result banded."""
    from .atmosphere import sun_proximity
    frm = w["from"]
    if isinstance(amount, (list, tuple)):   # [amount, from]: a per-surface lit threshold
        amount, frm = amount
    p = sun_proximity(n, w["sun_vector"], w["near_deg"], w.get("steps", 2))
    base = w.get("base", 0.0)
    k = n.math("MULTIPLY", n.math("ADD", base, n.math("MULTIPLY", p, 1 - base)), amount)
    k = n.math("MULTIPLY", k, n.math("GREATER_THAN", value, frm))
    return n.mix_rgb(k, col, util.rgba(w["color"]))


def foliage_material(name, s, light, rim=None, warm=None):
    """Trees and canopies: tone = normal light, darkened by the vertex colour (inner shade, per-tree tint), through
    the palette. Trunks (vertex colours redder than green) get their own flat tone. Optional `rim`: a stepped,
    broken highlight on the sun-side edge ({"color", "amount", "power", "break_scale", "break_cover", "sun_vector"})."""
    m, n = util.material(name)
    vc = n.new("ShaderNodeVertexColor", layer_name="col").outputs["Color"]
    ref = util.srgb(s.get("foliage", "#ffffff"))      # vertex colours relative to the generator's foliage colour
    ref = 0.2126 * ref[0] + 0.7152 * ref[1] + 0.0722 * ref[2]
    lum = n.math("DIVIDE", n.new("ShaderNodeRGBToBW", {0: vc}).outputs[0], ref)
    val = n.math("ADD", n.math("MULTIPLY", normal_light(n, light), s.get("w_light", 0.8)),
                 n.math("MULTIPLY", n.math("MINIMUM", lum, 1.5), s.get("w_color", 0.3)))
    val = n.math("ADD", val, s.get("bias", 0.0))
    col = tones(n, val, s["palette"], s["stops"])
    if warm:   # (w, amount): sun-facing warmth (1D)
        col = sun_warm(n, col, val, *warm)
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
        if "break_threshold" in rim:
            thr = noise.check_threshold(rim["break_threshold"], "style.rim.break_threshold")
        else:   # 1A.2 recipes: kept for reproduction, reported because it never fires
            thr = noise.check_threshold(1 - rim["break_cover"], "style.rim (1 - break_cover)", strict=False)
        gate = n.math("GREATER_THAN", br, thr)
        on = n.math("MULTIPLY", n.math("GREATER_THAN", amount, rim["amount"]), gate)
        if "min_z" in rim:         # 1B: keep highlights off the lowest branches (they read as debris on the bank)
            zz = n.new("ShaderNodeSeparateXYZ", {0: geo.outputs["Position"]}).outputs["Z"]
            on = n.math("MULTIPLY", on, n.math("GREATER_THAN", zz, rim["min_z"]))
        col = n.mix_rgb(on, col, util.rgba(rim["color"]))
        if util.AOVS:   # finishing pass: where the accent fires, so palette reduction can protect it
            n.new("ShaderNodeOutputAOV", {"Value": on}, aov_name="accent")
    trunk = n.math("GREATER_THAN", n.new("ShaderNodeSeparateColor", {0: vc}).outputs[0],
                   n.math("MULTIPLY", n.new("ShaderNodeSeparateColor", {0: vc}).outputs[1], 1.1))
    col = n.mix_rgb(trunk, col, util.rgba(s.get("trunk", "#2a1e18")))
    return m, n, emit(n, col), n.new("ShaderNodeOutputMaterial")


def terrain_light(n):
    """Terrain light value: the `light` attribute baked by the terrain generator."""
    return n.new("ShaderNodeAttribute", attribute_name="light").outputs["Fac"]
