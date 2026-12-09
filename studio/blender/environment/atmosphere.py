"""Aerial perspective, applied per material (so it is selective: land and trees get it; water, sky and clouds don't).

The surface shader is mixed toward an emissive haze colour by 1 - exp(-distance / distance_m), capped at `max`, and
thinned with altitude so high peaks stay clearer than the valley floor. Distance is the camera-to-point distance, so a
mountain seen in the lake is hazed like the mountain itself."""
DEFAULTS = {"color": "#93b6df", "distance_m": 9000.0, "max": 0.88, "altitude_m": 2500.0, "altitude_k": 0.35,
            "steps": None}
# "steps": [[distance_m, amount], ...] gives stepped aerial perspective instead: a constant haze amount per distance
# band (each from its distance on), so landscape layers separate into flat planes; altitude thinning is skipped.


def apply(n, shader_socket, out_node, params):
    from .. import util
    p = dict(DEFAULTS); p.update(params)
    cam = n.new("ShaderNodeCameraData")
    if p["steps"]:
        top = p["steps"][-1][0] * 2.0
        rel = n.math("DIVIDE", cam.outputs["View Distance"], top)
        fac = n.new("ShaderNodeSeparateColor", {0: n.ramp(rel, [(d / top, (a, a, a, 1)) for d, a in p["steps"]],
                                                           interpolation="CONSTANT")}).outputs[0]
        em = n.new("ShaderNodeEmission", {"Color": util.rgba(p["color"]), "Strength": 1.0})
        mix = n.new("ShaderNodeMixShader", {0: fac, 1: shader_socket, 2: em.outputs[0]})
        n.put(mix.outputs[0], out_node.inputs["Surface"])
        return
    k = n.math("EXPONENT", n.math("DIVIDE", cam.outputs["View Distance"], -p["distance_m"]))
    fac = n.math("SUBTRACT", 1.0, k)
    geo = n.new("ShaderNodeNewGeometry")
    zz = n.new("ShaderNodeSeparateXYZ", {0: geo.outputs["Position"]}).outputs["Z"]
    thin = n.math("EXPONENT", n.math("DIVIDE", n.math("MAXIMUM", zz, 0.0), -p["altitude_m"]))
    thin = n.new("ShaderNodeMapRange", {"Value": thin, "To Min": 1 - p["altitude_k"], "To Max": 1.0}).outputs[0]
    fac = n.math("MULTIPLY", n.math("MULTIPLY", fac, thin), p["max"])
    em = n.new("ShaderNodeEmission", {"Color": util.rgba(p["color"]), "Strength": 1.0})
    mix = n.new("ShaderNodeMixShader", {0: fac, 1: shader_socket, 2: em.outputs[0]})
    n.put(mix.outputs[0], out_node.inputs["Surface"])
