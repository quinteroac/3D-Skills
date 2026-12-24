#!/usr/bin/env -S uv run -q --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["numpy", "pillow"]
# ///
"""H3 dejó un brillo suelto en la mejilla al cerrar la boca: se iguala al tono de piel, sin tocar las líneas oscuras."""
import numpy as np
from PIL import Image
P = "ref/pose_b_sonrisa_verde.png"; a = np.asarray(Image.open(P).convert("RGB"), np.float32).copy(); x0, y0, x1, y1 = 892, 1124, 946, 1180; z = a[y0:y1, x0:x1]
piel = np.median(a[1140:1160, 850:885].reshape(-1, 3), 0); h, w = z.shape[:2]; X, Y = np.meshgrid(np.arange(w), np.arange(h)); borde = np.clip(np.minimum(np.minimum(X, w - 1 - X), np.minimum(Y, h - 1 - Y)) / 4, 0, 1)
claro = np.clip((z.mean(-1) - piel.mean()) / 6, 0, 1) * borde; a[y0:y1, x0:x1] = z + (piel - z) * claro[..., None]; Image.fromarray(a.clip(0, 255).astype(np.uint8)).save(P); print("piel", piel, "píxeles", int((claro > .1).sum()))
