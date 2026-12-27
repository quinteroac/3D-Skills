"""Fast local regressions. Run python3 -m unittest discover -s tests from this skill."""

from pathlib import Path
import os
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from contacts import bake, sample
from local_comfy import Local
from prepare import recipe


class LocalTests(unittest.TestCase):
    def test_only_loopback(self):
        for url in (
            "http://127.0.0.1:8188@remote.invalid",
            "https://remote.invalid",
            "http://localhost:8199/next",
            "http://192.168.1.20:8080",
            "http://localhost:0",
        ):
            with patch.dict(os.environ, COMFY_URL=url), self.assertRaises(ValueError):
                Local()
        with (
            patch.dict(os.environ, COMFY_URL="http://localhost:18271", HTTP_PROXY="http://remote.invalid"),
            patch("http.client.HTTPConnection") as conn,
        ):
            conn.return_value.getresponse.return_value.status = 302
            conn.return_value.getresponse.return_value.read.return_value = b""
            with self.assertRaises(ValueError):
                Local().request("/system_stats")
            conn.assert_called_once_with("127.0.0.1", 18271, timeout=30)

    def test_noncore_node_rejected(self):
        with patch.dict(os.environ, COMFY_URL="http://localhost:8188"):
            client = Local()
        with patch.object(client, "request", return_value={"LoadImage": {"python_module": "unknown"}}):
            with self.assertRaisesRegex(ValueError, "non-core"):
                client.graph("plate")

    def test_manual_edits_survive(self):
        with TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            Image.new("RGB", (20, 20), "white").save(root / "source.png")
            steps = [
                dict(
                    mode="polygon", image="source.png", out="mask.png", keep=["5,5", "15,5", "15,15", "5,15"]
                ),
                dict(mode="cut", image="source.png", out="piece.png", mask="mask.png", grow=1),
            ]
            recipe(root, steps)
            with Image.open(root / "piece.png") as im:
                self.assertEqual(im.size, (17, 17))
            with patch("prepare.prepare") as run:
                recipe(root, steps)
                run.assert_not_called()
            (root / "piece.png").write_bytes(b"manual")
            with self.assertRaisesRegex(ValueError, "Preserving"):
                recipe(root, steps)
            self.assertEqual((root / "piece.png").read_bytes(), b"manual")


class ContactTests(unittest.TestCase):
    def setUp(self):
        self.bones = {
            "base": {"at": [0, 0]},
            "elbow": {"at": [10, 0], "parent": "base"},
            "tip": {"at": [10, 10], "parent": "elbow"},
            "target": {"at": [12, 10]},
        }
        self.contact = {"source": "tip", "target": "target", "maintain_offset": True}

    def test_moving_offset(self):
        curves, errors = bake(
            self.bones, [{"bone": "target", "roll": {"wave": [[20, 1]]}}], [self.contact], 2, 24, True
        )
        self.assertLess(errors["tip"], 1e-6)
        roll = next(tr["roll"] for tr in curves if tr["bone"] == "base")
        self.assertNotAlmostEqual(sample(roll, 0, 2), sample(roll, 0.5, 2))
        self.assertAlmostEqual(sample(roll, 0, 2), sample(roll, 2, 2))

    def test_unreachable_and_release(self):
        motion = [{"bone": "target", "x": 100}]
        with self.assertRaisesRegex(ValueError, "Unreachable"):
            bake(self.bones, motion, [self.contact], 1, 24, False)
        bake(self.bones, motion, [dict(self.contact, influence=0)], 1, 24, False)

    def test_planar_limit(self):
        with self.assertRaisesRegex(ValueError, "x/y/roll"):
            bake(self.bones, [{"bone": "base", "yaw": 30}], [self.contact], 1, 24, True)


if __name__ == "__main__":
    unittest.main()
