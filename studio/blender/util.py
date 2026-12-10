"""bpy helpers shared by every generator: colors, meshes from NumPy arrays, node building, tagging."""
import math
import bpy
import numpy as np
from lib.roles import ROLES   # noqa: F401  (semantic roles, shared with finishing)

AOVS = False   # set by the `passes` mode: materials add custom AOV outputs (kept out of preview builds)
ANIM = None    # set to {} by the `anim` mode (Phase 3): {key: (node tree, node name, frame-0 value)} of animated inputs


def anim_value(n, key, base):
    """An input that the `anim` mode sets per frame: a Value node named `anim:<key>` holding `base` (its frame-0
    value). Outside that mode the plain constant, so stills keep their node graphs."""
    if ANIM is None:
        return base
    node = n.new("ShaderNodeValue", name=f"anim:{key}")
    node.outputs[0].default_value = base
    ANIM[key] = (n.tree, node.name, base)
    return node.outputs[0]


def anim_add(n, x, key):
    """x + an animated offset that is 0 at frame 0 (x itself outside the `anim` mode)."""
    return x if ANIM is None else n.math("ADD", x, anim_value(n, key, 0.0))


def srgb(hex_or_rgb):
    """Display-referred sRGB (a hex string or 0..1 triple) to scene-linear Rec.709 for Blender."""
    if isinstance(hex_or_rgb, str):
        h = hex_or_rgb.lstrip("#")
        rgb = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    else:
        rgb = list(hex_or_rgb)
    return tuple(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb)


def rgba(hex_or_rgb):
    return (*srgb(hex_or_rgb), 1.0)


def collection(name, parent=None):
    col = bpy.data.collections.new(name)
    (parent or bpy.context.scene.collection).children.link(col)
    return col


def mesh_data(name, verts, faces, colors=None):
    """verts (N,3) float, faces (F,k) int with a uniform k, colors (N,3) scene-linear per vertex."""
    verts = np.ascontiguousarray(verts, np.float32)
    faces = np.ascontiguousarray(faces, np.int32)
    me = bpy.data.meshes.new(name)
    me.vertices.add(len(verts))
    me.vertices.foreach_set("co", verts.ravel())
    k = faces.shape[1]
    me.loops.add(faces.size)
    me.loops.foreach_set("vertex_index", faces.ravel())
    me.polygons.add(len(faces))
    me.polygons.foreach_set("loop_start", np.arange(0, faces.size, k, dtype=np.int32))
    if colors is not None:
        attr = me.color_attributes.new("col", "FLOAT_COLOR", "POINT")
        c = np.ones((len(verts), 4), np.float32)
        c[:, :3] = colors
        attr.data.foreach_set("color", c.ravel())
    me.update()
    me.validate(clean_customdata=False)
    return me


def obj(name, data, col, component, role, location=(0, 0, 0), rotation_z=0.0, scale=1.0):
    o = bpy.data.objects.new(name, data)
    o.location = location
    o.rotation_euler = (0, 0, rotation_z)
    o.scale = (scale,) * 3 if np.isscalar(scale) else scale
    o["studio_component"] = component
    o["studio_role"] = role
    o.pass_index = ROLES[role]
    col.objects.link(o)
    return o


class Nodes:
    """Terse node building: n.new('ShaderNodeMath', operation='MULTIPLY', inputs={0: x, 1: 2.0})."""

    def __init__(self, tree, clear=True):
        self.tree = tree
        if clear:
            tree.nodes.clear()
        self.count = 0

    def new(self, kind, inputs=None, **props):
        node = self.tree.nodes.new(kind)
        node.location = ((self.count % 6) * 220, -(self.count // 6) * 200)
        self.count += 1
        for k, v in props.items():
            setattr(node, k, v)
        for k, v in (inputs or {}).items():
            self.put(v, node.inputs[k])
        return node

    def put(self, value, socket):
        if isinstance(value, bpy.types.NodeSocket):
            self.tree.links.new(value, socket)
        elif isinstance(value, bpy.types.Node):
            self.tree.links.new(value.outputs[0], socket)
        else:
            socket.default_value = value

    def math(self, op, a, b=0.0, clamp=False):
        return self.new("ShaderNodeMath", {0: a, 1: b}, operation=op, use_clamp=clamp).outputs[0]

    def mix_rgb(self, fac, a, b, blend="MIX"):
        n = self.new("ShaderNodeMix", data_type="RGBA", blend_type=blend)
        self.put(fac, n.inputs[0]); self.put(a, n.inputs[6]); self.put(b, n.inputs[7])
        return n.outputs[2]

    def ramp(self, fac, stops, interpolation="LINEAR"):
        n = self.new("ShaderNodeValToRGB")
        r = n.color_ramp
        r.interpolation = interpolation
        while len(r.elements) > 1:
            r.elements.remove(r.elements[-1])
        for i, (pos, color) in enumerate(stops):
            e = r.elements[0] if i == 0 else r.elements.new(pos)
            e.position = pos
            e.color = color if len(color) == 4 else (*color, 1)
        self.put(fac, n.inputs[0])
        return n.outputs[0]


def material(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    return m, Nodes(m.node_tree)


def look_dir_euler(direction):
    """Euler rotation pointing an object's local -Z along `direction` (for lights)."""
    from mathutils import Vector
    return Vector(direction).normalized().to_track_quat("-Z", "Y").to_euler()


def sun_vector(azimuth_deg, elevation_deg):
    """Unit vector toward the sun; azimuth from the view axis (+Y) toward +X."""
    az, el = math.radians(azimuth_deg), math.radians(elevation_deg)
    return (math.sin(az) * math.cos(el), math.cos(az) * math.cos(el), math.sin(el))


def merged_instances(variants, which, positions, yaws, scales, tints=None):
    """One mesh holding many transformed copies of a few variant geometries (dicts of verts/faces/colors).
    For tens of thousands of tiny trees this is far lighter than one Blender object each."""
    V, F, C, off = [], [], [], 0
    for vi, g in enumerate(variants):
        idx = np.nonzero(which == vi)[0]
        if not len(idx):
            continue
        v, f, c = g["verts"], g["faces"], g["colors"]
        cy, sy = np.cos(yaws[idx]), np.sin(yaws[idx])
        x = v[None, :, 0] * cy[:, None] - v[None, :, 1] * sy[:, None]
        y = v[None, :, 0] * sy[:, None] + v[None, :, 1] * cy[:, None]
        z = np.broadcast_to(v[None, :, 2], x.shape)
        s = scales[idx][:, None]
        pts = np.stack([x * s, y * s, z * s], -1) + positions[idx][:, None, :]
        V.append(pts.reshape(-1, 3))
        F.append((f[None] + (off + np.arange(len(idx)) * len(v))[:, None, None]).reshape(-1, 3))
        cc = c[None] if tints is None else c[None] * tints[idx][:, None, :]
        C.append(np.broadcast_to(cc, (len(idx),) + c.shape).reshape(-1, 3))
        off += len(idx) * len(v)
    return np.concatenate(V), np.concatenate(F), np.concatenate(C)
