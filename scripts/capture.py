"""Serve the capture screen and stream the bounded QNX experiment on loopback."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ROOT = Path(__file__).resolve().parents[1]
SERIAL = re.compile(r"QNX 8[.][0-9.]+ x86pc|PB_BOOT_(?:BEGIN|END)|PB_(?:TICK|RESULT|DISPLAY) [a-z0-9 ]{1,100}")


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("disk", type=Path, help="locally built disk-qemu (rebuild with current build-guest.sh)")
    cli.add_argument("--no-open", action="store_true")
    args = cli.parse_args()
    disk = args.disk.resolve(strict=True)
    if not disk.is_file():
        cli.error("disk must be a file")
    page = (ROOT / "demo/index.html").read_bytes()
    lock = threading.Lock()
    session = Path(tempfile.mkdtemp(prefix="pulsebridge-capture-"))
    serial = session / "guest.serial"
    events = []
    proc = None
    done = False

    def collect():
        nonlocal done
        try:
            for _ in range(100):
                if serial.exists():
                    break
                if proc.poll() is not None:
                    return
                time.sleep(.05)
            with serial.open("rb") as raw:
                while True:
                    offset = raw.tell()
                    line = raw.readline()
                    if line and line.endswith(b"\n"):
                        s = line.decode("utf-8", errors="replace").strip()
                        if SERIAL.fullmatch(s):
                            with lock:
                                events.append(s)
                        continue
                    if line:
                        raw.seek(offset)
                    if proc.poll() is not None:
                        break
                    time.sleep(.04)
        finally:
            with lock:
                if "PB_BOOT_END" not in events:
                    events.append("PB_CAPTURE_FAILED")
                done = True

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            nonlocal proc
            if self.headers.get("Host") != f"127.0.0.1:{self.server.server_port}":
                self.send_error(403)
                return
            if self.path in ("/", "/?live"):
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(page)
            elif self.path == "/events" and self.headers.get("Sec-Fetch-Site") in (None, "same-origin"):
                with lock:
                    if proc is None:
                        proc = subprocess.Popen(["bash", str(ROOT / "scripts/run-guest.sh"), str(disk), str(serial)])
                        threading.Thread(target=collect, daemon=True).start()
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                i = 0
                try:
                    while True:
                        with lock:
                            batch = events[i:]
                            finished = done
                        for s in batch:
                            self.wfile.write(("data: "+json.dumps(s)+"\n\n").encode())
                        i += len(batch)
                        if batch:
                            self.wfile.flush()
                        if finished:
                            break
                        time.sleep(.05)
                except (BrokenPipeError, ConnectionResetError):
                    pass
            else:
                self.send_error(404)

        def log_message(self, *_):
            pass

    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        url = f"http://127.0.0.1:{server.server_port}/?live"
        print(f"Capture screen: {url}\nGuest serial: {serial}\nCtrl-C to close.", flush=True)
        if not args.no_open and os.uname().sysname == "Darwin":
            subprocess.run(["open", url], check=False)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
