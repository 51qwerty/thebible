#!/usr/bin/env python3
"""Local server for site/ that tells the browser never to cache anything, so edits and rebuilds show up on reload.

    python3 scripts/serve.py          # http://localhost:8000
    python3 scripts/serve.py 8123     # another port
    python3 scripts/serve.py --lan    # also reachable from other devices on your network, e.g. to try a phone
"""
import functools
import http.server
import sys
from pathlib import Path


class NoCache(http.server.SimpleHTTPRequestHandler):
    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()


args = [a for a in sys.argv[1:] if a != "--lan"]
host = "" if "--lan" in sys.argv else "127.0.0.1"
port = int(args[0]) if args else 8000
root = Path(__file__).resolve().parent.parent / "site"
print(f"Serving {root} at http://localhost:{port}  (Ctrl+C to stop)")
http.server.ThreadingHTTPServer((host, port), functools.partial(NoCache, directory=str(root))).serve_forever()
