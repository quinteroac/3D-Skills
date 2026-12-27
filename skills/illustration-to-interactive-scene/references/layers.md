# Local layers and occlusion repair

## Offline setup

Prefer a local core-only ComfyUI instance. For example, from its own installation and activated environment, with models already on disk:

```bash
HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 python main.py --listen 127.0.0.1 --port 8188 --offline --disable-all-custom-nodes
```

Use a separate port for an isolated instance if another server is already running. Set `COMFY_URL=http://127.0.0.1:PORT` on the skill commands. The transport accepts only localhost or 127.0.0.1 with an explicit port, always connects to IPv4 loopback, ignores proxy settings, rejects redirects and checks node modules before uploads. The normalized inputs remain under ComfyUI input/interactive-scene. Outputs use PreviewImage. The tool never frees other users' models, interrupts a queue or starts an installer. Jobs are sequential. A timeout leaves the server job alone, check its status before retrying.

Use a trusted local installation. Connecting to a local server cannot isolate arbitrary third-party plugins or control an agent's own connection. For a strict air gap, disconnect external networking while keeping loopback enabled, disable custom nodes and run the scripts directly or via a local agent. The skill's three API graphs use only core nodes. Do not run unknown workflows.

| Mode | Installed files selected by the template |
|---|---|
| polygon, cut | Pillow, no server |
| plate | core ComfyUI, no weights |
| segment | diffusion_models/sam3.1_multiplex_fp16.safetensors |
| edit | diffusion_models/flux-2-klein-base-4b.safetensors, text_encoders/qwen_3_4b.safetensors, vae/flux2-vae.safetensors |

`doctor.py --require segment edit plate` verifies the node modules and loader lists. It does not infer. Model names come from workflows/*.json. For equivalent local weights under another subfolder use their exact loader names in the templates, then test inference. Without the models use hand masks and supplied plates. Never send the source to a remote service.

## Make and check each layer

Use a full-canvas single-frame PNG. Inspect a labelled grid. Adjust the following coordinates to visible pixels, with positive points in one subject and negative points in neighbouring objects. All paths below use the project root defined in SKILL.md.

```bash
T=tools/prepare.py
python3 "$T" segment "$P/source/master.png" "$P/masks/actor.png" --keep 328,263 343,167 --drop 630,170
python3 "$T" cut "$P/source/master.png" "$P/layers/actor.png" --mask "$P/masks/actor.png"
python3 "$T" edit "$P/source/master.png" "$P/poses/clean.png" --prompt "Remove both dancers. Continue the arches, window and floor. Keep the same perspective, light and linework." --seed 42
python3 "$T" plate "$P/source/master.png" "$P/poses/room.png" --mask "$P/masks/both.png" --plate "$P/poses/clean.png"
python3 "$T" cut "$P/poses/room.png" "$P/layers/room.png"
```

Create masks/both.png first, for instance combine white silhouettes with Pillow ImageChops.lighter. White replaces or keeps a region, black preserves or removes it respectively. Use 8-bit grayscale masks, read from the red channel. Inspect borders at native resolution. Use --grow 3 on plate or edit to extend the repair mask under the foreground and avoid a fringe. Negative values erode. Leave the cut mask unchanged. The edit graph conditions Klein on the whole source. Passing `--mask` to edit composites the result in that region only. This is masked compositing after image editing. It cannot guarantee that a model has drawn the hidden surface correctly. Compare the result, try a precise crop, or use a hand-painted patch.

To uncover a shoulder, edit the hand away and extract the completed shoulder from that result. Extract the moving hand separately from the original. Apply this back-to-front for each joint that reveals hidden material. Keep painted overlaps under the pivots. Section a silhouette into independently bound parts before animation. Leave static scenery in one clean plate.

For manual selections use `polygon image.png mask.png --keep 10,20 38,12 52,37` with prepare.py. For color keying, eye and mouth grids or patch repair use the shared key.py, eyes.py, mouth.py and patch.py with an installed Python containing NumPy, SciPy and Pillow. Run each via `python3 tools/NAME.py --help`. grid.py, mask.py and zoom.py use Pillow. Shared tools that take normalized fractions label them in their help.

## Test the complete local path

In a fresh folder run `python3 examples/comfy_smoke.py "$P"` and `python3 tools/scene.py "$P" --prepare`. This example uses SAM3 to isolate a moon, Klein to recolor it, a clean plate to replace the background, then Blender to animate the result. Check the four samples for a residual outline and the mask for spill. With the cached outputs present the same command should work with ComfyUI stopped.

## Replay

Add an ordered `assets` list in scene.json. Fields mirror the prepare.py flags, with local paths and arrays of point strings. Use unique output PNGs. Example:

```json
[
  {"mode":"segment","image":"source/master.png","out":"masks/hand.png","keep":["479,251"],"drop":["433,278"]},
  {"mode":"cut","image":"source/master.png","mask":"masks/hand.png","out":"layers/hand.png"},
  {"mode":"edit","image":"source/master.png","mask":"masks/hand.png","out":"poses/below.png","prompt":"Reconstruct the fabric behind the hand."}
]
```

Run `python3 tools/scene.py "$P" --prepare --check-only`. The cache records SHA-256 of inputs, parameters, templates and outputs under build/assets.json. Set a different seed or output path after a model change under the same filename. Hand-edited outputs are protected. Remove the relevant recipe step to keep a manual correction. Standalone prepare.py writes its named output directly. Omit --prepare to reuse existing layers without opening a connection.
