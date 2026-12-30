#!/usr/bin/env python3
"""Stage the raw files (content/ and sources/) in a private S3 bucket (Filebase) as archives. Design: docs/HOSTING_DESIGN.md.

  stage.py lock  [--repack] [--dry-run]           write config/stage.lock.json from the local files
  stage.py check [--into DIR]                     do the local files match the lock file?
  stage.py push  [--over-file-limit] [--dry-run]  upload the archives the bucket lacks
  stage.py verify                                 download every locked pack and check its SHA-256 (nothing is kept)
  stage.py pull  [--into DIR] [--force] [--dry-run]   download, verify, unpack
  stage.py usage                                  what the bucket holds, by top folder
  stage.py prune prod|stage|raw ... [--keep ITEM] [--delete]   list (or delete) what is no longer used

An item is each content/<type>/<id>/ and each folder directly under sources/; loose files directly under content/,
content/<type>/ or sources/ are one item per folder. Items are grouped into packs, so that the bucket holds few objects:
the free plan allows 500 files and 5 GB. A pack is one deterministic tar.gz, stored as raw/packs/<sha256 of the archive>.tar.gz.
An item stays in its pack, so a change uploads only that pack again. Files are packed and unpacked byte for byte.
Only `prune --delete` ever deletes.

push, pull, verify, usage and prune take FILEBASE_ENDPOINT, FILEBASE_BUCKET, FILEBASE_ACCESS_KEY and FILEBASE_SECRET_KEY from the environment;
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
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOPS = ("content", "sources")
LOCK = "config/stage.lock.json"
KEY_PREFIX = "raw/"
TMP_PREFIX = ".stage-tmp-"                 # pull's working folder inside the destination; listed in .gitignore
JUNK_FILES = (".DS_Store",)                # what .gitignore already leaves out; never part of the raw files
JUNK_DIRS = ("__pycache__",)
CHUNK = 1 << 20
FIELDS = {"path", "pack", "files", "size", "tree_sha256"}
PACK_FIELDS = {"archive_sha256", "bytes"}
PACK_SIZE = 64_000_000                     # uncompressed bytes a pack is filled to; a larger item gets a pack to itself
SMALL_PACK = PACK_SIZE // 8                # a pack this small takes new items, although it has to be uploaded again
MAX_OBJECTS, MAX_BYTES = 500, 5_000_000_000    # Filebase's free plan, for the whole bucket
PRUNABLE = ("prod", "stage", "raw")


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


def item_of(name, items):
    """The item among `items` that the archive member `name` belongs to, or None."""
    parts = name.split("/")
    for n in range(min(len(parts) - 1, 3), 0, -1):
        item = "/".join(parts[:n])
        if item in items:
            return None if is_loose(item) and len(parts) > n + 1 else item
    return None


def unpack(archive, folder, items):
    """Unpack into the new folder `folder`: {name: sha256} of what was written. Only plain files with relative names that
    stay inside one of the pack's items are accepted; anything else refuses the whole archive."""
    hashes = {}
    try:
        with tarfile.open(archive, mode="r|gz") as tar:
            for m in tar:
                name = m.name
                parts = name.split("/")
                if not m.isreg() or m.sparse is not None:
                    raise StageError(f"unsafe archive member {name!r}: only plain files are accepted (no links, folders or devices)")
                if any(p in ("", ".", "..") or "\\" in p or "\0" in p for p in parts) or item_of(name, items) is None:
                    raise StageError(f"unsafe archive member {name!r}: it would be written outside the pack's items")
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
def is_hash(v):
    return isinstance(v, str) and re.fullmatch(r"[0-9a-f]{64}", v) is not None


def is_count(v):
    return isinstance(v, int) and v >= 0


def read_lock(path):
    """The packs of the lock file: [{"archive_sha256", "bytes", "items": [item entry, ...]}]."""
    try:
        data = json.loads(Path(path).read_text("utf-8"))
        if data.get("version") != 2:
            raise StageError(f"the lock file {path} has the old format (one archive per item); run `stage.py lock`")
        listed, items = list(data["packs"]), list(data["items"])
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as e:
        raise StageError(f"cannot read the lock file {path}: {e}") from e
    packs, seen = {}, set()
    for p in listed:
        if not isinstance(p, dict) or set(p) != PACK_FIELDS or not is_hash(p["archive_sha256"]) or not is_count(p["bytes"]) \
                or not p["bytes"] or p["archive_sha256"] in packs:
            raise StageError(f"bad pack in the lock file: {p!r}")
        packs[p["archive_sha256"]] = {**p, "items": []}
    for e in items:
        if not isinstance(e, dict) or set(e) != FIELDS:
            raise StageError(f"lock file entry with the wrong fields: {e!r}")
        check_item_path(e["path"])
        if e["path"] in seen:
            raise StageError(f"{e['path']} is in the lock file twice")
        seen.add(e["path"])
        if not is_hash(e["tree_sha256"]) or e["pack"] not in packs:
            raise StageError(f"{e['path']}: its hash or its pack in the lock file is wrong")
        if not is_count(e["files"]) or not e["files"] or not is_count(e["size"]):
            raise StageError(f"{e['path']}: files and size must be numbers")
        packs[e["pack"]]["items"].append(e)
    if any(not p["items"] for p in packs.values()):
        raise StageError("a pack in the lock file has no items")
    return list(packs.values())


def items_of(packs):
    return sorted((e for p in packs for e in p["items"]), key=lambda e: e["path"])


def object_key(pack_entry):
    return f"{KEY_PREFIX}packs/{pack_entry['archive_sha256']}.tar.gz"


def mb(n):
    return f"{n / 1e6:.1f} MB"


def pack_files(root, items):
    """The members of one pack: [(path from the root, file)]."""
    return [(f"{i}/{name}", p) for i in items for name, p in item_files(root, i)]


def group(sizes, trees, old):
    """Which items go in which pack: a list of sets of item paths. An item stays in the pack it is in. New items go into
    a pack that has to be uploaded again anyway (it changed, or it is small) when they fit, else into new packs."""
    packs, open_ = [], []
    for p in old:
        members = {e["path"] for e in p["items"] if e["path"] in sizes}
        if not members:
            continue
        packs.append(members)
        changed = len(members) != len(p["items"]) or any(trees[e["path"]] != e["tree_sha256"] for e in p["items"])
        total = sum(sizes[i] for i in members)
        if changed or total < SMALL_PACK:
            open_.append([members, total])
    placed = set().union(*packs) if packs else set()
    for item in sorted(set(sizes) - placed):
        slot = next((s for s in open_ if s[1] + sizes[item] <= PACK_SIZE), None)
        if slot is None:
            slot = [set(), 0]
            packs.append(slot[0])
            open_.append(slot)
        slot[0].add(item)
        slot[1] += sizes[item]
    return packs


def lock(root, lock_path, repack=False, dry_run=False, log=print):
    """Write the lock file. A pack whose items have not changed keeps its entry, so a machine whose zlib compresses
    differently does not rewrite archive hashes for nothing (--repack packs everything again)."""
    lock_path, old = Path(lock_path), []
    if lock_path.exists():
        try:
            old = read_lock(lock_path)
        except StageError as e:
            if "old format" not in str(e):
                raise
            log("the lock file has the old format: every item is grouped and packed anew")
    paths = find_items(root)
    if not paths:
        raise StageError(f"no files under content/ or sources/ in {root}; the lock file is left as it is")
    before = {e["path"]: e for e in items_of(old)}
    items = {}
    for item in paths:
        files = item_files(root, item)
        items[item] = {"path": item, "files": len(files), "size": sum(p.stat().st_size for _, p in files),
                       "tree_sha256": tree_of(files)}
        prev = before.get(item)
        if not prev or prev["tree_sha256"] != items[item]["tree_sha256"]:
            log(f"{'changed' if prev else 'new'}: {item} ({len(files)} files, {mb(items[item]['size'])})")
    for item in sorted(set(before) - set(items)):
        log(f"removed from the lock file (no local files): {item}")
    groups = group({i: e["size"] for i, e in items.items()}, {i: e["tree_sha256"] for i, e in items.items()}, old)
    same = {frozenset((e["path"], e["tree_sha256"]) for e in p["items"]): p for p in old}
    packs = []
    with tempfile.TemporaryDirectory() as tmp:
        for members in sorted(groups, key=min):
            prev = same.get(frozenset((i, items[i]["tree_sha256"]) for i in members))
            if prev and not repack:
                digest, size = prev["archive_sha256"], prev["bytes"]
            else:
                digest, size = pack(pack_files(root, members), Path(tmp) / "pack.tar.gz")
            packs.append({"archive_sha256": digest, "bytes": size,
                          "items": [{**items[i], "pack": digest} for i in sorted(members)]})
    total = sum(p["bytes"] for p in packs)
    log(f"{len(items)} items, {sum(e['files'] for e in items.values())} files, in {len(packs)} packs, {mb(total)} of archives")
    if dry_run:
        log("dry run: lock file not written")
    else:
        def lines(rows):
            return ",\n".join("  " + json.dumps(r, ensure_ascii=False, sort_keys=True) for r in rows)
        lock_path.parent.mkdir(parents=True, exist_ok=True)
        heads = [{k: p[k] for k in sorted(PACK_FIELDS)} for p in packs]
        lock_path.write_text('{"version": 2, "packs": [\n' + lines(heads) + '\n], "items": [\n' + lines(items_of(packs))
                             + "\n]}\n", "utf-8", newline="\n")
    return packs


def check(base, packs):
    """What differs between the files below base and the lock file; [] when they match."""
    problems, entries = [], items_of(packs)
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
def list_objects(client, bucket, prefix=""):
    """{key: size} of everything below prefix."""
    out, token = {}, None
    while True:
        args = {"Bucket": bucket, "Prefix": prefix}
        if token:
            args["ContinuationToken"] = token
        r = client.list_objects_v2(**args)
        out.update((o["Key"], o["Size"]) for o in r.get("Contents", []))
        if not r.get("IsTruncated"):
            return out
        token = r["NextContinuationToken"]


def push(client, root, bucket, packs, dry_run=False, log=print, over_file_limit=False):
    """Upload the locked packs that the bucket lacks. The local files must match the lock file."""
    problems = check(root, packs)
    if problems:
        raise StageError("the local files do not match the lock file; run `stage.py lock` first:\n  " + "\n  ".join(problems))
    remote = list_objects(client, bucket)
    wrong = [object_key(p) for p in packs if remote.get(object_key(p), p["bytes"]) != p["bytes"]]
    if wrong:
        raise StageError("objects on the bucket have the wrong size; they are never overwritten, so delete them by hand "
                         "and push again:\n  " + "\n  ".join(wrong))
    todo = [p for p in packs if object_key(p) not in remote]
    size = sum(p["bytes"] for p in todo)
    log(f"{len(packs)} packs: {len(packs) - len(todo)} already on the bucket, {len(todo)} to upload ({mb(size)})")
    count, used = len(remote) + len(todo), sum(remote.values()) + size
    log(f"the bucket would then hold {count} of {MAX_OBJECTS} files and {mb(used)} of {mb(MAX_BYTES)}")
    if dry_run:
        for p in todo:
            log(f"  would upload {object_key(p)} ({mb(p['bytes'])}, {len(p['items'])} items)")
    if todo and used > MAX_BYTES:
        raise StageError("that is over the free plan's size limit, so nothing was uploaded; see what can go with "
                         "`stage.py usage` and `stage.py prune`")
    if todo and count > MAX_OBJECTS:
        if not over_file_limit:
            raise StageError("that is over the free plan's file limit, so nothing was uploaded; see what can go with "
                             "`stage.py usage` and `stage.py prune`, or try --over-file-limit")
        log("over the file limit: trying anyway (--over-file-limit); the bucket may refuse an upload")
    if dry_run:
        log("dry run: nothing uploaded")
        return todo
    with tempfile.TemporaryDirectory() as tmp:
        archive = Path(tmp) / "pack.tar.gz"
        for n, p in enumerate(todo, 1):
            members = [e["path"] for e in p["items"]]
            digest, packed = pack(pack_files(root, members), archive)  # one archive on disk at a time
            if (digest, packed) != (p["archive_sha256"], p["bytes"]):
                raise StageError(f"{members[0]}: its pack made here differs from the locked one (another zlib compresses "
                                 "differently). Run `stage.py lock --repack`, commit the lock file and push again.")
            client.upload_file(str(archive), bucket, object_key(p), ExtraArgs={"ContentType": "application/gzip"})
            log(f"  uploaded {n} of {len(todo)}: {len(members)} items from {members[0]} ({mb(packed)})")
    after = list_objects(client, bucket, KEY_PREFIX)
    missing = [object_key(p) for p in packs if after.get(object_key(p)) != p["bytes"]]
    if missing:
        raise StageError("not on the bucket after the upload (or with the wrong size):\n  " + "\n  ".join(missing))
    log("all locked packs are on the bucket")
    return todo


def download(client, bucket, entry, path):
    """Stream one pack to disk and check its size and SHA-256."""
    with open(path, "wb") as f:
        read_pack(client, bucket, entry, f)


def read_pack(client, bucket, entry, out):
    """Stream one pack into out and check its size and SHA-256."""
    key, h, size = object_key(entry), hashlib.sha256(), 0
    try:
        body = client.get_object(Bucket=bucket, Key=key)["Body"]
    except Exception as e:  # noqa: BLE001
        code = str(getattr(e, "response", {}).get("Error", {}).get("Code", ""))
        if code not in ("NoSuchKey", "404"):
            raise
        raise StageError(f"missing on the bucket: {key} (run `stage.py push` from a copy that has these files)") from e
    for chunk in iter(lambda: body.read(CHUNK), b""):
        size += len(chunk)
        if size > entry["bytes"]:
            break
        h.update(chunk)
        out.write(chunk)
    if size != entry["bytes"] or h.hexdigest() != entry["archive_sha256"]:
        raise StageError(f"checksum mismatch: {key} is not the archive in the lock file; nothing was written into place")


class Discard:
    def write(self, data):
        pass


def verify(client, bucket, packs, log=print):
    """Download every locked pack and check its size and SHA-256. Nothing is written to disk."""
    bad = []
    for n, p in enumerate(packs, 1):
        try:
            read_pack(client, bucket, p, Discard())
        except StageError as e:
            bad.append(str(e))
            log(f"  {n} of {len(packs)}: FAILED {e}")
        else:
            log(f"  {n} of {len(packs)}: ok, {len(p['items'])} items ({mb(p['bytes'])})")
    if bad:
        raise StageError(f"{len(bad)} of {len(packs)} packs are missing or wrong on the bucket; do not prune raw/:\n  "
                         + "\n  ".join(bad))
    items = items_of(packs)
    log(f"verified: all {len(packs)} packs are on the bucket and match the lock file "
        f"({len(items)} items, {sum(e['files'] for e in items)} files)")


def pull(client, bucket, packs, dest, force=False, dry_run=False, log=print):
    """Fetch what dest lacks or has different. Every needed pack is downloaded and verified before the first file is
    moved into place. A local file that differs stops the pull unless force. Local files the lock does not know are left
    alone, but make the result a failure."""
    dest = Path(dest)

    def differs(e):
        files = item_files(dest, e["path"])
        return len(files) != e["files"] or tree_of(files) != e["tree_sha256"]

    wanted = {e["path"] for e in items_of(packs) if differs(e)}
    need = [p for p in packs if any(e["path"] in wanted for e in p["items"])]
    total = len(items_of(packs))
    log(f"{total} items: {total - len(wanted)} already match; {len(need)} packs to download ({mb(sum(p['bytes'] for p in need))})")
    if dry_run:
        for p in need:
            log(f"  would download {object_key(p)} ({mb(p['bytes'])})")
        log("dry run: nothing downloaded or written")
        return need
    if need:
        dest.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix=TMP_PREFIX, dir=dest) as tmp:  # same file system, so a move is atomic
            moves, conflicts = [], []
            for n, p in enumerate(need):
                archive, staged = Path(tmp) / f"{n}.tar.gz", Path(tmp) / str(n)
                download(client, bucket, p, archive)
                staged.mkdir()
                members = {e["path"] for e in p["items"]}
                hashes = unpack(archive, staged, members)
                archive.unlink()
                by_item = {i: {} for i in members}
                for name, digest in hashes.items():
                    item = item_of(name, members)
                    by_item[item][name[len(item) + 1:]] = digest
                for e in p["items"]:
                    got = by_item[e["path"]]
                    if len(got) != e["files"] or tree_hash(got) != e["tree_sha256"]:
                        raise StageError(f"{e['path']}: the archive's files do not match the lock file; nothing was written into place")
                for rel, digest in sorted(hashes.items()):
                    target = no_links(dest, rel)
                    if target.is_dir() or any(q.exists() and not q.is_dir() for q in target.parents):
                        raise StageError(f"{target}: a folder is where a file belongs, or the reverse; nothing was written")
                    if target.exists():
                        if sha256_file(target) == digest:
                            continue
                        conflicts.append(rel)
                    moves.append((staged / rel, rel))
                log(f"  verified {n + 1} of {len(need)} ({len(hashes)} files)")
            if conflicts and not force:
                raise StageError(f"{len(conflicts)} local files differ from the staged ones; nothing was written (--force "
                                 "overwrites them):\n  " + "\n  ".join(conflicts[:20]))
            for source, rel in moves:
                target = no_links(dest, rel)
                target.parent.mkdir(parents=True, exist_ok=True)
                os.replace(source, target)
            log(f"wrote {len(moves)} files ({len(conflicts)} overwritten)")
    problems = check(dest, packs)
    if problems:
        raise StageError("the folder does not match the lock file (nothing is ever deleted; look at these yourself):\n  "
                         + "\n  ".join(problems))
    log("the files match the lock file")
    return need


# ---- the bucket's limits ----------------------------------------------------------------------------------------------
def usage(client, bucket, log=print):
    """Objects and bytes by top folder."""
    found = list_objects(client, bucket)
    tops = {}
    for key, size in found.items():
        top = key.split("/")[0] + "/" if "/" in key else "(top level)"
        n, total = tops.get(top, (0, 0))
        tops[top] = (n + 1, total + size)
    for top, (n, total) in sorted(tops.items()):
        log(f"{top:16} {n:7} files  {mb(total):>12}")
        if top == KEY_PREFIX:
            for label, packed in (("packs", True), ("old, per item", False)):
                sizes = [v for k, v in found.items() if k.startswith(KEY_PREFIX) and k.startswith(f"{KEY_PREFIX}packs/") == packed]
                log(f"  {label:14} {len(sizes):7} files  {mb(sum(sizes)):>12}")
    log(f"{'total':16} {len(found):7} files  {mb(sum(found.values())):>12}   (free plan: {MAX_OBJECTS} files, {mb(MAX_BYTES)})")
    return tops


def prune(client, bucket, folders, root, lock_path, delete=False, log=print, workers=8, keep_items=()):
    """What is no longer used below prod/, stage/ or raw/; deleted only with delete=True. Under raw/, whatever the lock
    file names is kept, and the local files must match that lock file, so that everything deleted here can be replaced.
    keep_items also keeps the old per-item archives of those items (raw/<item>/...)."""
    unknown = sorted(set(folders) - set(PRUNABLE))
    if unknown or not folders:
        raise StageError(f"prune takes only {', '.join(PRUNABLE)}, not {', '.join(unknown) or 'nothing'}")
    keep = set()
    if keep_items and "raw" not in folders:
        raise StageError("--keep goes with raw")
    for item in keep_items:
        check_item_path(item)
    if "raw" in folders:
        packs = read_lock(lock_path)
        problems = check(root, packs)
        if problems:
            raise StageError("raw/ is pruned only from a copy whose files match the lock file:\n  " + "\n  ".join(problems[:20]))
        keep = {object_key(p) for p in packs}
    gone = {}
    for folder in dict.fromkeys(folders):
        found = list_objects(client, bucket, folder + "/")
        if folder == "raw":
            for item in keep_items:
                mine = {k for k in found if k.rsplit("/", 1)[0] == KEY_PREFIX + item}
                if not mine:
                    raise StageError(f"--keep {item}: there is no old archive of it on the bucket, so nothing was deleted")
                keep |= mine
        old = {k: v for k, v in found.items() if k.startswith(folder + "/") and k not in keep}
        log(f"{folder}/: {len(found)} files, {len(old)} not used ({mb(sum(old.values()))}), {len(found) - len(old)} kept")
        for k in sorted(old)[:5]:
            log(f"  e.g. {k}")
        gone.update(old)
    if not delete:
        log(f"nothing deleted; add --delete to delete these {len(gone)} files. This cannot be undone.")
        return sorted(gone)
    with ThreadPoolExecutor(workers) as ex:
        for n, _ in enumerate(ex.map(lambda k: client.delete_object(Bucket=bucket, Key=k), sorted(gone)), 1):
            if n % 500 == 0 or n == len(gone):
                log(f"  deleted {n} of {len(gone)}")
    left = set(gone) & set(list_objects(client, bucket))
    if left:
        raise StageError(f"{len(left)} files are still on the bucket; run the same command again")
    return sorted(gone)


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
    p.add_argument("--over-file-limit", action="store_true", help="upload even past the file limit (never past the size)")
    p = sub.add_parser("pull", parents=[common, bucket], help="download, verify, unpack")
    p.add_argument("--into", help="write below this folder instead of the repository")
    p.add_argument("--force", action="store_true", help="overwrite local files that differ")
    p.add_argument("--dry-run", action="store_true")
    sub.add_parser("verify", parents=[common, bucket], help="download every locked pack and check it")
    sub.add_parser("usage", parents=[common, bucket], help="what the bucket holds, by top folder")
    p = sub.add_parser("prune", parents=[common, bucket], help="list or delete what is no longer used")
    p.add_argument("folders", nargs="+", choices=PRUNABLE)
    p.add_argument("--keep", action="append", default=[], metavar="ITEM",
                   help="with raw: also keep the old per-item archives of this item, such as sources/wiktionary")
    p.add_argument("--delete", action="store_true", help="really delete; without it the files are only listed")
    a = ap.parse_args(argv)
    root = Path(a.root)
    lock_path = Path(a.lock_file) if a.lock_file else root / LOCK
    try:
        if a.command == "lock":
            lock(root, lock_path, a.repack, a.dry_run)
            return
        packs = read_lock(lock_path) if a.command in ("check", "push", "pull", "verify") else []
        if a.command == "check":
            problems = check(a.into or root, packs)
            if problems:
                raise StageError("\n  ".join(["the files do not match the lock file:"] + problems))
            print(f"{len(items_of(packs))} items, {sum(e['files'] for e in items_of(packs))} files match the lock file")
            return
        if not a.bucket or not a.endpoint:
            raise StageError("--bucket and --endpoint (or FILEBASE_BUCKET and FILEBASE_ENDPOINT) are required")
        name, endpoint = a.bucket.strip(), a.endpoint.strip().rstrip("/")  # a pasted value often carries a space
        client = make_client(endpoint)
        if a.command == "push":
            push(client, root, name, packs, a.dry_run, over_file_limit=a.over_file_limit)
        elif a.command == "pull":
            pull(client, name, packs, a.into or root, a.force, a.dry_run)
        elif a.command == "verify":
            verify(client, name, packs)
        elif a.command == "usage":
            usage(client, name)
        else:
            prune(client, name, a.folders, root, lock_path, a.delete, keep_items=a.keep)
    except StageError as e:
        sys.exit(f"ERROR: {e}")


if __name__ == "__main__":
    main()
