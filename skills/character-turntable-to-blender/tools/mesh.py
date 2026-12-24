#!/usr/bin/env python3
"""Calibrated views -> coloured 3D mesh (GLB), used as the volume reference for the clean Blender model.

  mesh.py --views vistas/ --out malla/ref.glb [--seed 42] [--fov 20] [--res 1024] [--faces 300000]
  mesh.py --single vistas/front.png --out malla/ref.glb          one picture, TRELLIS.2 instead of Pixal3D multi-view

--views is a folder written by views.py (front.png, left.png, back.png, right.png; any subset with front).
The GLB is Y-up, about 1 unit tall, facing +Z, and carries vertex colours.
"""
import argparse, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import comfy as c

p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
p.add_argument("--views"); p.add_argument("--single"); p.add_argument("--out", required=True)
p.add_argument("--seed", type=int, default=42); p.add_argument("--fov", type=float, default=20)
p.add_argument("--res", type=int, default=1024); p.add_argument("--faces", type=int, default=300000)
a = p.parse_args()
g = c.Graph()
g.add("cv", "CLIPVisionLoader", clip_name=c.pick("CLIPVisionLoader", "clip_name", "dino_v3_l_naf"))


def black(i, path, tag):
    """RGBA picture on black, the framing the conditioning nodes expect."""
    g.add(f"i{i}", "LoadImage", image=c.upload(path, f"ttm_{tag}_{os.path.basename(path)}"))
    g.add(f"m{i}", "InvertMask", mask=[f"i{i}", 1])
    g.add(f"b{i}", "EmptyImage", width=1024, height=1024, batch_size=1, color=0)
    return g.add(f"o{i}", "ImageCompositeMasked", destination=[f"b{i}", 0], source=[f"i{i}", 0], mask=[f"m{i}", 0], x=0, y=0, resize_source=True)


tag = os.path.basename(os.path.dirname(os.path.abspath(a.views or a.single)))
if a.views:
    v = {k: black(k, f"{a.views}/{k}.png", tag) for k in ("front", "left", "back", "right") if os.path.exists(f"{a.views}/{k}.png")}
    g.add("cond", "Pixal3DMultiViewConditioning", clip_vision_model=["cv", 0], fov=a.fov, **v)
    unet = c.pick("UNETLoader", "unet_name", "pixal3d_multiview")
else:
    g.add("cond", "Trellis2Conditioning", clip_vision_model=["cv", 0], image=black("s", a.single, tag))
    unet = c.pick("UNETLoader", "unet_name", "trellis_2")
g.add("u", "UNETLoader", unet_name=unet, weight_dtype="default")
g.add("vs", "VAELoader", vae_name=c.pick("VAELoader", "vae_name", "trellis_2_shape"))
g.add("vt", "VAELoader", vae_name=c.pick("VAELoader", "vae_name", "trellis_2_texture"))
K = dict(sampler_name="euler", denoise=1.0, seed=a.seed)
g.add("co1", "CFGOverride", model=["u", 0], cfg=1.0, start_percent=.667, end_percent=1.0)
g.add("rc1", "RescaleCFG", model=["co1", 0], multiplier=.7)
g.add("ms", "ModelSamplingSD3", model=["rc1", 0], shift=5.0)
g.add("co2", "CFGOverride", model=["u", 0], cfg=1.0, start_percent=.769, end_percent=1.0)
g.add("rc2", "RescaleCFG", model=["co2", 0], multiplier=.5)
g.add("e", "EmptyTrellis2LatentStructure", batch_size=1)
g.add("k1", "KSampler", model=["ms", 0], positive=["cond", 0], negative=["cond", 1], latent_image=["e", 0], steps=12, cfg=7.5, scheduler="normal", **K)
g.add("vx", "VaeDecodeStructureTrellis2", samples=["k1", 0], vae=["vs", 0], resolution="32")
g.add("ss", "Trellis2ShapeStage", positive=["cond", 0], negative=["cond", 1], voxel=["vx", 0])
g.add("k2", "KSampler", model=["rc2", 0], positive=["ss", 0], negative=["ss", 1], latent_image=["ss", 2], steps=20, cfg=7.5, scheduler="normal", **K)
g.add("up", "Trellis2UpsampleStage", positive=["ss", 0], negative=["ss", 1], shape_latent=["k2", 0], vae=["vs", 0], target_resolution=a.res)
g.add("k3", "KSampler", model=["rc2", 0], positive=["up", 0], negative=["up", 1], latent_image=["up", 2], steps=12, cfg=7.5, scheduler="simple", **K)
g.add("vd", "VaeDecodeShapeTrellis", samples=["k3", 0], vae=["vs", 0])
g.add("ts", "Trellis2TextureStage", positive=["up", 0], negative=["up", 1], shape_latent=["k3", 0])
g.add("k4", "KSampler", model=["u", 0], positive=["ts", 0], negative=["ts", 1], latent_image=["ts", 2], steps=12, cfg=1.0, scheduler="normal", **K)
g.add("td", "VaeDecodeTextureTrellis", samples=["k4", 0], vae=["vt", 0], shape_subdivides=["vd", 1])
g.add("rm", "RemeshMesh", mesh=["vd", 0], resolution=768, band=1.0, project_back=0.0, fix_poles=False, smooth_iters=6, drop_small_components=.002,
      precluster_max_verts=20000000, sign_mode="solid", **{"sign_mode.fill": 20.0, "sign_mode.qef": False})
g.add("de", "DecimateMesh", mesh=["rm", 0], target_face_count=a.faces, placement_mode="midpoint")
g.add("sn", "MeshSmoothNormals", mesh=["de", 0], crease_angle=180.0)
g.add("pm", "PaintMesh", mesh=["sn", 0], voxel_colors=["td", 0])
g.add("sv", "SaveGLB", mesh=["pm", 0], filename_prefix="turntable/mesh")
print(c.fetch(c.files(c.run(g), "sv")[0], a.out))
