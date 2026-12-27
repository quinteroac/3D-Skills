"""Chrome or Chromium without a window, driven through its DevTools protocol (standard library only). Used by shot.py and film.py."""
import base64, json, os, secrets, shutil, socket, struct, subprocess, sys, tempfile, time, urllib.request
NAMES = ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "chrome", "microsoft-edge", *(f"/Applications/{n}.app/Contents/MacOS/{n}" for n in ("Google Chrome", "Chromium", "Microsoft Edge")))      # commands, and the applications of a Mac


class Tab:                                                                # the few lines of WebSocket that the DevTools protocol needs
    def __init__(self, url):
        host, path = url[5:].split("/", 1); h, port = host.split(":"); self.s = socket.create_connection((h, int(port)), 60); self.b = b""; self.n = 0; self.log = []
        self.s.sendall(f"GET /{path} HTTP/1.1\r\nHost: {host}\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Key: {base64.b64encode(secrets.token_bytes(16)).decode()}\r\nSec-WebSocket-Version: 13\r\n\r\n".encode())
        while b"\r\n\r\n" not in self.b: self.b += self.s.recv(4096)
        self.b = self.b.split(b"\r\n\r\n", 1)[1]

    def take(self, n):
        while len(self.b) < n:
            d = self.s.recv(1 << 20)
            if not d: raise SystemExit("Chrome closed the connection")
            self.b += d
        r, self.b = self.b[:n], self.b[n:]; return r

    def message(self):
        out = b""
        while True:
            x, y = self.take(2); n = y & 127; n = struct.unpack(">H", self.take(2))[0] if n == 126 else struct.unpack(">Q", self.take(8))[0] if n == 127 else n; out += self.take(n)
            if x & 128: return json.loads(out) if x & 15 in (0, 1) else {}

    def __call__(self, method, **params):
        self.n += 1; d = json.dumps({"id": self.n, "method": method, "params": params}).encode(); k = secrets.token_bytes(4); n = len(d); self.s.sendall(bytes([129]) + (bytes([128 | n]) if n < 126 else bytes([254]) + struct.pack(">H", n) if n < 65536 else bytes([255]) + struct.pack(">Q", n)) + k + bytes(c ^ k[i % 4] for i, c in enumerate(d)))
        while True:
            m = self.message()
            if m.get("method") == "Runtime.exceptionThrown": self.log.append(m["params"]["exceptionDetails"].get("exception", {}).get("description", "error"))
            if m.get("method") == "Runtime.consoleAPICalled" and m["params"]["type"] in ("error", "warning"): self.log.append(m["params"]["type"] + ": " + " ".join(str(q.get("value", q.get("description", ""))) for q in m["params"]["args"]))
            if m.get("id") == self.n:
                if "error" in m: raise SystemExit(f"{method}: {m['error']}")
                return m["result"]


class Chrome:
    """with Chrome(1280, 720) as tab: tab("Page.navigate", url=...)      CHROME=/path chooses the program"""
    def __init__(self, W, H, gpu=False, scale=1): self.W, self.H, self.gpu, self.scale = W, H, gpu, scale

    def __enter__(self):
        exe = os.environ.get("CHROME") or next((shutil.which(x) for x in NAMES if shutil.which(x)), None)
        if not exe: raise SystemExit("no Chrome or Chromium found; set CHROME=/path")
        self.tmp = tempfile.mkdtemp(prefix="shot_"); flags = ["--ignore-gpu-blocklist", "--use-angle=" + ("metal" if sys.platform == "darwin" else "gl-egl")] if self.gpu else ["--use-angle=swiftshader", "--enable-unsafe-swiftshader"]
        self.pr = subprocess.Popen([exe, "--headless=new", "--no-first-run", "--remote-debugging-port=0", f"--user-data-dir={self.tmp}", f"--window-size={self.W},{self.H}", *flags, "about:blank"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            f = os.path.join(self.tmp, "DevToolsActivePort"); t0 = time.time()
            while not os.path.exists(f) or len(open(f).read().split()) < 2:
                if time.time() - t0 > 30: raise SystemExit("Chrome did not start")
                time.sleep(.05)
            port = open(f).read().split()[0]; tab = Tab(next(q for q in json.load(urllib.request.urlopen(f"http://127.0.0.1:{port}/json")) if q["type"] == "page")["webSocketDebuggerUrl"]); tab("Page.enable"); tab("Runtime.enable"); tab("Emulation.setDeviceMetricsOverride", width=self.W, height=self.H, deviceScaleFactor=self.scale, mobile=False)
            tab.js = lambda e: tab("Runtime.evaluate", expression=e, returnByValue=True, awaitPromise=True)["result"].get("value"); return tab
        except BaseException: self.__exit__(); raise

    def __exit__(self, *_):
        self.pr.terminate()
        try: self.pr.wait(10)
        except subprocess.TimeoutExpired: self.pr.kill(); self.pr.wait()
        shutil.rmtree(self.tmp, ignore_errors=True)
