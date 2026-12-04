"""Build dist/index.html, the single self-contained page, from src/.

src/index.html is a template. {{src/path}} is replaced by that file's text (minus one trailing newline, so a marker
on a line of its own reproduces the file exactly) and {{b64:src/path}} by the file's bytes in base64. Included text is
expanded the same way, so a CSS file can inline a font. {{biomes:glsl}} and {{biomes:js}} include every biome in
src/biomes/<id>/ (its shader.glsl in a <script id="glsl-<id>"> block, its biome.js), the default biome first.

It also writes tools/biomes.json, the biomes and their seasons read from the descriptors, for tools/scene.py.
No dependencies; outputs are only rewritten when they change.

usage: python3 tools/build.py            build
       python3 tools/build.py --check    exit 1 if dist/index.html is out of date (the pre-commit hook runs this)
       python3 tools/build.py --watch    rebuild whenever a file in src/ changes
"""
import base64, json, os, re, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC, OUT, MANIFEST = ROOT / "src", ROOT / "dist" / "index.html", ROOT / "tools" / "biomes.json"
MARK = re.compile(r"\{\{(b64:)?(src/[A-Za-z0-9_./-]+)\}\}")


def keys_at_top(text, start):
    """Keys of the object literal whose body starts at text[start] (just after its '{'), skipping nested values,
    strings and // comments."""
    keys, depth, i = [], 1, start
    while depth:
        c = text[i]
        if c in "'\"`":
            i = text.index(c, i + 1)
        elif text.startswith("//", i):
            i = text.index("\n", i)
        elif c in "{[(":
            depth += 1
        elif c in "}])":
            depth -= 1
        elif depth == 1 and (m := re.compile(r"([A-Za-z_]\w*)\s*:").match(text, i)) and text[i - 1] in ",{ \n":
            keys.append(m[1])
            i = m.end() - 1
        i += 1
    return keys


def biomes():
    """{"default": id, "biomes": {id: {"name", "default", "seasons": [...]}}} from the descriptors, default first."""
    default = re.search(r"DEFAULT_BIOME='(\w+)'", (SRC / "engine" / "core.js").read_text())[1]
    out = {}
    for p in sorted((SRC / "biomes").glob("*/biome.js")):
        t = p.read_text()
        bid = re.search(r"^BIOMES\.(\w+)=", t, re.M)[1]
        if p.parent.name != bid or not re.search(rf"\bid:'{bid}'", t):
            sys.exit(f"build: {p.relative_to(ROOT)} must register BIOMES.{p.parent.name} with id:'{p.parent.name}'")
        seasons = keys_at_top(t, t.index("const seasons={") + len("const seasons={"))
        out[bid] = {"name": re.search(r"\bname:'([^']+)'", t)[1], "default": re.search(r"defaultSeason:'(\w+)'", t)[1],
                    "seasons": seasons}
    if default not in out:
        sys.exit(f"build: no src/biomes/{default}/biome.js for DEFAULT_BIOME")
    order = [default] + [b for b in out if b != default]
    return {"default": default, "biomes": {b: out[b] for b in order}}


def expand(text, stack=()):
    def sub(m):
        path = ROOT / m[2]
        if m[2] in stack:
            sys.exit(f"build: include cycle: {' -> '.join(stack + (m[2],))}")
        if not path.is_file():
            sys.exit(f"build: missing {m[2]} (included from {stack[-1] if stack else 'src/index.html'})")
        if m[1]:
            return base64.b64encode(path.read_bytes()).decode()
        body = path.read_text()
        return expand(body[:-1] if body.endswith("\n") else body, stack + (m[2],))
    return MARK.sub(sub, text)


def build():
    ids = list(biomes()["biomes"])
    t = (SRC / "index.html").read_text()
    t = t.replace("{{biomes:glsl}}", "\n".join(
        f'<script id="glsl-{b}" type="x-shader/x-fragment">{{{{src/biomes/{b}/shader.glsl}}}}\n</script>' for b in ids))
    t = t.replace("{{biomes:js}}", "\n".join(f"{{{{src/biomes/{b}/biome.js}}}}" for b in ids))
    return expand(t, ("src/index.html",))


def manifest():
    return json.dumps(biomes(), indent=2) + "\n"


def _put(path, text):
    if path.exists() and path.read_text() == text:
        return False
    path.parent.mkdir(exist_ok=True)
    tmp = path.with_name(f".{path.name}.{os.getpid()}")  # atomic, so parallel renders never read half a file
    tmp.write_text(text)
    os.replace(tmp, path)
    return True


def write(html):
    """Writes dist/index.html and tools/biomes.json; True if either changed."""
    m = _put(MANIFEST, manifest())
    return _put(OUT, html) or m


def main():
    if "--check" in sys.argv:
        if not OUT.exists() or OUT.read_text() != build() or not MANIFEST.exists() or MANIFEST.read_text() != manifest():
            sys.exit("dist/index.html or tools/biomes.json is out of date: run python3 tools/build.py")
        return
    print("built dist/index.html" if write(build()) else "dist/index.html is up to date")
    if "--watch" in sys.argv:
        stamp = None
        while True:
            s = max(p.stat().st_mtime for p in SRC.rglob("*") if p.is_file())
            if stamp is not None and s != stamp:
                try:
                    print(time.strftime("%H:%M:%S"), "rebuilt" if write(build()) else "no change")
                except SystemExit as e:
                    print(e)
            stamp = s
            time.sleep(.3)


if __name__ == "__main__":
    main()
