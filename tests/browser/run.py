#!/usr/bin/env python3
"""Test the site with one command (scripts/test_site.sh runs this). README.md beside this file says how to add a test.

  run.py stage|prod|local|<address> [-k WORD] [--size phone|desktop] [--browser-only]
  run.py --list

Exit 0: everything passed. 1: something failed. 2: something could not run."""
import argparse
import functools
import http.server
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import threading
from pathlib import Path
from urllib.parse import urlsplit

import version

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
RESULTS = ROOT / "test-results"  # screenshots of failures
ADDRESSES = Path.home() / ".config" / "thebible-test" / "addresses.json"  # never committed
TIMEOUT_MS = 30_000

# Stage wears a fixed "STAGE" badge in a corner, which production does not have. It lies over whatever is scrolled there
# (the end of the Library), so the checks put it away and see the page as production's readers do.
NO_STAGE_BADGE = """document.addEventListener('DOMContentLoaded', () => {
  const style = document.createElement('style');
  style.textContent = '.envtag { display: none !important; }';
  document.head.append(style);
});"""

# Looked for on the page after every check, whatever it tested.
EVERY_PAGE = """() => {
  const faults = [];
  const walk = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  for (let n = walk.nextNode(); n; n = walk.nextNode()) {
    const t = n.textContent.trim();
    if (/^(null|undefined|NaN|\\[object Object\\])$/.test(t) && n.parentElement.checkVisibility()) faults.push(`the word "${t}" is showing on the page`);
  }
  const extra = document.documentElement.scrollWidth - document.documentElement.clientWidth;
  if (extra > 1) faults.push(`the page is ${extra}px wider than the screen`);
  return faults;
}"""


def load_checks():
    """Every checks/check_*.py, in name order. A new file is picked up with no change anywhere else."""
    sys.path.insert(0, str(HERE))
    import kit
    for path in sorted((HERE / "checks").glob("check_*.py")):
        if path.stem not in sys.modules:
            spec = importlib.util.spec_from_file_location(path.stem, path)
            module = importlib.util.module_from_spec(spec)
            sys.modules[path.stem] = module
            spec.loader.exec_module(module)
    ids = [c["id"] for c in kit.CHECKS]
    repeated = sorted({i for i in ids if ids.count(i) > 1})
    if repeated:
        raise SystemExit(f"Two checks have the same name: {', '.join(repeated)}")
    return kit.CHECKS


# ---- where the site is ------------------------------------------------------------------------------------------
def resolve(target, url, store=ADDRESSES):
    """The address for "stage" or "prod": given once with --url, then remembered on this computer."""
    try:
        saved = json.loads(store.read_text())
    except (OSError, ValueError):
        saved = {}
    if url:
        saved[target] = url
        store.parent.mkdir(parents=True, exist_ok=True)
        store.write_text(json.dumps(saved, indent=2) + "\n")
    address = os.environ.get(f"THEBIBLE_{target.upper()}_URL") or saved.get(target)
    if not address and target == "prod" and "//thebible-stage." in saved.get("stage", ""):
        address = saved["stage"].replace("//thebible-stage.", "//thebible.")
    return address


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def serve(folder):
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(folder)))
    server.daemon_threads = True
    server.handle_error = lambda *args: None  # the browser dropping a connection is not news
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return f"http://127.0.0.1:{server.server_address[1]}/"


# ---- the steps ----------------------------------------------------------------------------------------------------
class Report:
    def __init__(self):
        self.lines = []  # (status, label, detail)
        self.void = []  # why the results, passes and failures alike, say nothing about the site

    def add(self, status, label, detail=""):
        self.lines.append((status, label, detail))
        print(f"  {status:<8} {label}", flush=True)
        for line in detail.strip().splitlines():
            print(f"             {line}", flush=True)

    def count(self, status):
        return sum(1 for s, _, _ in self.lines if s == status)

    def finish(self):
        failed, missed = self.count("FAIL"), self.count("NOT RUN")
        print("\n" + "=" * 70)
        for status, label, _ in self.lines:
            if status != "PASS":
                print(f"  {status:<8} {label}")
        print(f"{self.count('PASS')} passed, {failed} failed, {missed} not run")
        if self.void:
            for reason in self.void:
                print(f"\n{reason}")
            print("RESULT: INCOMPLETE. Do not go by the results above; run the tests again.")
            return 2
        print("RESULT: FAIL" if failed else "RESULT: INCOMPLETE (something could not run)" if missed or not self.lines else "RESULT: PASS")
        return 1 if failed else 2 if missed or not self.lines else 0


def command(report, label, args, tail=15):
    done = subprocess.run(args, cwd=ROOT, capture_output=True, text=True, errors="replace")
    if done.returncode == 0:
        report.add("PASS", label)
    else:
        report.add("FAIL", label, "\n".join((done.stdout + done.stderr).strip().splitlines()[-tail:]))


def plain_python():
    """The computer's own Python for the code tests, not the one set up for the browser."""
    return shutil.which("python3") or sys.executable


def code_tests(report):
    """The tests of the code in this folder. They need no network and no built site."""
    print("\nTests of the code in this folder")
    command(report, "Python tests (tests/test_*.py)", [plain_python(), "-m", "unittest", "discover", "-s", "tests", "-p", "test_*.py"], tail=30)
    node = shutil.which("node")
    for path in sorted((ROOT / "tests").glob("*.test.mjs")):
        if node:
            command(report, f"tests/{path.name}", [node, str(path)])
    if not node:
        report.add("NOT RUN", "JavaScript tests (tests/*.test.mjs)", "Node is not installed on this computer, so the Python tests that need it are skipped too."
                   " On Debian or Ubuntu: sudo apt install nodejs")
    command(report, "Every text is cited and licensed (scripts/check_sources.py)", [plain_python(), "scripts/check_sources.py"])


def checkout_state(folder=ROOT):
    """The last time this folder's checkout moved (a switch, pull or commit), even if it has since moved back."""
    done = subprocess.run(["git", "reflog", "-n", "1", "--date=unix", "HEAD"], cwd=folder, capture_output=True, text=True)
    return done.stdout.strip()


def check_unchanged(report, before, folder=ROOT):
    if checkout_state(folder) != before:
        report.add("NOT RUN", "A run on an unchanged folder")
        report.void.append("This folder was switched or updated while the tests ran, so they may mix two versions."
                           "\nRun them again when nothing else is using it.")


def published_files(report, base):
    print("\nThe published files")
    command(report, "The files load (scripts/smoke_test.py)", [plain_python(), "scripts/smoke_test.py", base])


def shorten(text):
    """The start of an error says what was waited for; the end of Playwright's log says why it could not be done."""
    lines = text.splitlines()
    return "\n".join(lines if len(lines) <= 14 else [*lines[:6], "...", *lines[-7:]])


def one_check(browser, base, spec, size):
    """Run one check in a new browser context. Returns the list of what went wrong."""
    from kit import SIZES, Site
    context = browser.new_context(locale=spec["locale"], service_workers="allow" if spec["offline_copy"] else "block", **SIZES[size])
    context.set_default_timeout(TIMEOUT_MS)
    context.add_init_script(NO_STAGE_BADGE)
    page = context.new_page()
    faults, unloaded = [], []
    origin = "{0.scheme}://{0.netloc}".format(urlsplit(base))
    page.on("pageerror", lambda error: faults.append(f"script error: {error}"))
    page.on("console", lambda m: m.type == "error" and not m.text.startswith("Failed to load resource") and faults.append(f"console error: {m.text}"))
    page.on("response", lambda r: r.status >= 400 and r.url.startswith(origin) and "build-info.json" not in r.url and faults.append(f"HTTP {r.status}: {r.url}"))
    page.on("requestfailed", lambda r: r.url.startswith(origin) and unloaded.append(f"request failed: {r.failure} {r.url}"))
    try:
        spec["fn"](Site(page, base, size))
        faults += page.evaluate(EVERY_PAGE)
    except Exception as error:
        text = re.sub(r"\x1b\[[0-9;]*m", "", str(error)).strip()
        faults.insert(0, shorten(text) or type(error).__name__)
    if faults:
        # Only explains a failure: leaving a page cancels requests (ERR_ABORTED), which is not a fault by itself.
        faults[1:1] = [u for u in unloaded if "ERR_ABORTED" not in u][:3]
        RESULTS.mkdir(exist_ok=True)
        shot = RESULTS / f"{spec['id']}-{size}.png"
        try:
            page.screenshot(path=shot)
            faults.append(f"screenshot: {shot.relative_to(ROOT)}")
        except Exception:
            pass
    context.close()
    return list(dict.fromkeys(faults))[:12]


def browser_checks(report, base, word, size, expected=""):
    """expected: the commit the site served at the start; if that changes, the run stops."""
    print(f"\nThe site in a browser: {base}")
    try:
        from playwright.sync_api import expect, sync_playwright
    except ImportError:
        report.add("NOT RUN", "Browser checks", "The browser is not set up: run  scripts/test_site.sh setup")
        return
    chosen = [(c, s) for c in load_checks() for s in c["sizes"]
              if (not size or s == size) and (not word or word.lower() in f"{c['id']} {c['title']}".lower())]
    shutil.rmtree(RESULTS, ignore_errors=True)
    expect.set_options(timeout=TIMEOUT_MS)
    with sync_playwright() as p:
        try:
            browser = p.chromium.launch()
        except Exception as error:
            report.add("NOT RUN", "Browser checks", f"{str(error).splitlines()[0]}\nRun  scripts/test_site.sh setup")
            return
        for spec, at in chosen:
            faults = one_check(browser, base, spec, at)
            now = expected and version.site_commit(base)[0]
            if now and now != expected:  # a release landed: this and every earlier result may be of either copy
                report.add("NOT RUN", "The rest of the browser checks")
                report.void.append(f"The site changed during the run, from {expected[:10]} to {now[:10]}.")
                break
            report.add("FAIL" if faults else "PASS", f"[{at}] {spec['title']}", "\n".join(faults))
        browser.close()


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("target", nargs="?", help="stage, prod, local (the site/ folder here, after a build) or a web address")
    ap.add_argument("--url", help="the address of stage or prod; remembered for next time")
    ap.add_argument("--dir", default=str(ROOT / "site"), help="with local: the folder to serve")
    ap.add_argument("-k", dest="word", help="only browser checks whose name or title contains this")
    ap.add_argument("--size", choices=("phone", "desktop"))
    ap.add_argument("--browser-only", action="store_true", help="skip the code tests and the file check")
    ap.add_argument("--any-version", action="store_true", help="test the site even if it was not built from this folder's commit")
    ap.add_argument("--list", action="store_true", help="name the browser checks and stop")
    a = ap.parse_args(argv)
    if a.list:
        for c in load_checks():
            print(f"{c['id']:<45} {'+'.join(c['sizes']):<14} {c['title']}")
        return 0
    if not a.target:
        ap.print_help()
        return 2
    if a.target == "local":
        if not (Path(a.dir) / "data" / "shell.json").exists():
            print(f"{a.dir} has no built data. Build first: python3 scripts/build.py --strict (needs about 1 GB of memory).")
            return 2
        base = serve(a.dir)
    else:
        base = resolve(a.target, a.url) if a.target in ("stage", "prod") else a.target
        if not base or not base.startswith(("http://", "https://")):
            print(f"No address for {a.target!r}. Give it once:  scripts/test_site.sh {a.target} --url https://...  (it is remembered)")
            return 2
        base = base if base.endswith("/") else base + "/"

    report = Report()
    before = checkout_state()
    load_checks()  # now, so that a change to this folder during the slow tests cannot take them away
    served = ""
    if a.target != "local" and not a.any_version:
        head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
        served, stop = version.same_version(base, a.target, head, ROOT)
        if stop:
            print(f"\n{stop}\nNothing was tested. To test the site as it is anyway, add --any-version.\nRESULT: INCOMPLETE")
            return 2
    elif a.target != "local":
        served = version.site_commit(base)[0] or ""
    if not (a.browser_only or a.word):
        code_tests(report)
        if a.target != "local":
            published_files(report, base)
    browser_checks(report, base, a.word, a.size, served)
    check_unchanged(report, before)
    return report.finish()


if __name__ == "__main__":
    sys.exit(main())
