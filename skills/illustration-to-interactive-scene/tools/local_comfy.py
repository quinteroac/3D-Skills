"""Small loopback-only transport for the three bundled ComfyUI API graphs."""

import hashlib
import http.client
import json
import os
from pathlib import Path
import re
import time
from urllib.parse import urlencode
import uuid

WORKFLOWS = Path(__file__).resolve().parents[1] / "workflows"
MODULES = {
    "nodes": "LoadImage LoadImageMask PreviewImage UNETLoader CLIPLoader VAELoader CLIPTextEncode VAEEncode VAEDecode",
    "comfy_extras.nodes_mask": "MaskToImage ImageCompositeMasked",
    "comfy_extras.nodes_sam3": "SAM3_Detect",
    "comfy_extras.nodes_edit_model": "ReferenceLatent",
    "comfy_extras.nodes_flux": "EmptyFlux2LatentImage Flux2Scheduler",
    "comfy_extras.nodes_custom_sampler": "KSamplerSelect RandomNoise CFGGuider SamplerCustomAdvanced",
}
ALLOWED = {node: mod for mod, names in MODULES.items() for node in names.split()}


class Local:
    def __init__(self):
        url = os.environ.get("COMFY_URL", "http://127.0.0.1:8188")
        match = re.fullmatch(r"http://(?:127\.0\.0\.1|localhost):([0-9]{1,5})/?", url)
        if not match or not 1 <= int(match[1]) <= 65535:
            raise ValueError("COMFY_URL must be http://127.0.0.1:PORT or http://localhost:PORT")
        self.port = int(match[1])
        self.nodes = {}

    def request(self, path, body=None, mime="application/json", raw=False):
        # Never follow redirects, proxies or alternate DNS records for localhost.
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=30)
        try:
            conn.request("GET" if body is None else "POST", "/api" + path, body, {"Content-Type": mime})
            r = conn.getresponse()
            data = r.read()
            if r.status != 200:
                raise ValueError(f"ComfyUI {path}: HTTP {r.status} {data[:800]!r}")
            return data if raw else json.loads(data)
        finally:
            conn.close()

    def graph(self, name):
        if name not in ("segment", "edit", "plate"):
            raise ValueError("Unknown local workflow")
        graph = json.loads((WORKFLOWS / (name + ".json")).read_text())
        for node in graph.values():
            k = node["class_type"]
            if k not in ALLOWED:
                raise ValueError(f"Node outside local allowlist: {k}")
            if k not in self.nodes:
                self.nodes[k] = self.request("/object_info/" + k).get(k, {})
            info = self.nodes[k]
            if info.get("python_module") != ALLOWED[k]:
                raise ValueError(f"Missing or non-core node: {k}")
            for key in ("clip_name", "unet_name", "vae_name"):
                if key in node["inputs"]:
                    field = info["input"]["required"][key]
                    options = field[0] if isinstance(field[0], list) else field[1]["options"]
                    model = node["inputs"][key]
                    if not model.endswith(".safetensors") or model not in options:
                        raise ValueError(f"{name}: missing local {key} {model}")
        return graph

    def upload(self, data):
        boundary = uuid.uuid4().hex
        filename = hashlib.sha256(data).hexdigest() + ".png"
        form = (
            (
                f'--{boundary}\r\nContent-Disposition: form-data; name="subfolder"\r\n\r\ninteractive-scene\r\n'
                f'--{boundary}\r\nContent-Disposition: form-data; name="image"; filename="{filename}"\r\n'
                "Content-Type: image/png\r\n\r\n"
            ).encode()
            + data
            + f"\r\n--{boundary}--\r\n".encode()
        )
        r = self.request("/upload/image", form, "multipart/form-data; boundary=" + boundary)
        return r["subfolder"] + "/" + r["name"]

    def run(self, graph, params, timeout=1800):
        for node in graph.values():
            for key, v in node["inputs"].items():
                if isinstance(v, str) and v.startswith("$"):
                    node["inputs"][key] = params[v[1:]]
        pid = self.request("/prompt", json.dumps({"prompt": graph}).encode())["prompt_id"]
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            record = self.request("/history/" + pid).get(pid)
            if record:
                if record["status"]["status_str"] != "success":
                    raise ValueError("ComfyUI failed: " + str(record["status"])[-1500:])
                file = record["outputs"]["out"]["images"][0]
                return self.request(
                    "/view?" + urlencode({k: file[k] for k in ("filename", "subfolder", "type")}), raw=True
                )
            time.sleep(1)
        raise TimeoutError(f"Check local ComfyUI job {pid} before retrying")
