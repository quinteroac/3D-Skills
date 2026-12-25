# Rig and physics

## Structure

```
detailed mesh  --Surface Deform-->  light proxy  --Cloth + pin group-->  bone (rigid weights)
```

Simulating the visible mesh is slow and folds frills into themselves. Instead, each soft item gets a proxy of a few hundred points (`PX_*`), the proxy is simulated, and the detailed mesh follows it. Everything invisible lives in one collection with `hide_render`.

1. **Rig**: `rig({name: (head, tail, parent, connected, deforms)})`; `.L` bones are mirrored. Put joints at the measured knee, elbow and wrist.
2. **Weights** are computed, not painted: `chain()` blends along a limb, `rigid()` for the head and accessories, `transfer()` for straps and belts from the garment below. Split left and right by the sign of X.
3. **Leg IK**: `ik_leg()` solves the pole angle numerically and returns the rest-pose error, which should be about a millimetre or less.
4. **Colliders** (`COL_*`): low-resolution copies of legs, torso, arms, hands and head, 2-3 mm larger. Give each cloth its own collection with only what it can touch: skirt = legs, torso, arms, hands. Tails = body, head and a rigid cone in place of the skirt. Ribbons = the skirt proxy.
5. **Proxies**: skirt = grid of 48-56 x 12-15 that runs a little past the hem; tail = closed tube of 8 sides and 18-32 rings, `springs=True` so that it keeps its volume; ribbon = strip of 4 x 16.
6. **Bind** with `bind(mesh, proxy)` at frame 1, in rest pose, before any animation exists.
7. **Animation**: start with 10-20 still frames in the rest pose. Finish with `bake(1, END)`; the cache is stored in memory and saved inside the `.blend`.

Modifier order: Armature or Surface Deform, then the outline last.

## Pin weights

The pin group decides everything. Measured on Blender 5.3 with a one-second full turn (`physcheck.py`, tails of 1 m, `pin_stiffness` 1):

| Weight on the free part | Tail swing in the turn | Look |
|---|---|---|
| 1 | 0 | glued to the bone |
| .42 | 1 cm | rigid |
| .30 | 4 cm | almost rigid |
| .20 | 10 cm | soft, returns at once |
| .10 | 40-77 cm | loose, large arcs |
| 0-.03 | 54-100 cm | no guide, loses its shape |

The response is very steep between .10 and .20, so tune in steps of .02. A gradient works best: stiff where it is attached, looser at the tip.

| Item | first 10-13 % | then, top -> tip | mass | tension / shear / bend | damp | air | gravity |
|---|---|---|---|---|---|---|---|
| Skirt | 1 | .19 -> .105 | .12 | 18 / 12 / 1.5 | 4 | 1.2 | .55 |
| Long tails | 1 | .26 -> .135 | .18 | 30 / 25 / 4 | 6 | 1.0 | .8 |
| Ribbons | 1 | .20 -> .105 | .10 | 20 / 15 / .8 | 4 | 1.5 | .7 |

Gravity below 1 keeps the drawn shape at rest. With these values the example swings 20-25 cm (tails), 21-24 cm (ribbons) and 6-10 cm (skirt), with 15 % stretch at most.

## Checking and tuning

```
blender -b x.blend --python-exit-code 1 --python physcheck.py
blender -b x.blend --python-exit-code 1 --python physcheck.py -- --only tail --rebake "s.mass=.25; s.bending_stiffness=6"
```

It compares every proxy with the same proxy without cloth, and prints swing per stretch of frames, the largest jump and the largest stretch with its frame. Run several `--rebake` variants at the same time (`blender -t 4` each) and choose from the numbers. Then look at a contact sheet:

```
blender -b x.blend --python-exit-code 1 --python frames.py -- --out /tmp/f --start 1 --end 264 --step 8 --res 405x720
```

- Swing near 0: pins too strong. Stretch above 20 %: more tension, or slightly higher weights near the root.
- **A large stretch or swing outside the turn is usually a limb inside the cloth**, not a bad setting. Move the pose: hang the arms a little further out, and take the hands in front of the skirt through an intermediate pose instead of straight across it.
- Trembling at rest: raise `damp`, or increase the gap between cloth and collider.

## Changing the animation later

The bake belongs to the animation. After changing keys, select any proxy and use Physics > Cloth > Cache > Delete All Bakes, then Bake All Dynamics; or from the shell:

```
blender -b x.blend --python-exit-code 1 --python-expr "import bpy; bpy.context.scene.frame_set(1); bpy.ops.ptcache.free_bake_all(); bpy.ops.ptcache.bake_all(bake=True); bpy.ops.wm.save_mainfile()"
```

For a longer animation, extend `point_cache.frame_end` of every cloth first (`charkit.bake(1, END)` does it).
