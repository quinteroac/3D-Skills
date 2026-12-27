"""Track an unparented control in a local reference (ordered PNG frames), using optical flow."""

import argparse
import json
from pathlib import Path

import cv2
import numpy as np


def measure(folder, start, max_error):
    files = sorted(folder.glob("*.png"))
    if len(files) < 3:
        raise ValueError("Supply at least three zero-padded PNGs")
    pts = np.array(start, dtype=np.float32).reshape(1, 1, 2)
    path = []
    prev = None
    for file in files:
        frame = cv2.imread(str(file), cv2.IMREAD_GRAYSCALE)
        if frame is None:
            raise ValueError(f"Unreadable image {file}")
        if prev is not None:
            if frame.shape != prev.shape:
                raise ValueError(f"Resolution changed at {file}")
            moved, valid, _ = cv2.calcOpticalFlowPyrLK(prev, frame, pts, None)
            back, valid_back, _ = cv2.calcOpticalFlowPyrLK(frame, prev, moved, None)
            if not valid.all() or not valid_back.all() or np.linalg.norm(back - pts) > max_error:
                raise ValueError(f"Lost point at {file}. Split at occlusions or use a clearer landmark.")
            pts = moved
        x, y = pts[0, 0]
        if not (0 <= x < frame.shape[1] and 0 <= y < frame.shape[0]):
            raise ValueError(f"Point outside {file}")
        path.append([float(x), float(y)])
        prev = frame
    return np.array(path) - path[0]


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("frames", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--bone", required=True)
    p.add_argument("--at", type=float, nargs=2, required=True)
    p.add_argument("--seconds", type=float, required=True)
    p.add_argument("--max-error", type=float, default=2.0)
    p.add_argument("--loop", action="store_true")
    a = p.parse_args()
    offsets = measure(a.frames, a.at, a.max_error)
    if a.loop:
        if np.linalg.norm(offsets[-1]) > a.max_error:
            p.error("Reference loop does not close. Include a matching final frame.")
        offsets -= np.linspace(0, 1, len(offsets))[:, None] * offsets[-1]
    t = np.linspace(0, a.seconds, len(offsets))
    tr = {"bone": a.bone}
    for i, k in enumerate(("x", "y")):
        tr[k] = {"keys": np.column_stack((t, offsets[:, i])).tolist(), "ease": False}
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps([tr], indent=2))
