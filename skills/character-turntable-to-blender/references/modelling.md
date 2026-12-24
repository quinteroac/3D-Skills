# Modelling with charkit

`tools/blender/charkit.py` builds meshes from numbers. Metres, Z up, floor at 0, the character faces -Y and its left side is +X (`.L`). A `Part` is vertices + faces + UV + material index; combine parts with `join`, `sym` or lists, then `add()` them as one Blender object.

## Measuring

1. **Choose the height** (the user's, or a plausible one: say which) and set `K = height / pixels from soles to top`, `FLOOR` = row of the soles, `CX` = column of the body axis in `ref/front.png`. Then `px(column)` and `pz(row)` turn pixels into X and Z.
2. **Everything visible from the front** (hem heights, belt, pockets, clips, strap widths, stripes) comes from pixels of `front.png` or `back.png`. They are far more precise than the scan.
3. **Depth and body thickness** come from `slices.py` and from the side views.
4. **Hidden parts** (legs under a skirt, torso under hair) are interpolated between visible sections.

Zoom into the keyframe when you read coordinates: crop a region, enlarge it 2x and convert back.

## Order

Legs and feet, torso, arms, hands, head and face, headwear, hair from back to front, garments from the inside out, trims, accessories. Preview each one against the picture before the next.

## Functions

| Need | Function |
|---|---|
| Legs, torso, neck, anything with changing sections | `loft([(z, x, y, half width, half depth), ...], seg, p, steps, cap)`; `p` > 2 makes it boxier |
| Arms, sleeves, straps of round section, tails | `tube(path, ra, rb, up, seg, p)`; radii can be lists |
| Skirts, bibs, capes, bands: any grid of points | `sheet(P[rows, cols, 3], close, cap)` |
| Hair locks | `lock(path, width, thick, up, root, tip, belly, blunt)`; `blunt=True` for straight-cut fringes |
| Frills | `ruffle(base, out, normal, length, amp, waves)` along any edge |
| Prints and badges on a surface | `badge(outline, centre, size, surf)` with `heart2d`, `star2d`, `flower2d`, `ellipse2d`, `rect2d` |
| Solid brooches, buttons, buckles | `medal(outline, size)` + `put(part, point, normal)` |
| Straps that lie on the body | `strap(path, width, surf)` |
| Seams and folds | `seam(path, r)` |
| Place something on a finished part | `Surface(part).front(x, z, off)` or `.near(point, off, out)` returns point and normal |
| Hands, ears, noses: overlapping shapes into one skin | `fuse(name, parts, voxel, mats)` |
| Smooth paths and tables | `curve(points, n)`, `table(rows, x)`, `smooth(x, a, b)` |
| Cel material, optional texture and expressions | `toon(name, color, shade, tex, threshold, gloss, mixes=[(image, "prop")])` |
| Line art | `outline(obj, width, color)`, after every other modifier |
| Scene | `reset()`, `stage()`, `camera()` |

## What makes it look right

- **Reproduce the drawing, not the anatomy.** Head size, leg length and eye height come from the keyframe.
- **Head**: one smooth shell. The texture carries eyes, nose and mouth; the mesh only needs the jaw, the cheek line and a small nose bump for the profile. Project the face from the front (UV from X and Z), using the chin row printed by `faceplate.py`.
- **Hair**: a scalp shell plus separate locks. Start every lock under the hat or scalp, never flush with its edge, or its square end shows. Give locks different widths and lengths. Build long tails from 6-10 strands around one path, plus thin accent strands lifted a few millimetres so that they do not sink into the others.
- **Garments** sit 2-6 mm over the body. Overlapping layers need at least 2 mm between them. `off`, `grow` and `gap` arguments are for that.
- **Straps and ribbons** must end inside something. Follow the path past the edge it disappears behind.
- **Line widths**: about .0016 for the body and clothes, .0010 for small items, .0004 for nails. The outline inflates thin parts, so a seam needs a radius near .0002.
- **Shade colours**: a hue shift, not just darker (skin to rose, white to lavender, blue to indigo).
- `transport()` gives stable frames along a path that turns back on itself. `frames()` flips there.

## Correcting from numbers

`compare.py` prints ten width differences from top to feet as a percentage of the height. `+2.0` in the sixth tenth with a height of 1.62 m means the model is 3.2 cm too wide around there: narrow those stations by 1.6 cm per side. Two rounds normally bring the front and sides to .88-.90. Check a shift value above 5 px first; it means the axis is off, not the width.
