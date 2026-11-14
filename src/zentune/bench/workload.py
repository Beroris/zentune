"""The offline test workload: deterministic pages served from 127.0.0.1.

Real browsing spreads tabs over many sites, and Zen gives each site its own content
processes, so the workload uses ten made-up hostnames (zentune-site1.test ...) that
the benchmark profile resolves to 127.0.0.1 through ``network.dns.localDomains``.

Page types, all generated from a seed so every run gets byte-identical content:

* ``/article/<n>``  long article: text, ~20 images, a ~300 KB script bundle, a few
  timers like a typical news site.
* ``/app/<n>``      a live dashboard: a big table updated twice a second, a canvas
  chart drawn every animation frame, a 100 ms polling timer and a CSS animation.
  This is what keeps a background tab busy.
* ``/scroll``       a long mixed page used for the scrolling test.
* ``/video``        plays ``/media/clip`` (a user-supplied file, or one recorded in the
  browser by ``/make-media`` when none is given).
"""

from __future__ import annotations

import json
import random
import struct
import threading
import zlib
from functools import lru_cache
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

WORKLOAD_VERSION = "1"
# Each host must be its own *site* (scheme + registrable domain): "a.zentune.test" and
# "b.zentune.test" would share the site zentune.test and therefore share processes.
SITES = [f"zentune-site{i}.test" for i in range(1, 11)]

_WORDS = ("browser memory process render layout paint compositor tab frame script style image "
          "network cache thread worker event timer scroll input latency video decode commit "
          "garbage collector heap budget throttle background foreground session restore window "
          "workspace sidebar glance profile preference default measure sample median variance").split()


# ---- generated assets ----------------------------------------------------------------------

def _png(width: int, height: int, seed: int) -> bytes:
    """A blocky random-colour PNG: compresses like a photo-ish JPEG would transfer, but
    decodes to the full width*height*4 bytes in memory like any image."""
    rng = random.Random(seed)
    block = 8
    rows = []
    for _ in range(0, height, block):
        colors = [rng.randbytes(3) for _ in range(0, width, block)]
        row = b"\x00" + b"".join(c * block for c in colors)[: width * 3]
        rows.extend([row] * min(block, height - len(rows)))
    raw = b"".join(rows[:height])

    def chunk(tag: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(raw, 6)) + chunk(b"IEND", b"")


@lru_cache(maxsize=512)
def image(seed: int, kind: str) -> bytes:
    w, h = (1200, 700) if kind == "hero" else (800, 480)
    return _png(w, h, seed)


def _sentence(rng: random.Random, n: int) -> str:
    words = [rng.choice(_WORDS) for _ in range(n)]
    return " ".join(words).capitalize() + "."


@lru_cache(maxsize=64)
def bundle(seed: int) -> bytes:
    """~300 KB of script: many small modules, and an init that builds app state."""
    rng = random.Random(seed * 7919)
    parts = [f"// zentune workload bundle {seed}\n(function(){{\nconst registry = Object.create(null);\n"]
    for i in range(900):
        strings = ", ".join(json.dumps(_sentence(rng, 6)) for _ in range(3))
        parts.append(
            f"registry['m{i}'] = function(state){{ const labels = [{strings}];"
            f" let acc = {rng.randint(1, 999)}; for (let k = 0; k < labels.length; k++) "
            f"{{ acc = (acc * 31 + labels[k].length) % 1000003; }} state.push({{id: {i}, acc, labels}});"
            f" return acc; }};\n")
    parts.append("const state = []; for (const k in registry) registry[k](state);\n"
                 "window.__zentuneState = {state, cache: Array.from({length: 20000}, (_, i) => ({i, s: 'item' + i}))};\n"
                 "})();\n")
    return "".join(parts).encode()


# ---- pages -------------------------------------------------------------------------------------

_BASE_CSS = """
body{font:16px/1.55 system-ui,sans-serif;margin:0;color:#1d232b;background:#f6f7f9}
header{position:sticky;top:0;background:#14532d;color:#fff;padding:12px 24px;z-index:2}
main{max-width:860px;margin:0 auto;padding:24px;background:#fff;box-shadow:0 1px 6px rgba(0,0,0,.08)}
img{display:block;max-width:100%;height:auto;margin:18px 0;border-radius:6px}
.card{border:1px solid #dde2e8;border-radius:8px;padding:12px 16px;margin:14px 0;box-shadow:0 2px 8px rgba(0,0,0,.05)}
"""


def article(n: int) -> str:
    rng = random.Random(n)
    out = [f"<!doctype html><html lang=en><head><meta charset=utf-8><title>Article {n}</title>"
           f"<style>{_BASE_CSS}</style><script src='/static/bundle-{n % 10}.js' defer></script></head>"
           f"<body><header>ZenTune workload &middot; article {n}</header><main>"
           f"<h1>{_sentence(rng, 7)}</h1><img src='/img/{n}-0-hero.png' width=1200 height=700 alt=''>"]
    for p in range(140):
        out.append(f"<p>{' '.join(_sentence(rng, rng.randint(8, 20)) for _ in range(rng.randint(2, 5)))}</p>")
        if p % 7 == 3:
            out.append(f"<img src='/img/{n}-{p}-inline.png' width=800 height=480 loading=lazy alt=''>")
        if p % 25 == 10:
            out.append(f"<div class=card><b>Related</b><p>{_sentence(rng, 12)}</p></div>")
    out.append("</main><script>"
               # A rotating 'related stories' box and a scroll-depth tracker, like many sites.
               "let k=0;setInterval(()=>{const c=document.querySelector('.card b');"
               "if(c)c.textContent='Related '+(++k);},2000);"
               "addEventListener('scroll',()=>{window.__depth=scrollY;},{passive:true});"
               "</script></body></html>")
    return "".join(out)


def app(n: int) -> str:
    return f"""<!doctype html><html lang=en><head><meta charset=utf-8><title>Dashboard {n}</title>
<style>{_BASE_CSS}
table{{border-collapse:collapse;font-size:12px;width:100%}} td{{border:1px solid #e5e7eb;padding:2px 4px}}
.spin{{width:24px;height:24px;border:3px solid #ccc;border-top-color:#14532d;border-radius:50%;animation:s 1s linear infinite}}
@keyframes s{{to{{transform:rotate(360deg)}}}}
</style><script src='/static/bundle-{n % 10}.js' defer></script></head>
<body><header>ZenTune workload &middot; dashboard {n} <span class=spin style="display:inline-block;vertical-align:middle"></span></header>
<main><canvas id=c width=800 height=200></canvas><p id=status></p><table id=t></table></main>
<script>
const rows = 1000, cols = 8, t = document.getElementById('t');
for (let r = 0; r < rows; r++) {{ const tr = t.insertRow(); for (let c = 0; c < cols; c++) tr.insertCell().textContent = (r * c) % 97; }}
let tick = 0;
setInterval(() => {{ for (let i = 0; i < 20; i++) {{ const r = (tick * 37 + i * 101) % rows, c = i % cols;
  t.rows[r].cells[c].textContent = (tick + i) % 1000; }} tick++; }}, 500);
let polls = 0; setInterval(() => {{ let x = 0; for (let i = 0; i < 20000; i++) x += Math.sqrt(i * polls); polls++;
  document.getElementById('status').textContent = 'polls ' + polls + ' ' + (x | 0); }}, 100);
const ctx = document.getElementById('c').getContext('2d'); const pts = new Array(200).fill(100);
function draw(ts) {{ pts.shift(); pts.push(100 + 80 * Math.sin(ts / 300) * Math.cos(ts / 1700));
  ctx.clearRect(0, 0, 800, 200); ctx.beginPath(); pts.forEach((y, i) => ctx.lineTo(i * 4, y)); ctx.stroke();
  requestAnimationFrame(draw); }}
requestAnimationFrame(draw);
</script></body></html>"""


def scroll_page() -> str:
    rng = random.Random(4242)
    out = [f"<!doctype html><html lang=en><head><meta charset=utf-8><title>Scroll test</title>"
           f"<style>{_BASE_CSS} .grid{{display:grid;grid-template-columns:repeat(3,1fr);gap:12px}}</style></head>"
           "<body><header>ZenTune workload &middot; scrolling</header><main>"]
    for s in range(60):
        out.append(f"<h2>{_sentence(rng, 5)}</h2><p>{' '.join(_sentence(rng, 14) for _ in range(4))}</p>")
        if s % 3 == 0:
            out.append(f"<img src='/img/{9000 + s}-0-inline.png' width=800 height=480 alt=''>")
        if s % 4 == 1:
            out.append("<div class=grid>" + "".join(
                f"<div class=card>{_sentence(rng, 9)}</div>" for _ in range(6)) + "</div>")
    out.append("</main><script>"
               "window.__frames=[];window.__rec=false;"
               "function f(ts){if(window.__rec)window.__frames.push(ts);requestAnimationFrame(f);}"
               "requestAnimationFrame(f);</script></body></html>")
    return "".join(out)


VIDEO_PAGE = """<!doctype html><html lang=en><head><meta charset=utf-8><title>Video test</title>
<style>body{margin:0;background:#000}video{width:100vw;height:100vh;object-fit:contain}</style></head>
<body><video id=v src="/media/clip" loop muted playsinline preload=auto></video></body></html>"""

MAKE_MEDIA_PAGE = """<!doctype html><html lang=en><head><meta charset=utf-8><title>Recording test clip</title></head>
<body><canvas id=c width=1280 height=720></canvas><script>
window.recordClip = async function(seconds) {
  const c = document.getElementById('c'), ctx = c.getContext('2d');
  let running = true, frame = 0;
  (function draw() { if (!running) return; frame++;
    const g = ctx.createLinearGradient(0, 0, 1280, 720);
    g.addColorStop(0, `hsl(${frame % 360},70%,40%)`); g.addColorStop(1, `hsl(${(frame * 3) % 360},70%,60%)`);
    ctx.fillStyle = g; ctx.fillRect(0, 0, 1280, 720);
    for (let i = 0; i < 40; i++) { ctx.fillStyle = `hsl(${(i * 37 + frame) % 360},80%,50%)`;
      ctx.beginPath(); ctx.arc((i * 97 + frame * (i % 7 + 1)) % 1280, (i * 53 + frame * 2) % 720, 30 + i % 20, 0, 7); ctx.fill(); }
    ctx.fillStyle = '#fff'; ctx.font = '48px sans-serif'; ctx.fillText('ZenTune ' + frame, 40, 80);
    requestAnimationFrame(draw); })();
  const types = ['video/webm;codecs=vp9', 'video/webm;codecs=vp8', 'video/webm'];
  const type = types.find(t => MediaRecorder.isTypeSupported(t));
  const rec = new MediaRecorder(c.captureStream(30), {mimeType: type, videoBitsPerSecond: 6000000});
  const chunks = []; rec.ondataavailable = e => chunks.push(e.data);
  const stopped = new Promise(r => rec.onstop = r);
  rec.start(1000); await new Promise(r => setTimeout(r, seconds * 1000)); rec.stop(); await stopped; running = false;
  const blob = new Blob(chunks, {type});
  const resp = await fetch('/upload-media', {method: 'POST', body: blob});
  return {type, bytes: blob.size, ok: resp.ok};
};
</script></body></html>"""


# ---- server ----------------------------------------------------------------------------------------

class WorkloadServer:
    def __init__(self, media_dir: Path, video_file: Path | None = None) -> None:
        self.media_dir = media_dir
        self.media_dir.mkdir(parents=True, exist_ok=True)
        self.video_file = video_file
        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), self._handler())
        self.httpd.daemon_threads = True
        self.port = self.httpd.server_address[1]
        self._thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)

    def __enter__(self) -> "WorkloadServer":
        self._thread.start()
        return self

    def __exit__(self, *exc) -> None:
        self.httpd.shutdown()
        self.httpd.server_close()

    def url(self, site: int, path: str) -> str:
        return f"http://{SITES[site % len(SITES)]}:{self.port}{path}"

    @property
    def clip_path(self) -> Path | None:
        if self.video_file:
            return self.video_file
        p = self.media_dir / "clip.webm"
        return p if p.exists() else None

    def _handler(self):
        server = self

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, *args) -> None:  # keep the console quiet
                pass

            def _send(self, body: bytes, ctype: str, cache: bool = False) -> None:
                self.send_response(HTTPStatus.OK)
                self.send_header("Content-Type", ctype)
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Cache-Control", "max-age=3600" if cache else "no-cache")
                self.end_headers()
                if self.command != "HEAD":
                    self.wfile.write(body)

            def do_HEAD(self) -> None:
                self.do_GET()

            def do_GET(self) -> None:
                path = self.path.split("?", 1)[0]
                parts = path.strip("/").split("/")
                try:
                    if parts[0] == "article":
                        return self._send(article(int(parts[1])).encode(), "text/html; charset=utf-8")
                    if parts[0] == "app":
                        return self._send(app(int(parts[1])).encode(), "text/html; charset=utf-8")
                    if path == "/scroll":
                        return self._send(scroll_page().encode(), "text/html; charset=utf-8")
                    if path == "/video":
                        return self._send(VIDEO_PAGE.encode(), "text/html; charset=utf-8")
                    if path == "/make-media":
                        return self._send(MAKE_MEDIA_PAGE.encode(), "text/html; charset=utf-8")
                    if path == "/blank":
                        return self._send(b"<!doctype html><title>blank</title>", "text/html; charset=utf-8")
                    if parts[0] == "img":
                        seed_s, idx_s, kind = parts[1].removesuffix(".png").split("-")
                        return self._send(image(int(seed_s) * 1000 + int(idx_s), kind), "image/png", cache=True)
                    if parts[0] == "static" and parts[1].startswith("bundle-"):
                        n = int(parts[1].removeprefix("bundle-").removesuffix(".js"))
                        return self._send(bundle(n), "text/javascript", cache=True)
                    if path == "/media/clip" and server.clip_path:
                        return self._send_file(server.clip_path)
                except (ValueError, IndexError):
                    pass
                self.send_error(HTTPStatus.NOT_FOUND)

            def _send_file(self, p: Path) -> None:
                data = p.read_bytes()
                ctype = {".mp4": "video/mp4", ".webm": "video/webm", ".mkv": "video/webm"}.get(p.suffix.lower(), "application/octet-stream")
                rng = self.headers.get("Range")
                if rng and rng.startswith("bytes="):
                    start_s, _, end_s = rng[6:].partition("-")
                    start = int(start_s or 0)
                    end = min(int(end_s) if end_s else len(data) - 1, len(data) - 1)
                    body = data[start:end + 1]
                    self.send_response(HTTPStatus.PARTIAL_CONTENT)
                    self.send_header("Content-Range", f"bytes {start}-{end}/{len(data)}")
                else:
                    body = data
                    self.send_response(HTTPStatus.OK)
                self.send_header("Content-Type", ctype)
                self.send_header("Accept-Ranges", "bytes")
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Cache-Control", "max-age=3600")
                self.end_headers()
                if self.command != "HEAD":
                    self.wfile.write(body)

            def do_POST(self) -> None:
                if self.path != "/upload-media":
                    self.send_error(HTTPStatus.NOT_FOUND)
                    return
                length = int(self.headers.get("Content-Length", 0))
                data = self.rfile.read(length)
                (server.media_dir / "clip.webm").write_bytes(data)
                self._send(b"ok", "text/plain")

        return Handler
