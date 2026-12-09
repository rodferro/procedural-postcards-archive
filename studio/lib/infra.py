"""Host-side build infrastructure, adapted from Lost Paperbacks (scripts/render_scene.py, lost_paperbacks/manifest.py):
Blender discovery and version pin, isolated headless runtime, logged subprocesses, atomic JSON, SHA-256 records and
build folders that are never overwritten."""
from datetime import datetime, timezone
import hashlib, json, os, re, shutil, subprocess, sys
from pathlib import Path

STUDIO = Path(__file__).resolve().parents[1]
ROOT = STUDIO.parent
BUILDS = STUDIO / "builds"
BLENDER_PIN = {"version": "5.3.0", "build_hash": "02f0899d78e3"}
DEFAULT_BLENDER = "/Applications/Blender.app/Contents/MacOS/Blender"


def sha256(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def write_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".pending")
    tmp.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n")
    tmp.replace(path)


def utc_now():
    return datetime.now(timezone.utc).isoformat()


def discover_blender(explicit=None):
    sel = explicit or os.environ.get("BLENDER_EXECUTABLE") or shutil.which("blender") or DEFAULT_BLENDER
    path = Path(shutil.which(sel) or sel).expanduser()
    if not path.is_file() or not os.access(path, os.X_OK):
        raise SystemExit(f"Blender executable missing or not executable: {path} (use --blender or BLENDER_EXECUTABLE)")
    return path


def blender_version(blender, allow_mismatch=False):
    out = subprocess.run([str(blender), "--version"], capture_output=True, text=True, check=True).stdout
    first = out.strip().splitlines()[0]
    ok = re.search(r"^Blender " + re.escape(BLENDER_PIN["version"]) + r"\b", out, re.M) and BLENDER_PIN["build_hash"] in out
    if not ok and not allow_mismatch:
        raise SystemExit(f"Studio is pinned to Blender {BLENDER_PIN['version']} ({BLENDER_PIN['build_hash']}); found {first}. "
                         "Pass --allow-blender-mismatch to proceed (recorded in the manifest).")
    return {"executable": str(blender), "version_output": out.strip(), "matches_pin": bool(ok)}


def new_build(scene, build_id=None):
    build_id = build_id or datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", build_id):
        raise SystemExit("invalid build id")
    out = BUILDS / scene / build_id
    if out.exists():
        raise SystemExit(f"Refusing to overwrite existing build {out}; choose a new --build-id")
    (out / "runtime").mkdir(parents=True)
    return out


def blender_env(out):
    env = os.environ.copy()
    for key, name in (("TMPDIR", "tmp"), ("BLENDER_USER_RESOURCES", "user"), ("XDG_CACHE_HOME", "cache")):
        p = out / "runtime" / name
        p.mkdir(parents=True, exist_ok=True)
        env[key] = str(p) + "/"
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    return env


def run_blender(blender, script, args, out, log_name):
    """Headless, factory settings, nonzero exit on any Python error; output tee'd to runtime/<log_name>."""
    cmd = [str(blender), "--background", "--factory-startup", "--python-exit-code", "1",
           "--python", str(script), "--", *map(str, args)]
    with (out / "runtime" / log_name).open("w") as log:
        p = subprocess.Popen(cmd, cwd=STUDIO, env=blender_env(out), stdout=subprocess.PIPE,
                             stderr=subprocess.STDOUT, text=True, bufsize=1)
        for line in p.stdout:
            log.write(line)
            if line.startswith(("STUDIO", "Error", "Traceback")) or "Error" in line[:40]:
                print(line, end="", flush=True)
        code = p.wait()
    if code:
        raise SystemExit(f"Blender exited {code}; see {out / 'runtime' / log_name}")
    return cmd


def source_hashes():
    files = sorted(p for p in STUDIO.rglob("*") if p.is_file() and p.suffix in (".py", ".json")
                   and not {".venv", "builds", "__pycache__"} & set(p.relative_to(STUDIO).parts))
    return {str(p.relative_to(STUDIO)): sha256(p) for p in files}


def git_state():
    def g(*a):
        return subprocess.run(["git", *a], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    return {"commit": g("rev-parse", "HEAD"), "branch": g("rev-parse", "--abbrev-ref", "HEAD"),
            "dirty_paths": g("status", "--porcelain").splitlines()}


def host_tools():
    import numpy, PIL
    return {"python": sys.version.split()[0], "numpy": numpy.__version__, "pillow": PIL.__version__}


def pixel_sha256(path):
    """Hash of decoded pixels (mode, size and RGB bytes), independent of PNG encoder settings."""
    from PIL import Image
    im = Image.open(path).convert("RGB")
    return hashlib.sha256(f"RGB{im.size}".encode() + im.tobytes()).hexdigest()
