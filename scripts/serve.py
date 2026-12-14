#!/usr/bin/env python3
"""Local server for site/ that tells the browser never to cache anything, so edits and rebuilds show up on reload.

    python3 scripts/serve.py          # http://localhost:8000
    python3 scripts/serve.py 8123     # another port
"""
import functools
import http.server
import sys
from pathlib import Path


class NoCache(http.server.SimpleHTTPRequestHandler):
    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()


port = int(sys.argv[1]) if len(sys.argv) > 1 else 8000
root = Path(__file__).resolve().parent.parent / "site"
print(f"Serving {root} at http://localhost:{port}  (Ctrl+C to stop)")
http.server.ThreadingHTTPServer(("", port), functools.partial(NoCache, directory=str(root))).serve_forever()
