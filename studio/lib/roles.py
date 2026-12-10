"""Semantic roles: one number per role (not per object), carried by the object-index pass. Pure Python, shared by
Blender-side generators (blender/util.py tags objects) and host-side finishing (lib/finish.py reads the pass).

ROLES is the base table; its numbers never change. A recipe may add roles ("roles": {"path": 11}); `table()` merges
them, Blender tags objects from the merged table and the passes manifest records it, so finishing reads the role
numbers of each build from its manifest. How finishing treats each role is declared per scene (finish.json
"_roles", see lib/finish.py RoleSet)."""
ROLES = {"sky": 0, "cloud": 1, "mountain": 2, "hill": 3, "tree_far": 4, "tree_near": 5,
         "water": 6, "bank": 7, "grass": 8, "trunk": 9, "rock": 10}


def table(extra=None):
    """The base roles plus a recipe's extra roles ({name: number}); extras may not reuse a name or number."""
    t = dict(ROLES)
    for name, i in (extra or {}).items():
        if name in t or i in t.values() or not len(ROLES) <= i < 256:
            raise ValueError(f"role {name}={i}: names and numbers must be new, and numbers in {len(ROLES)}..255")
        t[name] = i
    return t
