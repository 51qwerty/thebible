"""Which commit is the site serving, and is it the one this folder's checks were written for? Used by run.py.

A deploy takes about ten minutes. Checks run against the older copy fail for everything it lacks, which reads like a broken
site, so the run waits for the new copy, or stops and says why."""
import json
import os
import subprocess
import time
import urllib.error
import urllib.request

WAIT_SECONDS = 20 * 60
EVERY_SECONDS = 20
AGENT = "thebible-site-test"  # some hosts refuse Python's own


def site_commit(base):
    """(commit, None), or (None, why it could not be read)."""
    request = urllib.request.Request(f"{base}build-info.json?{time.time_ns()}", headers={"User-Agent": AGENT, "Cache-Control": "no-cache"})
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            return str(json.load(response)["sha"]), None
    except urllib.error.HTTPError as error:
        return None, f"HTTP {error.code}"
    except (urllib.error.URLError, OSError) as error:
        return None, str(getattr(error, "reason", error))
    except (ValueError, KeyError, TypeError):
        return None, "build-info.json does not name a commit"


def released_commit(tag, folder):
    """The commit the tag "stage" or "prod" names on the server this folder came from, or None if that cannot be asked."""
    try:
        done = subprocess.run(["git", "ls-remote", "origin", f"refs/tags/{tag}", f"refs/tags/{tag}^{{}}"], cwd=folder,
                              capture_output=True, text=True, timeout=60, env={**os.environ, "GIT_TERMINAL_PROMPT": "0"})
    except (OSError, subprocess.TimeoutExpired):
        return None
    lines = done.stdout.split()
    return lines[-2] if done.returncode == 0 and lines else None  # the last line is what an annotated tag points to


def same_version(base, target, head, folder, read=site_commit, released=released_commit, sleep=time.sleep,
                 clock=time.monotonic, say=print):
    """Wait, if a deploy is on its way, until the site serves `head`. Returns (commit served, None) or (None, why to stop).

    target: "stage", "prod" or anything else (an address, which may be a copy with no build-info.json)."""
    tag = target if target in ("stage", "prod") else None
    seen, why = read(base)
    if not tag and why in ("HTTP 404", "build-info.json does not name a commit"):
        say("The address does not say which commit it was built from, so that is not compared.")
        return "", None
    if seen == head:
        return seen, None
    goal = released(tag, folder) if tag else None
    if goal and goal != head:
        return None, (f"{tag} was released from {goal[:10]}, but this folder is at {head[:10]}.\n"
                      f"Bring the folder to the released commit (git pull, or git switch), or release this one: scripts/release.sh {tag}")
    if not tag and seen:
        return None, f"The site was built from {seen[:10]}, but this folder is at {head[:10]}."
    end = clock() + WAIT_SECONDS
    say(f"Waiting for the site to serve {head[:10]}, up to {WAIT_SECONDS // 60} minutes (Ctrl+C to stop).")
    while seen != head:
        say(f"  it {'serves ' + seen[:10] if seen else 'cannot be read (' + why + ')'}; a deploy takes about ten minutes")
        if clock() >= end:
            if not seen:
                return None, f"Which version the site serves could not be read: {why}."
            return None, (f"The site still serves {seen[:10]}, not {head[:10]}. See the Actions tab for the deploy"
                          f"{'' if goal else ', and check what was released'}.")
        sleep(EVERY_SECONDS)
        seen, why = read(base)
    return seen, None
