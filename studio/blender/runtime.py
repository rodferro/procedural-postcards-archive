"""Clean headless Blender state and render settings (adapted from Lost Paperbacks' blender/runtime.py)."""
import math, time
import bpy


def reset(out):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    prefs = bpy.context.preferences.filepaths
    prefs.temporary_directory = str(out / "runtime/tmp")
    prefs.save_version = 0
    if "NONE" in {i.identifier for i in prefs.bl_rna.properties["file_preview_type"].enum_items}:
        prefs.file_preview_type = "NONE"
    return bpy.context.scene


def configure(scene, r):
    scene.render.engine = "CYCLES"
    c = scene.cycles
    c.device = "CPU"
    c.seed = r["seed"]
    c.samples = r["samples"]
    c.use_adaptive_sampling = False      # fixed work per pixel: steadier timing and noise
    c.use_denoising = r["denoise"]
    c.denoiser = "OPENIMAGEDENOISE"
    c.filter_width = r["filter_width"]
    c.max_bounces = 6
    c.diffuse_bounces = 2
    c.glossy_bounces = 3
    c.transparent_max_bounces = 8
    c.caustics_reflective = False
    c.caustics_refractive = False
    scene.render.threads_mode = "FIXED"
    scene.render.threads = r["threads"]
    scene.render.film_transparent = False
    scene.render.dither_intensity = 0.0
    scene.render.resolution_percentage = 100
    s = scene.render.image_settings
    s.file_format, s.color_mode, s.color_depth = "PNG", "RGB", "8"
    v = scene.view_settings
    v.view_transform, v.look, v.exposure, v.gamma = r["view_transform"], r["look"], r["exposure"], 1.0
    scene.display_settings.display_device = "sRGB"


def camera(scene, cam, frame):
    data = bpy.data.cameras.new("camera")
    data.lens = cam["lens_mm"]
    data.sensor_width = cam["sensor_mm"]
    data.sensor_fit = "HORIZONTAL"
    data.shift_y = frame.shift_y
    data.clip_start = 0.1
    data.clip_end = cam["clip_end"]
    o = bpy.data.objects.new("camera", data)
    o.location = cam["position"]
    o.rotation_euler = (math.radians(90), 0, 0)   # level, looking along +Y
    scene.collection.objects.link(o)
    scene.camera = o
    return o


def render(scene, path, size, samples=None):
    scene.render.resolution_x, scene.render.resolution_y = size
    if samples:
        scene.cycles.samples = samples
    scene.render.filepath = str(path)
    t = time.perf_counter()
    bpy.ops.render.render(write_still=True)
    return round(time.perf_counter() - t, 2)


def eevee(scene, e):
    """EEVEE (1A.2 study only): same camera, resolution and colour management as the Cycles setup."""
    scene.render.engine = "BLENDER_EEVEE"
    ee = scene.eevee
    ee.taa_render_samples = e.get("samples", 16)
    ee.use_raytracing = e.get("raytracing", True)
    ee.ray_tracing_method = e.get("ray_tracing_method", "SCREEN")   # the planar probe did not reflect in 5.3 tests
    ee.ray_tracing_options.trace_max_roughness = 1.0
    if hasattr(ee, "use_shadows"):
        ee.use_shadows = True
