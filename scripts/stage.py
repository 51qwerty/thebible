#!/usr/bin/env python3
"""Stage the raw files (content/ and sources/) in a private S3 bucket (Filebase) as archives. Design: docs/HOSTING_DESIGN.md.

  stage.py lock  [--repack] [--dry-run]           write config/stage.lock.json from the local files
  stage.py check [--into DIR]                     do the local files match the lock file?
  stage.py push  [--dry-run]                      upload the archives the bucket lacks
  stage.py pull  [--into DIR] [--force] [--dry-run]   download, verify, unpack

An item is each content/<type>/<id>/ and each folder directly under sources/; loose files directly under content/,
content/<type>/ or sources/ are one item per folder. Each item is one deterministic tar.gz, stored as
raw/<item path>/<sha256 of the archive>.tar.gz. Files are packed and unpacked byte for byte. Nothing is ever deleted.

push and pull take FILEBASE_ENDPOINT, FILEBASE_BUCKET, FILEBASE_ACCESS_KEY and FILEBASE_SECRET_KEY from the environment;
the keys are never printed. lock and check need neither a network nor boto3."""
import argparse
import gzip
import hashlib
import json
import os
import re
import sys
import tarfile
import tempfile
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOPS = ("content", "sources")
LOCK = "config/stage.lock.json"
KEY_PREFIX = "raw/"
TMP_PREFIX = ".stage-tmp-"                 # pull's working folder inside the destination; listed in .gitignore
JUNK_FILES = (".DS_Store",)                # what .gitignore already leaves out; never part of the raw files
JUNK_DIRS = ("__pycache__",)
CHUNK = 1 << 20
FIELDS = {"path", "archive_sha256", "bytes", "files", "tree_sha256"}


class StageError(Exception):
    pass


# ---- items and hashes -------------------------------------------------------------------------------------------------
def is_junk(name):
    return name in JUNK_FILES or name.endswith(".pyc")


def is_loose(item):
    """content, content/<type> and sources stand for the loose files directly in that folder."""
    parts = item.split("/")
    return len(parts) == 1 if parts[0] == "sources" else len(parts) < 3


def check_item_path(item):
    parts = item.split("/") if isinstance(item, str) else []
    depth = {"content": 3, "sources": 2}.get(parts[0] if parts else "", 0)
    if not 1 <= len(parts) <= depth or any(p in ("", ".", "..") or "\\" in p or "\0" in p or p.startswith(TMP_PREFIX) for p in parts):
        raise StageError(f"unsafe item path in the lock file: {item!r}")


def no_links(base, rel):
    """base/rel, refusing a symbolic link anywhere below base (it could lead a read or a write elsewhere)."""
    p = Path(base)
    for part in rel.split("/"):
        p = p / part
        if p.is_symlink():
            raise StageError(f"{p} is a symbolic link; staging does not follow links")
    return p


def item_files(base, item):
    """Sorted [(name relative to the item folder, path)] of the item's files; [] when there is no such folder."""
    folder = no_links(base, item)
    out = []

    def walk(d, rel):
        with os.scandir(d) as it:
            entries = list(it)
        for e in entries:
            if e.is_symlink():
                raise StageError(f"{e.path} is a symbolic link; staging does not follow links")
            if e.is_dir():
                if not is_loose(item) and e.name not in JUNK_DIRS:
                    walk(e.path, rel + e.name + "/")
            elif not e.is_file():
                raise StageError(f"{e.path} is not a regular file")
            elif not is_junk(e.name):
                out.append((rel + e.name, Path(e.path)))

    if folder.is_dir():
        walk(folder, "")
    return sorted(out)


def find_items(base):
    """Every item below base that holds at least one file."""
    base, found = Path(base), []

    def subdirs(rel):
        d = no_links(base, rel)
        if not d.is_dir():
            return []
        with os.scandir(d) as it:
            return sorted(e.name for e in it if e.is_dir() and e.name not in JUNK_DIRS and not e.name.startswith(TMP_PREFIX))

    found += ["content", "sources"]
    for typ in subdirs("content"):
        found += [f"content/{typ}"] + [f"content/{typ}/{i}" for i in subdirs(f"content/{typ}")]
    found += [f"sources/{s}" for s in subdirs("sources")]
    return sorted(i for i in found if item_files(base, i))


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(CHUNK), b""):
            h.update(chunk)
    return h.hexdigest()


def tree_hash(hashes):
    """One hash over every file's name and content hash. hashes is {name: sha256 hex}."""
    h = hashlib.sha256()
    for name in sorted(hashes):
        h.update(f"{name}\0{hashes[name]}\n".encode("utf-8", "surrogateescape"))
    return h.hexdigest()


def tree_of(files):
    return tree_hash({name: sha256_file(p) for name, p in files})


# ---- packing ----------------------------------------------------------------------------------------------------------
class HashingWriter:
    def __init__(self, f):
        self.f, self.sha, self.size = f, hashlib.sha256(), 0

    def write(self, data):
        self.sha.update(data)
        self.size += len(data)
        return self.f.write(data)

    def flush(self):
        self.f.flush()


def pack(files, out_path):
    """Write the deterministic tar.gz of files to out_path: (sha256, bytes). Sorted names, zero times and owners, one
    mode, no folder entries, gzip header without a name and with time 0."""
    with open(out_path, "wb") as raw:
        out = HashingWriter(raw)
        with gzip.GzipFile(filename="", mode="wb", compresslevel=6, fileobj=out, mtime=0) as gz:
            with tarfile.open(mode="w|", fileobj=gz, format=tarfile.GNU_FORMAT) as tar:
                for name, path in sorted(files):
                    info = tarfile.TarInfo(name)
                    info.mode, info.mtime, info.uid, info.gid, info.uname, info.gname = 0o644, 0, 0, 0, "", ""
                    with open(path, "rb") as f:
                        info.size = os.fstat(f.fileno()).st_size
                        tar.addfile(info, f)
    return out.sha.hexdigest(), out.size


def unpack(archive, folder, loose):
    """Unpack into the new folder `folder`: {name: sha256} of what was written. Only plain files with relative names that
    stay inside the folder are accepted; anything else refuses the whole archive."""
    hashes = {}
    try:
        with tarfile.open(archive, mode="r|gz") as tar:
            for m in tar:
                name = m.name
                parts = name.split("/")
                if not m.isreg() or m.sparse is not None:
                    raise StageError(f"unsafe archive member {name!r}: only plain files are accepted (no links, folders or devices)")
                if any(p in ("", ".", "..") or "\\" in p or "\0" in p for p in parts) or (loose and len(parts) > 1):
                    raise StageError(f"unsafe archive member {name!r}: it would be written outside the item's folder")
                if name in hashes:
                    raise StageError(f"unsafe archive member {name!r}: it appears twice")
                target = folder.joinpath(*parts)
                target.parent.mkdir(parents=True, exist_ok=True)
                h = hashlib.sha256()
                with tar.extractfile(m) as src, open(target, "xb") as dst:
                    for chunk in iter(lambda: src.read(CHUNK), b""):
                        h.update(chunk)
                        dst.write(chunk)
                hashes[name] = h.hexdigest()
    except (tarfile.TarError, zlib.error, EOFError, OSError) as e:
        raise StageError(f"cannot unpack the archive: {e}") from e
    return hashes


# ---- the lock file ----------------------------------------------------------------------------------------------------
def read_lock(path):
    try:
        data = json.loads(Path(path).read_text("utf-8"))
        items = data["items"]
    except (OSError, ValueError, KeyError, TypeError) as e:
        raise StageError(f"cannot read the lock file {path}: {e}") from e
    seen = set()
    for e in items:
        if not isinstance(e, dict) or set(e) != FIELDS:
            raise StageError(f"lock file entry with the wrong fields: {e!r}")
        check_item_path(e["path"])
        if e["path"] in seen:
            raise StageError(f"{e['path']} is in the lock file twice")
        seen.add(e["path"])
        if not all(isinstance(e[k], str) and re.fullmatch(r"[0-9a-f]{64}", e[k]) for k in ("archive_sha256", "tree_sha256")):
            raise StageError(f"{e['path']}: a hash in the lock file is not a SHA-256")
        if not all(isinstance(e[k], int) and e[k] > 0 for k in ("bytes", "files")):
            raise StageError(f"{e['path']}: bytes and files must be positive numbers")
    return items


def object_key(entry):
    return f"{KEY_PREFIX}{entry['path']}/{entry['archive_sha256']}.tar.gz"


def mb(n):
    return f"{n / 1e6:.1f} MB"


def lock(root, lock_path, repack=False, dry_run=False, log=print):
    """Write the lock file. An item whose files have not changed keeps its entry, so a machine whose zlib compresses
    differently does not rewrite archive hashes for nothing (--repack packs everything again)."""
    lock_path = Path(lock_path)
    old = {e["path"]: e for e in read_lock(lock_path)} if lock_path.exists() else {}
    items = find_items(root)
    if not items:
        raise StageError(f"no files under content/ or sources/ in {root}; the lock file is left as it is")
    entries = []
    with tempfile.TemporaryDirectory() as tmp:
        for item in items:
            files = item_files(root, item)
            tree = tree_of(files)
            prev = old.get(item)
            if prev and prev["tree_sha256"] == tree and prev["files"] == len(files) and not repack:
                entries.append(prev)
                continue
            digest, size = pack(files, Path(tmp) / "item.tar.gz")
            entry = {"path": item, "archive_sha256": digest, "bytes": size, "files": len(files), "tree_sha256": tree}
            entries.append(entry)
            if entry != prev:
                log(f"{'changed' if prev else 'new'}: {item} ({len(files)} files, {mb(size)})")
    for item in sorted(set(old) - set(items)):
        log(f"removed from the lock file (no local files): {item}")
    total = sum(e["bytes"] for e in entries)
    log(f"{len(entries)} items, {sum(e['files'] for e in entries)} files, {mb(total)} of archives")
    if dry_run:
        log("dry run: lock file not written")
    else:
        lines = ",\n".join("  " + json.dumps(e, ensure_ascii=False, sort_keys=True) for e in entries)
        lock_path.parent.mkdir(parents=True, exist_ok=True)
        lock_path.write_text('{"version": 1, "items": [\n' + lines + "\n]}\n", "utf-8", newline="\n")
    return entries


def check(base, entries):
    """What differs between the files below base and the lock file; [] when they match."""
    problems = []
    for e in entries:
        files = item_files(base, e["path"])
        if not files:
            problems.append(f"{e['path']}: missing")
        elif len(files) != e["files"] or tree_of(files) != e["tree_sha256"]:
            problems.append(f"{e['path']}: differs from the lock file ({len(files)} local files, {e['files']} locked)")
    locked = {e["path"] for e in entries}
    problems += [f"{i}: not in the lock file" for i in find_items(base) if i not in locked]
    return problems


# ---- the bucket -------------------------------------------------------------------------------------------------------
def list_objects(client, bucket):
    """{key: size} of everything under raw/."""
    out, token = {}, None
    while True:
        args = {"Bucket": bucket, "Prefix": KEY_PREFIX}
        if token:
            args["ContinuationToken"] = token
        r = client.list_objects_v2(**args)
        out.update((o["Key"], o["Size"]) for o in r.get("Contents", []))
        if not r.get("IsTruncated"):
            return out
        token = r["NextContinuationToken"]


def push(client, root, bucket, entries, dry_run=False, log=print):
    """Upload the locked archives that the bucket lacks. The local files must match the lock file."""
    problems = check(root, entries)
    if problems:
        raise StageError("the local files do not match the lock file; run `stage.py lock` first:\n  " + "\n  ".join(problems))
    remote = list_objects(client, bucket)
    wrong = [object_key(e) for e in entries if remote.get(object_key(e), e["bytes"]) != e["bytes"]]
    if wrong:
        raise StageError("objects on the bucket have the wrong size; they are never overwritten, so delete them by hand "
                         "and push again:\n  " + "\n  ".join(wrong))
    todo = [e for e in entries if object_key(e) not in remote]
    log(f"{len(entries)} items: {len(entries) - len(todo)} already on the bucket, {len(todo)} to upload ({mb(sum(e['bytes'] for e in todo))})")
    if dry_run:
        for e in todo:
            log(f"  would upload {object_key(e)} ({mb(e['bytes'])})")
        log("dry run: nothing uploaded")
        return todo
    with tempfile.TemporaryDirectory() as tmp:
        archive = Path(tmp) / "item.tar.gz"
        for e in todo:
            digest, size = pack(item_files(root, e["path"]), archive)  # one archive on disk at a time
            if (digest, size) != (e["archive_sha256"], e["bytes"]):
                raise StageError(f"{e['path']}: the archive packed here differs from the locked one (another zlib compresses "
                                 "differently). Run `stage.py lock --repack`, commit the lock file and push again.")
            client.upload_file(str(archive), bucket, object_key(e), ExtraArgs={"ContentType": "application/gzip"})
            log(f"  uploaded {e['path']} ({mb(size)})")
    after = list_objects(client, bucket)
    missing = [object_key(e) for e in entries if after.get(object_key(e)) != e["bytes"]]
    if missing:
        raise StageError("not on the bucket after the upload (or with the wrong size):\n  " + "\n  ".join(missing))
    log("all locked archives are on the bucket")
    return todo


def download(client, bucket, entry, path):
    """Stream one archive to disk and check its size and SHA-256."""
    key, h, size = object_key(entry), hashlib.sha256(), 0
    try:
        body = client.get_object(Bucket=bucket, Key=key)["Body"]
    except Exception as e:  # noqa: BLE001
        code = str(getattr(e, "response", {}).get("Error", {}).get("Code", ""))
        if code not in ("NoSuchKey", "404"):
            raise
        raise StageError(f"missing on the bucket: {key} (run `stage.py push` from a copy that has these files)") from e
    with open(path, "wb") as f:
        for chunk in iter(lambda: body.read(CHUNK), b""):
            size += len(chunk)
            if size > entry["bytes"]:
                break
            h.update(chunk)
            f.write(chunk)
    if size != entry["bytes"] or h.hexdigest() != entry["archive_sha256"]:
        raise StageError(f"checksum mismatch: {key} is not the archive in the lock file; nothing was written into place")


def pull(client, bucket, entries, dest, force=False, dry_run=False, log=print):
    """Fetch what dest lacks or has different. Every needed archive is downloaded and verified before the first file is
    moved into place. A local file that differs stops the pull unless force. Local files the lock does not know are left
    alone, but make the result a failure."""
    dest = Path(dest)
    need = []
    for e in entries:
        files = item_files(dest, e["path"])
        if len(files) != e["files"] or tree_of(files) != e["tree_sha256"]:
            need.append(e)
    log(f"{len(entries)} items: {len(entries) - len(need)} already match, {len(need)} to download ({mb(sum(e['bytes'] for e in need))})")
    if dry_run:
        for e in need:
            log(f"  would download {object_key(e)} ({mb(e['bytes'])})")
        log("dry run: nothing downloaded or written")
        return need
    if need:
        dest.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix=TMP_PREFIX, dir=dest) as tmp:  # same file system, so a move is atomic
            moves, conflicts = [], []
            for n, e in enumerate(need):
                archive, staged = Path(tmp) / f"{n}.tar.gz", Path(tmp) / str(n)
                download(client, bucket, e, archive)
                staged.mkdir()
                hashes = unpack(archive, staged, is_loose(e["path"]))
                archive.unlink()
                if len(hashes) != e["files"] or tree_hash(hashes) != e["tree_sha256"]:
                    raise StageError(f"{e['path']}: the archive's files do not match the lock file; nothing was written into place")
                for name, digest in sorted(hashes.items()):
                    rel = f"{e['path']}/{name}"
                    target = no_links(dest, rel)
                    if target.is_dir() or any(p.exists() and not p.is_dir() for p in target.parents):
                        raise StageError(f"{target}: a folder is where a file belongs, or the reverse; nothing was written")
                    if target.exists():
                        if sha256_file(target) == digest:
                            continue
                        conflicts.append(rel)
                    moves.append((staged / name, rel))
                log(f"  verified {e['path']} ({e['files']} files)")
            if conflicts and not force:
                raise StageError(f"{len(conflicts)} local files differ from the staged ones; nothing was written (--force "
                                 "overwrites them):\n  " + "\n  ".join(conflicts[:20]))
            for source, rel in moves:
                target = no_links(dest, rel)
                target.parent.mkdir(parents=True, exist_ok=True)
                os.replace(source, target)
            log(f"wrote {len(moves)} files ({len(conflicts)} overwritten)")
    problems = check(dest, entries)
    if problems:
        raise StageError("the folder does not match the lock file (nothing is ever deleted; look at these yourself):\n  "
                         + "\n  ".join(problems))
    log("the files match the lock file")
    return need


def make_client(endpoint):
    import s3_sync  # same endpoint handling, retries and key variables; boto3 is imported inside
    return s3_sync.make_client(endpoint)


def main(argv=None):
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--root", default=str(ROOT), help=argparse.SUPPRESS)
    common.add_argument("--lock-file", help=f"default: {LOCK}")
    bucket = argparse.ArgumentParser(add_help=False)
    bucket.add_argument("--bucket", default=os.environ.get("FILEBASE_BUCKET"))
    bucket.add_argument("--endpoint", default=os.environ.get("FILEBASE_ENDPOINT"))
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="command", required=True)
    p = sub.add_parser("lock", parents=[common], help="write the lock file")
    p.add_argument("--repack", action="store_true", help="pack every item again, also the unchanged ones")
    p.add_argument("--dry-run", action="store_true")
    p = sub.add_parser("check", parents=[common], help="do local files match the lock file?")
    p.add_argument("--into", help="check this folder instead of the repository")
    p = sub.add_parser("push", parents=[common, bucket], help="upload what the bucket lacks")
    p.add_argument("--dry-run", action="store_true", help="list the bucket, upload nothing")
    p = sub.add_parser("pull", parents=[common, bucket], help="download, verify, unpack")
    p.add_argument("--into", help="write below this folder instead of the repository")
    p.add_argument("--force", action="store_true", help="overwrite local files that differ")
    p.add_argument("--dry-run", action="store_true")
    a = ap.parse_args(argv)
    root = Path(a.root)
    lock_path = Path(a.lock_file) if a.lock_file else root / LOCK
    try:
        if a.command == "lock":
            lock(root, lock_path, a.repack, a.dry_run)
            return
        entries = read_lock(lock_path)
        if a.command == "check":
            problems = check(a.into or root, entries)
            if problems:
                raise StageError("\n  ".join(["the files do not match the lock file:"] + problems))
            print(f"{len(entries)} items, {sum(e['files'] for e in entries)} files match the lock file")
            return
        if not a.bucket or not a.endpoint:
            raise StageError("--bucket and --endpoint (or FILEBASE_BUCKET and FILEBASE_ENDPOINT) are required")
        name, endpoint = a.bucket.strip(), a.endpoint.strip().rstrip("/")  # a pasted value often carries a space
        client = make_client(endpoint)
        if a.command == "push":
            push(client, root, name, entries, a.dry_run)
        else:
            pull(client, name, entries, a.into or root, a.force, a.dry_run)
    except StageError as e:
        sys.exit(f"ERROR: {e}")


if __name__ == "__main__":
    main()
