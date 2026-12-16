#!/usr/bin/env python3
"""Publish the app (everything in site/ except the hash-named data files) to the gh-pages branch, which GitHub Pages serves.

  pages_publish.py --env prod|stage --site site --data-origin https://bucket.example [--remote URL] [--dry-run]

prod is served at the root of the Pages site and stage under stage/; each publish replaces only its own part. The branch is
rewritten as one commit every time, so it never grows. In the published HTML the Content-Security-Policy gets the data
origin added to connect-src, so the page may read the data files from the bucket. Needs git; GITHUB_TOKEN (or GH_TOKEN) is
used for an https remote and never printed. Setting: Settings > Pages > Source: Deploy from a branch, gh-pages, / (root)."""
import argparse
import base64
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

BRANCH = "gh-pages"
DATA_FILES_ON_PAGES = ("data/manifest.json", "data/shell.json")
CSP = re.compile(r"(<meta[^>]+Content-Security-Policy[^>]+content=\")([^\"]*)(\")", re.I)


def shell_files(site):
    """Relative paths of the files the Pages copy needs: all of site/ except data/ (bar the two entry files) and hidden files."""
    site = Path(site)
    out = []
    for p in sorted(site.rglob("*")):
        rel = p.relative_to(site)
        if not p.is_file() or any(part.startswith(".") for part in rel.parts):
            continue
        if rel.parts[0] == "data" and rel.as_posix() not in DATA_FILES_ON_PAGES:
            continue
        out.append(rel.as_posix())
    return out


def allow_data_origin(html, origin):
    """Add `connect-src 'self' <origin>` to the page's Content-Security-Policy (error if it has none)."""
    def fix(m):
        policy = m.group(2)
        if "connect-src" in policy:
            policy = re.sub(r"connect-src([^;]*)", lambda c: f"connect-src{c.group(1)} {origin}", policy, count=1)
        else:
            policy = policy.rstrip().rstrip(";") + f"; connect-src 'self' {origin}"
        return m.group(1) + policy + m.group(3)
    new, n = CSP.subn(fix, html, count=1)
    if not n:
        raise SystemExit("a published page has no Content-Security-Policy meta tag to extend")
    return new


def assemble(tree, site, env, data_origin=""):
    """Replace this environment's part of the checked-out gh-pages tree with the app from site/. Returns the files written."""
    tree, site = Path(tree), Path(site)
    if env not in ("prod", "stage"):
        raise SystemExit("--env must be prod or stage")
    target = tree if env == "prod" else tree / "stage"
    if env == "stage":
        shutil.rmtree(target, ignore_errors=True)
    else:  # everything except stage/ and git's own folder
        for child in tree.iterdir():
            if child.name in (".git", "stage"):
                continue
            shutil.rmtree(child) if child.is_dir() else child.unlink()
    files = shell_files(site)
    if "index.html" not in files or "data/manifest.json" not in files:
        raise SystemExit(f"{site} does not look like a built site (index.html or data/manifest.json is missing); nothing done")
    for rel in files:
        dest = target / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        if data_origin and rel.endswith(".html"):
            dest.write_text(allow_data_origin((site / rel).read_text("utf-8"), data_origin), "utf-8")
        else:
            shutil.copy2(site / rel, dest)
    (tree / ".nojekyll").write_text("", "utf-8")  # serve files as they are
    return files


def git(tree, *args, token="", check=True):
    cmd = ["git", "-C", str(tree)]
    if token:
        basic = base64.b64encode(f"x-access-token:{token}".encode()).decode()
        cmd += ["-c", f"http.extraheader=AUTHORIZATION: basic {basic}"]
    r = subprocess.run(cmd + list(args), capture_output=True, text=True)
    if check and r.returncode:
        err = (r.stderr or "").replace(token, "***") if token else (r.stderr or "")
        raise SystemExit(f"git {args[0]} failed: {err.strip()[:400]}")
    return r


def publish(site, env, data_origin, remote, token="", dry_run=False, tries=4, log=print):
    fmt = subprocess.run(["git", "rev-parse", "--show-object-format"], capture_output=True, text=True).stdout.strip() or "sha1"
    for attempt in range(1, tries + 1):
        with tempfile.TemporaryDirectory() as tmp:
            subprocess.run(["git", "init", "-q", f"--object-format={fmt}", tmp], check=True)
            git(tmp, "remote", "add", "origin", remote)
            fetched = git(tmp, "fetch", "-q", "--depth", "1", "origin", BRANCH, token=token, check=False)
            lease = ""
            if fetched.returncode == 0:
                git(tmp, "checkout", "-q", "-b", "work", "FETCH_HEAD")
                lease = git(tmp, "rev-parse", "HEAD").stdout.strip()
                log(f"gh-pages exists ({lease[:10]})")
            else:
                log("gh-pages does not exist yet; creating it")
            files = assemble(tmp, site, env, data_origin)
            git(tmp, "checkout", "-q", "--orphan", "new")
            git(tmp, "add", "-A")
            git(tmp, "-c", "commit.gpgsign=false", "-c", "user.name=github-actions", "-c", "user.email=41898282+github-actions[bot]@users.noreply.github.com",
                "commit", "-q", "-m", f"Publish {env}")
            log(f"{env}: {len(files)} files for Pages")
            if dry_run:
                log("dry run: nothing pushed")
                return files
            lease_arg = f"--force-with-lease={BRANCH}:{lease}" if lease else f"--force-with-lease={BRANCH}:"
            pushed = git(tmp, "push", "-q", lease_arg, "origin", f"new:{BRANCH}", token=token, check=False)
            if pushed.returncode == 0:
                log(f"pushed to {BRANCH}")
                return files
            log(f"push refused (attempt {attempt} of {tries}): another publish may have run at the same time; trying again")
        time.sleep(3 * attempt)
    raise SystemExit("could not push to gh-pages")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--env", required=True, choices=["prod", "stage"])
    ap.add_argument("--site", default="site")
    ap.add_argument("--data-origin", default="", help="origin of the bucket's public address, added to connect-src, e.g. https://host")
    ap.add_argument("--remote", help="git remote; default https://github.com/$GITHUB_REPOSITORY.git")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args(argv)
    remote = a.remote or f"https://github.com/{os.environ['GITHUB_REPOSITORY']}.git"
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN") or ""
    publish(a.site, a.env, a.data_origin.rstrip("/"), remote, token, a.dry_run)


if __name__ == "__main__":
    main()
