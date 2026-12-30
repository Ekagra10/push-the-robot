"""Check this computer, then open the demo.

    python demo.py            check, serve, open the browser
    python demo.py --check    only the GO / NO GO check, for rehearsals
"""
import argparse
import functools
import http.server
import json
import platform
import re
import shutil
import socket
import sys
import threading
import webbrowser
from pathlib import Path

LOADS_FROM_WEB = re.compile(r"""(?:src=|href=|from |import\(|fetch\(|url\()\s*["'(]?https?://""")
WEB = Path(__file__).resolve().parent / "web"
NEEDED = ["index.html", "app.js", "pip.js", "style.css", "assets/robot.xml", "assets/perfect.json", "assets/messy.json",
          "vendor/mujoco.js", "vendor/mujoco.wasm", "vendor/three.module.js", "vendor/three.core.js"]


def checks(port):
    ok = sys.version_info >= (3, 9)
    yield "Python 3.9 or newer", ok, platform.python_version(), "Install Python 3.9+ from python.org"
    missing = [f for f in NEEDED if not (WEB / f).exists()]
    yield "Demo files present", not missing, ", ".join(missing) or f"{len(NEEDED)} files", "Download the repository again"
    try:
        nets = [json.loads((WEB / f"assets/{n}.json").read_text()) for n in ("perfect", "messy")]
        good = all(len(n["layers"]) == 3 for n in nets)
        note = f"{nets[0]['steps']:,} training steps each"
        good = good and nets[0]["steps"] == nets[1]["steps"]
    except Exception as e:
        good, note = False, str(e)
    yield "Both robot brains load", good, note, "Run ./train_all.sh and then python -m train.pick"
    remote = [f.name for f in WEB.glob("*.*") if f.suffix in {".html", ".js", ".css"} and LOADS_FROM_WEB.search(f.read_text())]
    yield "Works without internet", not remote, "nothing is loaded from the web" if not remote else str(remote), "Move the file into web/vendor"
    with socket.socket() as s:
        free = s.connect_ex(("127.0.0.1", port)) != 0
    yield f"Port {port} is free", free, "free" if free else "in use", f"Close the other program or use --port {port + 1}"
    gb = shutil.disk_usage(WEB).free / 1e9
    yield "Disk space", gb > 0.5, f"{gb:.0f} GB free", "Free up 500 MB"


def preflight(port):
    all_ok = True
    for name, ok, note, fix in checks(port):
        print(f"  {'GO   ' if ok else 'NO GO'}  {name:26s} {note}")
        if not ok:
            print(f"         Fix: {fix}")
        all_ok &= ok
    print("\n  " + ("GO. Ready for visitors." if all_ok else "NO GO. Fix the lines above first."))
    return all_ok


class Quiet(http.server.SimpleHTTPRequestHandler):
    extensions_map = {**http.server.SimpleHTTPRequestHandler.extensions_map, ".js": "text/javascript", ".wasm": "application/wasm"}

    def log_message(self, *args):
        pass


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--check", action="store_true")
    p.add_argument("--port", type=int, default=8000)
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--no-browser", action="store_true")
    a = p.parse_args()
    ok = preflight(a.port)
    if a.check or not ok:
        sys.exit(0 if ok else 1)
    server = http.server.ThreadingHTTPServer((a.host, a.port), functools.partial(Quiet, directory=str(WEB)))
    url = f"http://localhost:{a.port}"
    print(f"\n  Demo running at {url}   (Ctrl+C to stop)")
    if not a.no_browser:
        threading.Timer(0.5, webbrowser.open, [url]).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n  Stopped.")


if __name__ == "__main__":
    main()
