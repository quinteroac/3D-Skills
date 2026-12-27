"""Minimal ComfyUI HTTP client (standard library only).

Every other tool talks to ComfyUI through this file. Set COMFY_URL to point at another server.
COMFY_FRONT=1 puts the job at the front of the queue: useful for the quick ones while a long batch waits.
"""
import hashlib, json, os, time, uuid, urllib.error, urllib.parse, urllib.request

BASE = os.environ.get("COMFY_URL", "http://127.0.0.1:8188").rstrip("/")
SUBFOLDER = "short-film"                                              # where ComfyUI leaves the pictures of this skill
_info = {}


def _get(path):
    return json.load(urllib.request.urlopen(BASE + path, timeout=60))


def node_info(node):
    if node not in _info:
        d = _get("/object_info/" + urllib.parse.quote(node))
        if node not in d:
            raise SystemExit(f"ComfyUI at {BASE} has no node '{node}'. Update ComfyUI or install the pack that provides it.")
        _info[node] = d[node]
    return _info[node]


def options(node, field):
    spec = node_info(node)["input"]
    v = {**spec.get("required", {}), **spec.get("optional", {})}[field]
    return v[0] if isinstance(v[0], list) else v[1]["options"]


def pick(node, field, *wanted, avoid=()):
    """First installed file whose name contains every substring of one of `wanted` (tuples, in order of preference)."""
    have = options(node, field)
    for w in wanted:
        w = (w,) if isinstance(w, str) else w
        for h in have:
            low = h.lower()
            if all(s in low for s in w) and not any(a in low for a in avoid):
                return h
    raise SystemExit(f"No model for {node}.{field} matching {wanted}. Installed: {have}")


def upload(path, name=None):
    """Send a picture to ComfyUI's input folder. It goes to its own subfolder under a name tied to its content, so it can
    never replace a file somebody else keeps there (ComfyUI overwrites by name)."""
    data = open(path, "rb").read(); name = hashlib.sha1(data).hexdigest()[:10] + "_" + (name or os.path.basename(path))
    b = uuid.uuid4().hex; field = lambda k, v: f'--{b}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'
    body = (field("overwrite", "true") + field("subfolder", SUBFOLDER) + f'--{b}\r\nContent-Disposition: form-data; name="image"; filename="{name}"\r\n'
            f'Content-Type: application/octet-stream\r\n\r\n').encode() + data + f'\r\n--{b}--\r\n'.encode()
    r = urllib.request.Request(BASE + "/upload/image", body, {"Content-Type": f"multipart/form-data; boundary={b}"})
    d = json.load(urllib.request.urlopen(r))
    return (d.get("subfolder") + "/" if d.get("subfolder") else "") + d["name"]


class Graph(dict):
    """API-format graph. g.add("id", "ClassType", input=value, other=["id", slot])"""

    def add(self, _id, _cls, **inputs):
        self[_id] = {"class_type": _cls, "inputs": inputs}
        return [_id, 0]


def run(graph, timeout=7200):
    r = urllib.request.Request(BASE + "/prompt", json.dumps({"prompt": graph, "front": os.environ.get("COMFY_FRONT") == "1"}).encode(), {"Content-Type": "application/json"})
    try:
        pid = json.load(urllib.request.urlopen(r))["prompt_id"]
    except urllib.error.HTTPError as e:
        raise SystemExit("ComfyUI rejected the graph:\n" + e.read().decode()[:4000])
    t = time.time()
    while time.time() - t < timeout:
        h = _get("/history/" + pid)
        if pid in h and h[pid].get("status", {}).get("status_str"):
            st = h[pid]["status"]
            if st["status_str"] != "success":
                raise SystemExit("ComfyUI execution failed:\n" + json.dumps(st)[-4000:])
            print(f"[comfy] done in {time.time() - t:.0f}s", flush=True)
            return h[pid]["outputs"]
        time.sleep(1)
    raise SystemExit("ComfyUI timed out")


def files(outputs, node):
    return [x for v in outputs[node].values() if isinstance(v, list) for x in v if isinstance(x, dict) and "filename" in x]


def fetch(item, dst):
    q = urllib.parse.urlencode({k: item.get(k, "") for k in ("filename", "subfolder", "type")})
    os.makedirs(os.path.dirname(os.path.abspath(dst)), exist_ok=True)
    with open(dst, "wb") as f:
        f.write(urllib.request.urlopen(f"{BASE}/view?{q}").read())
    return dst


def free():
    """Unload the models ComfyUI keeps in VRAM. Do it before rendering in Blender on the same GPU."""
    r = urllib.request.Request(BASE + "/free", json.dumps({"unload_models": True, "free_memory": True}).encode(), {"Content-Type": "application/json"})
    urllib.request.urlopen(r).read()


def room(need=3000):
    """Before a render: megabytes of video memory left. If they are fewer than `need` and ComfyUI is only keeping models, with nothing to do, it lets them go;
    they load again by themselves the next time. Without this Blender crawls, or writes blank frames."""
    import subprocess, time
    def left():
        try: return min(int(q) for q in subprocess.run(["nvidia-smi", "--query-gpu=memory.free", "--format=csv,noheader,nounits"], capture_output=True, text=True).stdout.split())
        except (OSError, ValueError): return None
    mb = left()
    if mb is None or mb >= need: return mb
    try: q = json.loads(urllib.request.urlopen(BASE + "/queue", timeout=5).read()); busy = q["queue_running"] or q["queue_pending"]
    except (OSError, ValueError, KeyError): busy = None
    if busy: print(f"only {mb} MB of video memory are free and ComfyUI is working: the render will be slow, or wait for it"); return mb
    if busy is not None:
        free()
        for _ in range(20):
            if left() >= need: break
            time.sleep(.5)
    now = left(); print(f"video memory: {mb} MB were free, now {now}" + ("" if now >= need else ". Another program is using it: the render can be slow or come out blank; fewer processes (--jobs) help")); return now


if __name__ == "__main__":
    import sys
    if sys.argv[1:] == ["free"]: free(); print("VRAM released")
    elif sys.argv[1:] == ["room"]: room()
    else: print("usage: comfy.py free | room")
