---
name: illustration-to-interactive-scene
description: Build a local interactive 2.5D scene from an illustration for a visual novel or point-and-click game. Separate illustrated actors and props with local ComfyUI, rig synchronized poses and two-link contacts in Blender, then deliver a packed .blend, animated GLB, offline web viewer and Godot 4 project. Use for a pair dancing, holding hands, exchanging a clue, shared props, loops with choices, or “escena interactiva con dos personajes”, “animar un encuentro en Blender”, “contactos IK”, “todo local con ComfyUI”. For an isolated dialogue portrait, prefer illustration-to-game-character.
---

# Illustration to interactive scene

Build a playable shot. Use one master canvas, a rig per actor or prop, and one animation clock. The shared Blender builder assembles these into one armature with separate bone trees. Work in a project directory outside the skill. Run commands below from the directory containing this SKILL.md, with an absolute project path in `P`.

## Local preflight

Use an installed Python 3.10+ with Pillow and Blender 5. Run the tools with Python explicitly. Do not invoke the shared helpers via their uv shebangs. Keep models, imagery, code, fonts and playback local. Never substitute a cloud API, install a missing model, or fetch a dependency during production.

```bash
export UV_OFFLINE=1 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1
python3 tools/doctor.py
```

The tools use the `blender` command or, on a Mac, the application. `BLENDER=/path` chooses another.

For image work see [local layers](references/layers.md). Require only the workflows you will run, e.g. `python3 tools/doctor.py --require segment edit`. A prepared project rebuilds with ComfyUI stopped. The HTML includes its player. Godot, Node, a browser, OpenCV, NumPy and SciPy are optional for the core build. The skill itself supplies no language model.

## Build the requested shot

1. Inspect the master and its dimensions, identify actors, contact points, hidden regions, layer order and playable choices. Preserve the source. Use `python3 tools/grid.py "$P/source/master.png" "$P/grid.jpg" --px` to measure pivots. Choose a fixed view. For large turns or crossings where front/back order changes, plan a second set of layers or a separate shot.
2. Make a clean background and independent RGBA parts. Use [local layers](references/layers.md) for SAM3 points, hand masks, Klein edits, plate compositing and replayable recipes. Review each generated plate. Restore pixels that will be revealed by motion. A cut-out needs its matching placement JSON.
3. Write `$P/scene.json` and the rigs using [scene format](references/scene.md). Place real pivots, model each forearm and upper arm separately, and use a shared target for a two-person contact. Author states, choices, events, transitions and either procedural tracks, measured poses or [tracked motion](references/motion.md). Use [puppet controls](references/puppet.md) for mesh weights, shape keys and optional face and spring controls.
4. Run the build. Use `--prepare` on the first command only if you authored an assets recipe. Resolve validation errors at their source. Build in a fresh project before replacing hand-edited exports.
```bash
python3 tools/scene.py "$P" --check-only
python3 tools/scene.py "$P" --samples 6
```
5. Inspect `validation/contact_sheet.png`, compare the initial pose with the source and inspect extreme poses and transitions. Check hands, shoulders, edges, floating feet, clipping and layer order. Check `validation/report.json` for Blender and GLB contact errors. Play each route in `preview/index.html`, including the return from one-shots. Follow [runtime and review](references/runtime.md) for player controls, Godot and frame export. Fix defects and rebuild. State what was tested and what remains unverified.
6. Deliver the playable HTML, packed Blender file, GLB with both JSON files, Godot folder and a review still. Keep sources, rigs and the recipe so future changes can be made locally.

## Reproducible smoke test

With a new project path, `python3 examples/starter.py "$P"` writes a two-person ballroom scene with its source drawing, rigs and three states. Run the build above. Select “Seguir el vals”, then “Examinar el anillo”. Check for one `sello_familiar` cue and a return to the invitation. This fixture uses no inference. Use it to test the toolchain, never in place of the user's picture.
