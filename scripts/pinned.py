"""Download one pinned commit of someone else's repository, for the importers that copy files out of it."""
import os
import subprocess
import sys


def clone(url, commit, folder):
    """Check out `commit` of `url` in the empty folder `folder`. A symbolic link anywhere in it stops the import: copying
    one would copy whatever it points at on this computer into sources/, which is published."""
    for args in (["init", "-q"], ["fetch", "-q", "--depth", "1", url, commit], ["checkout", "-q", "--detach", "FETCH_HEAD"]):
        subprocess.run(["git", "-C", str(folder), *args], check=True)
    head = subprocess.run(["git", "-C", str(folder), "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()
    if head != commit:
        sys.exit(f"{url}: checked out {head}, expected {commit}")
    for top, dirs, files in os.walk(folder):
        dirs[:] = [d for d in dirs if d != ".git"]
        for name in dirs + files:
            if os.path.islink(os.path.join(top, name)):
                sys.exit(f"{url}: {os.path.relpath(os.path.join(top, name), folder)} is a symbolic link, which is not accepted")
