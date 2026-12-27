# Review and delivery

The scene command replaces generated files in build, export, preview and validation. Keep edited projects in separate folders. Rebuild from scene.json, rigs and layers. The packed export/scene.blend contains meshes, editable sampled actions and an orthographic camera. The glTF uses embedded PNGs. Ship scene.glb, scene.json (puppet metadata) and game.json (state machine) together. A generic glTF player will need explicit transparency order, clip selection and event logic.

## Validate

- `--check-only` parses assets and tracks without launching Blender. The default build measures the error in pixels on fully locked contact frames and checks loop endpoints in Blender. check.py independently reads embedded GLB channels and samples planar contacts at the source fps. It assumes the shared builder's axis conventions, FLOAT data and transform-only contact chains.
- `--samples 6` renders six stills per state. Compare validation/contact_sheet.png and the master. A difference image and mean RGB change are available when source/master.png exists. Motion, alpha and filtering affect this number. A blank still, bad contact, missing animation or invalid GLB stops the build. Check clipping, texture folds, spring limits, silhouettes and contact during fades visually. This is not a collision simulator.
- Recheck already exported data using `python3 tools/check.py "$P" --samples 6` with the original sample count. `--samples 0` skips new stills. Do not use old stills after a no-render build.

## Web

Open preview/index.html directly in a WebGL2 browser. Its CSP allows only embedded data and blobs for resources. Try choices, speed, zoom, pausing, stepping, skeleton and physics. Inspect at desktop and phone sizes. For automated Chrome with an NVIDIA driver use headless mode and `--use-angle=gl-egl` if the software backend is unavailable.

```js
const s = window.interactiveScene;
s.play("vals", .2);
s.pause(true);
s.seek(.75);
s.puppet.lookAt(.3, 0);
window.addEventListener("scene-event", e => console.log(e.detail.id));
```

Seeking pauses and does not emit crossed cues. Use puppet.expression, puppet.say, puppet.offset, puppet.springsOn for extra controls. Set the actor's talk mapping in runtime before using speech. Real-time springs do not rewind on seek. For strict comparisons disable them. After changing viewer.js or puppet.js, rebuild with an existing local three 0.188.0 and esbuild 0.28.2 installation. Run `esbuild tools/web/viewer.js --bundle --minify --format=iife --legal-comments=eof --outfile=tools/web/viewer.min.js`. Keep THREE-LICENSE.txt in the packaged page. No JavaScript tooling is needed for normal builds.

## Godot

Open export/godot/project.godot with Godot 4.4+ and let the editor import the GLB. Or run `godot --headless --path "$P/export/godot" --import`, then `godot --path "$P/export/godot"`. Test the routes and check the log. Building the project files alone does not test the engine. In the host game connect cue(id, data), call play_state(id, fade), and set speed or paused. Keep the two JSON files in export presets as non-resource files. The sample uses res:// paths. Update these paths if embedding in a subdirectory.

## Sprites and video

```bash
blender -b --offline-mode --disable-autoexec "$P/export/scene.blend" --python-exit-code 1 --python tools/blender/frames.py -- --clip vals --size 540 --fps 24 --out "$P/frames/vals" --webm
```

Use a fresh output prefix. Remove --webm for just PNGs. Video needs a local ffmpeg with VP9. Blender frames include the backdrop if present. Hide it for transparent sprites.
