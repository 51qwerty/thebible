"""scripts/smoke_test.py against a tiny local HTTP server (offline). Run: python3 -m unittest tests.test_smoke_test"""
import gzip
import http.server
import io
import json
import sys
import threading
import unittest
from contextlib import redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import smoke_test as T  # noqa: E402


def serve(files, extra=None):
    class H(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            path = self.path.split("?")[0].removeprefix("/prod/")
            f = files.get(path)
            if f and f[0] == "redirect":  # as Cloudflare does for index.html
                self.send_response(307); self.send_header("Location", "./"); self.end_headers(); return
            if f is None:
                self.send_response(404); self.end_headers(); return
            self.send_response(200)
            self.send_header("Content-Type", f[0])
            for k, v in (extra or {}).items():
                self.send_header(k, v)
            self.end_headers(); self.wfile.write(f[1])
        do_HEAD = do_GET
        def log_message(self, *a): pass
    s = http.server.HTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    return s


def good():
    man = {"items": [{"id": "kjv", "h": "abc", "books": ["Gen"], "features": {"packed": True}}]}
    return {"index.html": ("text/html", b"<script></script>"), "js/main.js": ("text/javascript", b"1"),
            "data/manifest.json": ("application/json", json.dumps(man).encode()),
            "data/shell.json": ("application/json", json.dumps({"files": ["index.html", "js/main.js"]}).encode()),
            "data/text/kjv/Gen.json.gz": ("application/gzip", gzip.compress(b"{}"))}


class SmokeTest(unittest.TestCase):
    def run_against(self, files):
        s = serve(files)
        T.FAILS.clear(); T.FACTS.clear()
        try:
            with redirect_stdout(io.StringIO()):
                return T.main([f"http://127.0.0.1:{s.server_port}/prod/"])
        finally:
            s.shutdown(); s.server_close()

    def test_good_site_passes(self):
        self.assertEqual(self.run_against(good()), 0)

    def test_index_html_redirecting_to_the_directory_passes(self):
        f = good(); f[""] = f["index.html"]; f["index.html"] = ("redirect", b"")
        self.assertEqual(self.run_against(f), 0, T.FAILS)

    def test_wrong_js_type_fails(self):
        f = good(); f["js/main.js"] = ("text/plain", b"1")
        self.assertEqual(self.run_against(f), 1)
        self.assertTrue(any("JavaScript" in m for m in T.FAILS))

    def test_bad_gzip_and_bad_json_fail(self):
        f = good(); f["data/text/kjv/Gen.json.gz"] = ("application/gzip", b"{}")
        self.assertEqual(self.run_against(f), 1)
        f = good(); f["data/manifest.json"] = ("application/json", b"nope")
        self.assertEqual(self.run_against(f), 1)

    def test_missing_index_fails_but_missing_root_does_not(self):
        f = good(); del f["index.html"]
        self.assertEqual(self.run_against(f), 1)


class SplitTest(unittest.TestCase):
    """The app on one host (Pages), the data on another (the bucket)."""

    def run_split(self, cors="*", csp_has_data_host=True):
        data = serve({"data/text/kjv/Gen.json.gz": ("application/gzip", gzip.compress(b"{}"))}, {"Access-Control-Allow-Origin": cors} if cors else {})
        host = f"http://127.0.0.1:{data.server_port}"
        man = {"dataBase": host + "/prod/", "items": [{"id": "kjv", "h": "abc", "books": ["Gen"], "features": {"packed": True}}]}
        page = ("<script></script>" + (f"connect-src 'self' {host}" if csp_has_data_host else "")).encode()
        app = serve({"index.html": ("text/html", page), "js/main.js": ("text/javascript", b"1"),
                     "data/manifest.json": ("application/json", json.dumps(man).encode()),
                     "data/shell.json": ("application/json", json.dumps({"files": ["index.html", "js/main.js"]}).encode())})
        T.FAILS.clear(); T.FACTS.clear()
        try:
            with redirect_stdout(io.StringIO()):
                return T.main([f"http://127.0.0.1:{app.server_port}/prod/"])
        finally:
            for x in (app, data):
                x.shutdown(); x.server_close()

    def test_split_site_passes(self):
        self.assertEqual(self.run_split(), 0, T.FAILS)

    def test_data_host_without_cors_fails(self):
        self.assertEqual(self.run_split(cors=None), 1)
        self.assertTrue(any("allow the page's origin" in m for m in T.FAILS))

    def test_csp_missing_the_data_host_fails(self):
        self.assertEqual(self.run_split(csp_has_data_host=False), 1)
        self.assertTrue(any("Content-Security-Policy" in m for m in T.FAILS))

    def test_wait_for_the_published_commit_times_out(self):
        app = serve({"build-info.json": ("application/json", b'{"sha": "old"}')})
        try:
            with redirect_stdout(io.StringIO()):
                T.FAILS.clear()
                rc = T.main([f"http://127.0.0.1:{app.server_port}/prod/", "--wait-sha", "new", "--wait-seconds", "1"])
        finally:
            app.shutdown(); app.server_close()
        self.assertEqual(rc, 1)


if __name__ == "__main__":
    unittest.main()
