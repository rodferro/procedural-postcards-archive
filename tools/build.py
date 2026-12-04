"""Build dist/index.html, the single self-contained page, from src/.

src/index.html is a template. {{src/path}} is replaced by that file's text (minus one trailing newline, so a marker
on a line of its own reproduces the file exactly) and {{b64:src/path}} by the file's bytes in base64. Included text is
expanded the same way, so a CSS file can inline a font. No dependencies; the output is only rewritten when it changes.

usage: python3 tools/build.py            build
       python3 tools/build.py --check    exit 1 if dist/index.html is out of date (the pre-commit hook runs this)
       python3 tools/build.py --watch    rebuild whenever a file in src/ changes
"""
import base64, os, re, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC, OUT = ROOT / "src", ROOT / "dist" / "index.html"
MARK = re.compile(r"\{\{(b64:)?(src/[A-Za-z0-9_./-]+)\}\}")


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
    return expand((SRC / "index.html").read_text(), ("src/index.html",))


def write(html):
    if OUT.exists() and OUT.read_text() == html:
        return False
    OUT.parent.mkdir(exist_ok=True)
    tmp = OUT.with_name(f".index.html.{os.getpid()}")  # atomic, so parallel renders never read half a file
    tmp.write_text(html)
    os.replace(tmp, OUT)
    return True


def main():
    if "--check" in sys.argv:
        if not OUT.exists() or OUT.read_text() != build():
            sys.exit("dist/index.html is out of date: run python3 tools/build.py")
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
