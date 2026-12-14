#!/usr/bin/env python3
"""Decide what the next GitHub Pages deployment contains, and remember what is live. Used by .github/workflows/deploy.yml.

Production and stage share one Pages site (production at /, stage at /stage/), and Pages replaces the whole site on every
deploy. So every deploy rebuilds both from git: the environment being deployed now, plus the commit that the other
environment last published, which is remembered in the annotated tags `deployed-production` and `deployed-stage`.

  pages_plan.py plan   --env stage|production --tag NAME --sha COMMIT [--main main] [--out plan.json]
  pages_plan.py record --env stage|production --tag NAME --sha COMMIT --built TEXT [--remote origin]
  pages_plan.py live                       show what each environment last published
"""
import argparse
import datetime
import json
import subprocess
import sys

ENVS = ("stage", "production")


def git(*args, check=True):
    p = subprocess.run(["git", *args], capture_output=True, text=True)
    if check and p.returncode:
        sys.exit(f"git {' '.join(args)} failed: {p.stderr.strip()}")
    return p


def commit_exists(sha):
    return bool(sha) and git("cat-file", "-e", f"{sha}^{{commit}}", check=False).returncode == 0


def deployed(env):
    """What `env` last published, read from its annotated tag deployed-<env> (None if it never was).
    The tag also keeps that commit alive, so a rebase or a deleted branch cannot break the next deploy."""
    ref = f"refs/tags/deployed-{env}"
    if git("rev-parse", "-q", "--verify", ref, check=False).returncode:
        return None
    sha = git("rev-parse", f"{ref}^{{commit}}").stdout.strip()
    body = git("tag", "-l", f"deployed-{env}", "--format=%(contents)").stdout.strip()
    try:
        info = json.loads(body or "{}")
    except ValueError:
        info = {}
    return {"sha": sha, "tag": info.get("tag", ""), "built": info.get("built", "")}


def now():
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M UTC")


def plan(env, tag, sha, main="main", remote="origin"):
    if env not in ENVS:
        sys.exit(f"env must be one of {ENVS}")
    if not commit_exists(sha):
        sys.exit(f"Commit {sha!r} is not in this clone.")
    if env == "production":
        ref = f"{remote}/{main}"
        if git("rev-parse", "--verify", "-q", ref, check=False).returncode:
            sys.exit(f"Cannot find {ref}; fetch the full history (actions/checkout with fetch-depth: 0).")
        if git("merge-base", "--is-ancestor", sha, ref, check=False).returncode:
            sys.exit(f"Refusing to publish production: {sha[:10]} is not on {main}. Merge it into {main} first, then tag production.")
    other = "stage" if env == "production" else "production"
    keep = deployed(other)
    result = {env: {"sha": sha, "tag": tag, "built": now()}, other: keep, "changed": env}
    return {k: result.get(k) for k in (*ENVS, "changed")}


def record(env, tag, sha, built, remote="origin"):
    git("tag", "-fa", f"deployed-{env}", "-m", json.dumps({"tag": tag, "built": built}), sha)
    git("push", "-f", remote, f"refs/tags/deployed-{env}")
    print(f"Recorded {env} = {sha[:10]} ({tag})")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("plan")
    p.add_argument("--env", required=True)
    p.add_argument("--tag", required=True)
    p.add_argument("--sha", required=True)
    p.add_argument("--main", default="main")
    p.add_argument("--remote", default="origin")
    p.add_argument("--out")
    p = sub.add_parser("record")
    p.add_argument("--env", required=True, choices=ENVS)
    p.add_argument("--tag", required=True)
    p.add_argument("--sha", required=True)
    p.add_argument("--built", required=True)
    p.add_argument("--remote", default="origin")
    sub.add_parser("live")
    a = ap.parse_args()
    if a.cmd == "plan":
        out = plan(a.env, a.tag, a.sha, a.main, a.remote)
        text = json.dumps(out, indent=1)
        if a.out:
            open(a.out, "w").write(text + "\n")
        print(text)
    elif a.cmd == "record":
        record(a.env, a.tag, a.sha, a.built, a.remote)
    else:
        for env in ENVS:
            d = deployed(env)
            print(f"{env:11} " + (f"{d['sha'][:10]}  {d['tag']}  {d['built']}" if d else "not deployed yet"))


if __name__ == "__main__":
    main()
