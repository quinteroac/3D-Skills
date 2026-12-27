# Motion sources

Use procedural waves or keys for most shots. The full channel syntax is in [puppet.md](puppet.md). A local pose edit can serve as a guide. Generate the alternate pose with prepare.py edit, measure the change in the target joint using grid.py --px and key the *displacement*, in master pixels, on an independent control bone. For a 2 second lift and return:

```json
{"bone":"room.guide","x":{"keys":[[0,0],[1,12],[2,0]]},"y":{"keys":[[0,0],[1,-28],[2,0]]}}
```

Use a shared guide and opposite bend signs to coordinate two arms. For a long lock of hair, chain several pivots and bind a mesh to those bones, then set a spring with a constrained limit. Runtime springs do not appear in rendered Blender frames. To match secondary motion in all outputs, author delayed roll waves on the leaf bones instead.

## Existing local motion reference

For a short fixed-camera take, extract a local video to a fresh folder. Use a reference aligned to the master canvas. Do not pass URLs or playlists. If necessary register and crop the reference before tracking.

```bash
mkdir -p "$P/ref_frames"
ffmpeg -v error -protocol_whitelist file -i "$P/source/reference.mp4" -vf fps=24 "$P/ref_frames/%06d.png"
python3 tools/track_motion.py "$P/ref_frames" "$P/motion/guide.json" --at 480 251 --bone hall.guide --seconds 3 --loop
```

Use an installed interpreter with OpenCV and NumPy. PNG names sort lexicographically. Choose a textured corner that stays visible. The tracker uses forward/backward Lucas-Kanade optical flow, refuses inconsistent estimates and rescales time to the requested duration. For loops include the closing frame. Only a small residual (default two pixels) is distributed over the clip. Review the resulting x/y keys against the footage. Smooth noisy sections or replace them with hand keys. The method follows a selected point, not a full body. For multiple points concatenate their track arrays. Put `"motion":"motion/guide.json"` on the state and remove duplicate procedural tracks. Use root-level guide bones so screen motion equals local translation. Video generation is optional and independent of the skill.
