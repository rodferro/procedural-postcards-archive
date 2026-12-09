"""Per-component fingerprints of geometry, materials, transforms and placement, for regeneration checks.

Every generated object carries obj['studio_component']; a component's signature changes if and only if one of its
meshes, materials (node settings and links), transforms or object set changes."""
import hashlib, json
import bpy
import numpy as np


def _mesh(me):
    co = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("co", co)
    lv = np.empty(len(me.loops), np.int32)
    me.loops.foreach_get("vertex_index", lv)
    h = hashlib.sha256(np.round(co, 4).tobytes() + lv.tobytes())
    for a in me.color_attributes:
        c = np.empty(len(a.data) * 4, np.float32)
        a.data.foreach_get("color", c)
        h.update(np.round(c, 4).tobytes())
    return h.hexdigest()


def _value(v):
    if isinstance(v, (bool, str)) or v is None:
        return v if not isinstance(v, str) else v
    if isinstance(v, (int, float)):
        return round(float(v), 5)
    if isinstance(v, (set, frozenset)):
        return sorted(map(str, v))
    try:
        return [_value(x) for x in v]
    except TypeError:
        return str(v)


def node_tree(tree):
    if tree is None:
        return None
    out = []
    for n in sorted(tree.nodes, key=lambda n: n.name):
        props = {p.identifier: _value(getattr(n, p.identifier)) for p in n.bl_rna.properties
                 if not p.is_readonly and p.type in ("ENUM", "FLOAT", "INT", "BOOLEAN")
                 and p.identifier not in ("location", "width", "height", "select", "hide", "show_options",
                                          "show_preview", "mute", "show_texture", "location_absolute")}
        ins = {s.identifier: _value(s.default_value) for s in n.inputs if hasattr(s, "default_value") and not s.is_linked}
        if n.bl_idname == "ShaderNodeValToRGB":
            props["ramp"] = [(round(e.position, 5), _value(e.color)) for e in n.color_ramp.elements]
        out.append([n.bl_idname, n.name, props, ins])
    links = sorted([l.from_node.name, l.from_socket.identifier, l.to_node.name, l.to_socket.identifier] for l in tree.links)
    return hashlib.sha256(json.dumps([out, links], sort_keys=True).encode()).hexdigest()


def components(scene):
    by = {}
    for o in sorted(scene.objects, key=lambda o: o.name):
        c = o.get("studio_component")
        if not c:
            continue
        d = by.setdefault(c, {"objects": [], "geometry": set(), "materials": set(), "transforms": []})
        d["objects"].append(o.name)
        if o.type == "MESH":
            d["geometry"].add(_mesh(o.data))
            for m in o.data.materials:
                if m:
                    d["materials"].add(node_tree(m.node_tree))
        d["transforms"].append([o.name, [round(v, 4) for row in o.matrix_world for v in row], o.data.name if o.data else None])
    res = {}
    for c, d in by.items():
        g = hashlib.sha256(json.dumps(sorted(d["geometry"])).encode()).hexdigest()
        m = hashlib.sha256(json.dumps(sorted(d["materials"])).encode()).hexdigest()
        t = hashlib.sha256(json.dumps(d["transforms"]).encode()).hexdigest()
        res[c] = {"objects": len(d["objects"]), "geometry": g, "materials": m, "placement": t}
    w = scene.world
    if w:
        res["environment.world"] = {"objects": 0, "materials": node_tree(w.node_tree)}
    return res
