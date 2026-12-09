"""Sky dome (world shader) and sun.

The world is a horizon-to-zenith gradient with a glow and a disc toward the sun. Camera and glossy rays (so the lake
reflects it) see it at full strength; diffuse lighting sees it scaled by `fill`, the knob for shadow brightness.
The sun lamp is the key light; its direction comes from azimuth (from the view axis, + to the right) and elevation."""
import math
import bpy
from .. import util

DEFAULTS = {
    "zenith": "#4e89d8", "horizon": "#9cc0ec", "gradient_height": 0.55, "gradient_power": 0.7,
    "glow": "#ffd2a6", "glow_strength": 0.35, "glow_tightness": 6.0,
    "disc": "#fff3d6", "disc_deg": 1.4, "fill": 0.55,
    "sun_azimuth_deg": -25.6, "sun_elevation_deg": 5.2, "sun_color": "#ffd9ae", "sun_strength": 3.0,
    "sun_angle_deg": 0.8,
    "horizon_glow": None,   # {"color", "strength", "height", "spread"}: warm band low on the sun's side
    "halos": [],            # 1D: extra glows around the sun [{"color", "strength", "tightness"}], wider or tighter
    "sun_glossy": True,     # 1D sets False: the lamp's smooth specular column on the water gives way to the glitter
}


def build(params, col, component):
    p = dict(DEFAULTS); p.update(params)
    sv = util.sun_vector(p["sun_azimuth_deg"], p["sun_elevation_deg"])
    w = bpy.data.worlds.new("sky")
    w.use_nodes = True
    bpy.context.scene.world = w
    n = util.Nodes(w.node_tree)
    tc = n.new("ShaderNodeTexCoord")
    d = n.new("ShaderNodeVectorMath", {0: tc.outputs["Generated"]}, operation="NORMALIZE").outputs[0]
    z = n.new("ShaderNodeSeparateXYZ", {0: d}).outputs["Z"]
    t = n.new("ShaderNodeMapRange", {"Value": z, "From Min": 0.0, "From Max": p["gradient_height"]}, clamp=True).outputs[0]
    t = n.math("POWER", t, p["gradient_power"])
    c = n.mix_rgb(t, util.rgba(p["horizon"]), util.rgba(p["zenith"]))
    dot = n.new("ShaderNodeVectorMath", {0: d, 1: sv}, operation="DOT_PRODUCT").outputs["Value"]
    glow = n.math("EXPONENT", n.math("MULTIPLY", n.math("SUBTRACT", 1.0, dot), -p["glow_tightness"]))
    glow = n.math("MULTIPLY", glow, p["glow_strength"])
    c = n.mix_rgb(glow, c, util.rgba(p["glow"]), blend="ADD")
    for h in p["halos"]:
        k = n.math("EXPONENT", n.math("MULTIPLY", n.math("SUBTRACT", 1.0, dot), -h["tightness"]))
        c = n.mix_rgb(n.math("MULTIPLY", k, h["strength"]), c, util.rgba(h["color"]))
    hg = p["horizon_glow"]
    if hg:
        # low band over the horizon, strongest toward the sun's azimuth and fading around the sky
        low = n.math("EXPONENT", n.math("DIVIDE", n.math("MAXIMUM", z, 0.0), -hg["height"]))
        sxy = n.new("ShaderNodeVectorMath", {0: (sv[0], sv[1], 0.0)}, operation="NORMALIZE").outputs[0]
        dxy = n.new("ShaderNodeVectorMath", {0: n.new("ShaderNodeCombineXYZ", {0: n.new("ShaderNodeSeparateXYZ", {0: d}).outputs["X"],
                                                                               1: n.new("ShaderNodeSeparateXYZ", {0: d}).outputs["Y"], 2: 0.0}).outputs[0]},
                    operation="NORMALIZE").outputs[0]
        side = n.new("ShaderNodeVectorMath", {0: dxy, 1: sxy}, operation="DOT_PRODUCT").outputs["Value"]
        side = n.math("POWER", n.math("MULTIPLY", n.math("ADD", side, 1.0), 0.5), hg["spread"])
        k = n.math("MULTIPLY", n.math("MULTIPLY", low, side), hg["strength"])
        c = n.mix_rgb(k, c, util.rgba(hg["color"]))
    disc = n.math("GREATER_THAN", dot, math.cos(math.radians(p["disc_deg"] / 2)))
    c = n.mix_rgb(disc, c, util.rgba(p["disc"]))
    lp = n.new("ShaderNodeLightPath")
    direct = n.math("MAXIMUM", lp.outputs["Is Camera Ray"], lp.outputs["Is Glossy Ray"])
    strength = n.new("ShaderNodeMapRange", {"Value": direct, "To Min": p["fill"], "To Max": 1.0}).outputs[0]
    bg = n.new("ShaderNodeBackground", {"Color": c, "Strength": strength})
    out = n.new("ShaderNodeOutputWorld")
    n.put(bg.outputs[0], out.inputs["Surface"])

    sun = bpy.data.lights.new("sun", "SUN")
    sun.energy = p["sun_strength"]
    sun.color = util.srgb(p["sun_color"])
    sun.angle = math.radians(p["sun_angle_deg"])
    o = bpy.data.objects.new("sun", sun)
    o.rotation_euler = util.look_dir_euler([-v for v in sv])
    o["studio_component"] = component
    if not p["sun_glossy"]:
        o.visible_glossy = False
    col.objects.link(o)
    return {"sun_vector": sv}

