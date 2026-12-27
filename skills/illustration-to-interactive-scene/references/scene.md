# Scene format, version 1

All paths in scene.json **and rig files** are relative to the project root. Keep the drawing, layer coordinates, bone pivots and target points in the same master pixels. Right/down are positive. One pixel unit of z points toward the viewer. Ground is the canvas centre. The Blender camera is orthographic.

A minimal project with one foreground item and a background uses:

```json
{
  "version": 1, "title": "The letter", "resolution": [960,540],
  "fps": 24, "px_per_m": 400, "initial": "rest",
  "characters": [
    {"id":"room","bones":{"base":{"at":[480,270]}},
     "parts":[{"name":"plate","image":"layers/room.png","bones":["base"],"z":-5}]},
    {"id":"letter","bones":{"pivot":{"at":[530,285]}},
     "parts":[{"name":"paper","image":"layers/letter.png","bones":["pivot"],"z":2}]}
  ],
  "states": {
    "rest":{"seconds":2,"loop":true,
      "tracks":[{"bone":"letter.pivot","roll":{"wave":[[2,1,0]]}}],
      "choices":[{"text":"Read","to":"read"}]},
    "read":{"seconds":1,"next":"rest","fade":0.15,
      "tracks":[{"bone":"letter.pivot","y":{"keys":[[0,0],[0.5,-40],[1,0]]}}],
      "events":[{"at":0.5,"id":"letter_opened"}]}
  }
}
```

An actor may instead be `{"id":"ana","rig":"rigs/ana.json"}` where the file contains bones, parts and optionally clips. See the generated starter for a complete example. Actors can be scenery, objects or invisible guides without parts. Use short ASCII identifiers beginning with a letter, no double underscores. Define each parent before its children. Keep combined names under 56 characters. Every visible part needs an alpha PNG and a sibling JSON with `src` and `box`. Parts are sorted by increasing z, then declaration order. Give overlapping layers distinct depths for Blender. Runtimes use fixed draw order.

For details of bones, relief, grid density, shapes and wave/key channels read [puppet.md](puppet.md). Inside each rig use local names for parents, part bones and pull weights. Scene tracks and contact references use `actor.bone`. The exported names use `actor__bone`. The optional top-level runtime block uses **exported** names and is forwarded as-is. Shape names are global, so give facial shapes separate names per actor. Rigs do not import their own runtime settings automatically.

## Contacts

A two-link chain uses three pivots. For example add these bones to Ana, then bind the upper arm, forearm and hand to the respective bones.

```json
{
  "upper":{"at":[352,250]},
  "elbow":{"at":[400,307],"parent":"upper"},
  "hand":{"at":[480,251],"parent":"elbow"}
}
```

Add a target bone to the other actor or a neutral controller. It may be invisible. To keep Ana's hand on the moving guide:

```json
{"contacts":[{"type":"ik","source":"ana.hand","target":"room.guide","bend":-1,"influence":1,"tolerance":0.5}]}
```

- The solver rotates the two ancestors in the drawing plane. Use x, y and roll on both chains and their ancestors. Use pitch, yaw, scale and depth on unrelated bones. Keep runtime springs, look offsets and expressions off locked chains.
- `bend` is the sign of the rotation from upper arm to forearm in screen coordinates. Omit to infer it from a bent pose. Avoid straight elbows, overlapping pivots and targets outside the limb's reach. For two hands meeting, solve both toward a common guide. Never use a circular dependency.
- `offset:[dx,dy]` rotates with the target. `maintain_offset:true` adds the resting difference between pivots. Animate influence with a 0..1 track to release a contact. Only fully locked frames are measured. An explicit state contacts array replaces the scene array. Use [] to release all.
- The tool bakes IK into sampled local rotations before Blender export. The editable controls are the scene and rig JSON files. A changed target needs a rebuild. Contact checks cover the sampled poses, not arbitrary game-side offsets or crossfades.

## States

Each state becomes one action with the same id. Include at least one loop. Duration times fps must be integral and at least two frames. Make every loop close in pose and velocity. Include at least one nonzero bone track, even for an idle. For reusable local bone tracks use `"actions":{"ana":"wave"}` with equal-length rig clips. Put shapes and variants on the state. `motion` adds an external JSON track list. Additive channels sum. See [motion.md](motion.md).

Use `text`, `label`, `choices:[{"text":"...","to":"..."}]`, `events:[{"at":0.8,"id":"..."}]`, `expression`, and a destination `fade` in seconds. A one-shot can have `next` or hold its last pose. Put conditions, inventory and unlock persistence in the host game. Cues can fire each loop. Use an explicit transition action for precision where blended poses might separate.
