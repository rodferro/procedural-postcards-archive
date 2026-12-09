"""Semantic roles: one number per role (not per object), carried by the object-index pass. Pure Python, shared by
Blender-side generators (blender/util.py tags objects) and host-side finishing (lib/finish.py reads the pass)."""
ROLES = {"sky": 0, "cloud": 1, "mountain": 2, "hill": 3, "tree_far": 4, "tree_near": 5,
         "water": 6, "bank": 7, "grass": 8, "trunk": 9, "rock": 10}
