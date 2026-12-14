#!/usr/bin/env python3
"""Build the one GitHub Pages artifact that holds both environments: production at / and stage at /stage/.
Used by .github/workflows/deploy.yml, and runnable on a laptop to rehearse a deploy.

  python3 scripts/pages_plan.py plan --env stage --tag stage-x --sha HEAD --out plan.json
  python3 scripts/pages_assemble.py --plan plan.json --out _site            # add --skip-sync to reuse content/ as it is

Each environment is built from its own commit in a throw-away git worktree, so nothing in your working tree is touched.
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NOINDEX = '<meta name="robots" content="noindex, nofollow">'

PLACEHOLDER = """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>TheBible</title>
<style>body{font:16px/1.5 system-ui,sans-serif;max-width:34rem;margin:15vh auto;padding:0 1rem;color:#222}a{color:#1a4fa0}</style></head>
<body><h1>TheBible</h1><p>Production has not been published yet.</p>
<p>To publish it, merge to <code>main</code> and push a tag named <code>production</code> (or <code>production-&hellip;</code>).</p>
<p><a href="stage/">Open the stage site</a></p></body></html>
"""


def run(cmd, cwd=None, env=None):
    print("  $", " ".join(map(str, cmd)), flush=True)
    r = subprocess.run(cmd, cwd=cwd, env=env)
    if r.returncode:
        sys.exit(f"Command failed ({r.returncode}): {' '.join(map(str, cmd))}")


def dir_size(p):
    return sum(f.stat().st_size for f in Path(p).rglob("*") if f.is_file())


def mb(n):
    return f"{n / 1e6:.1f} MB"


def drop_worktree(wt):
    if wt.exists() or (ROOT / ".git").exists():
        subprocess.run(["git", "worktree", "remove", "--force", str(wt)], cwd=ROOT, capture_output=True)
    if wt.exists():
        shutil.rmtree(wt)
    subprocess.run(["git", "worktree", "prune"], cwd=ROOT, capture_output=True)


def build_env(env, spec, work, cache, skip_sync):
    sha = spec["sha"]
    wt = work / env
    print(f"\n== {env}: {spec.get('tag') or ''} @ {sha[:10]}", flush=True)
    drop_worktree(wt)
    run(["git", "worktree", "add", "--detach", "-f", str(wt), sha], cwd=ROOT)
    pe = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    if (wt / "scripts" / "sources.py").exists():
        # Commits that predate the sources registry have nothing to fetch; newer ones share one download cache.
        (wt / ".cache").mkdir(exist_ok=True)
        link = wt / ".cache" / "sources"
        if not link.exists():
            link.symlink_to(cache, target_is_directory=True)
        if not skip_sync:
            run([sys.executable, "scripts/sources.py", "sync"], cwd=wt, env=pe)
    run([sys.executable, "scripts/build.py", "--strict"], cwd=wt, env=pe)
    site = wt / "site"
    if not (site / "index.html").exists():
        sys.exit(f"{env}: the build produced no site/index.html")
    return site


def publish(site, dest, env, spec):
    shutil.copytree(site, dest, dirs_exist_ok=True, symlinks=False)
    info = {"env": env, "tag": spec.get("tag", ""), "sha": spec["sha"], "built": spec.get("built", "")}
    (dest / "build-info.json").write_text(json.dumps(info, indent=1) + "\n", encoding="utf-8")
    if env == "stage":
        idx = dest / "index.html"
        html = idx.read_text(encoding="utf-8")
        if NOINDEX not in html:
            if "<head>" not in html:
                sys.exit("stage index.html has no <head> to put the noindex tag in")
            idx.write_text(html.replace("<head>", "<head>\n  " + NOINDEX, 1), encoding="utf-8")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--plan", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--work", help="scratch directory for the build worktrees (default: a temp dir)")
    ap.add_argument("--skip-sync", action="store_true", help="do not run sources.py sync (use content/ as committed)")
    ap.add_argument("--max-mb", type=float, default=950, help="fail above this size; Pages allows about 1 GB")
    a = ap.parse_args()

    plan = json.loads(Path(a.plan).read_text())
    out = Path(a.out).resolve()
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    own_work = not a.work
    work = Path(a.work).resolve() if a.work else Path(tempfile.mkdtemp(prefix="thebible-pages-"))
    work.mkdir(parents=True, exist_ok=True)
    cache = work / "sources-cache"
    cache.mkdir(exist_ok=True)

    sizes = {}
    try:
        # production first, because stage lives inside it
        for env in ("production", "stage"):
            spec = plan.get(env)
            if not spec:
                continue
            dest = out if env == "production" else out / "stage"
            publish(build_env(env, spec, work, cache, a.skip_sync), dest, env, spec)
            sizes[env] = dir_size(dest) if env == "stage" else dir_size(out) - (dir_size(out / "stage") if (out / "stage").exists() else 0)
    finally:
        for env in ("production", "stage"):
            drop_worktree(work / env)
        if own_work:
            shutil.rmtree(work, ignore_errors=True)
    if not plan.get("production"):
        (out / "index.html").write_text(PLACEHOLDER, encoding="utf-8")
    (out / ".nojekyll").write_text("", encoding="utf-8")

    total = dir_size(out)
    print("\n== artifact")
    for env, n in sizes.items():
        print(f"  {env:11} {mb(n):>10}  {plan[env]['tag']} @ {plan[env]['sha'][:10]}")
    for env in ("production", "stage"):
        if not plan.get(env):
            print(f"  {env:11} {'(none)':>10}  not published yet")
    print(f"  {'total':11} {mb(total):>10}  limit {a.max_mb:.0f} MB")
    if total / 1e6 > a.max_mb:
        sys.exit("The site is too large for GitHub Pages (about 1 GB per deployment). Disable some Bible versions "
                 "(set \"enabled\": false in config/sources.json), or remove content you do not need. See docs/DEPLOY.md.")


if __name__ == "__main__":
    main()
