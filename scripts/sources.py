#!/usr/bin/env python3
"""Keep, convert and document the Bible texts listed in config/sources.json. Standard library + git only.

  python3 scripts/sources.py status               what is configured, pinned, fetched and imported
  python3 scripts/sources.py sync                 download anything missing from sources/, then import every enabled item
  python3 scripts/sources.py fetch [id ...]       download again into sources/
  python3 scripts/sources.py import [id ...]      convert from sources/ (no network)
  python3 scripts/sources.py pin [--repo KEY]     move the pinned commit to the upstream's current HEAD (then review the diff)
  python3 scripts/sources.py notices              rewrite NOTICE.md from the registry

The upstream files are kept in this repository under sources/<repo>/, so converting and building never depend on
the upstream still existing. The network is only needed to add a text or to move to a newer pinned commit: `git`
fetches it into .cache/ and the files are copied into sources/. The license and source links written into each
content/<type>/<id>/meta.json point at the pinned commit. To fetch from your own fork, set its URL under "forks" in
config/sources.json and config/sources.d/*.json (see docs/SOURCES.md).
"""
import argparse
import datetime
import hashlib
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import commentary  # noqa: E402
import convert  # noqa: E402
import errata as corrections  # noqa: E402
import parallels  # noqa: E402
import versify  # noqa: E402
from canon import NAMES, OT, ORDER  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
REG = ROOT / "config" / "sources.json"
FRAG = ROOT / "config" / "sources.d"  # one JSON file per import task; merged by load()
_PARTS = {}   # fragment file name -> its other keys
_OWNER = {}   # "item:<id>" / "repo:<key>" -> fragment file name, for entries that did not come from sources.json
CACHE = ROOT / ".cache" / "sources"  # scratch git clones, only used while downloading
RAW = ROOT / "sources"  # committed copies of the upstream files
CONTENT = ROOT / "content"
GEN = "text.generated.json"
GENRED = "redletter.generated.json"
GENCOMM = "commentary.generated.json"
GENXREF = "xrefs.generated.json"
GENPAR = "parallels.generated.json"


def generated(item):
    return {"commentary": GENCOMM, "crossrefs": GENXREF, "parallels": GENPAR}.get(item["type"], GEN)


# ---- registry ----------------------------------------------------------------------------------------------------
def fragment_files():
    return sorted(FRAG.glob("*.json")) if FRAG.is_dir() else []


def load():
    """The registry: config/sources.json plus the items (and repos) of config/sources.d/*.json in file-name order.

    A fragment is {"items": [...], "repos": {...}} (both optional) or a bare list of items. Fragment items go after the
    main items. A repeated item id, or a repeated repo key, stops the run. `save` writes each part back to its own file.
    """
    reg = json.loads(REG.read_text(encoding="utf-8"))
    owner = {i["id"]: REG.name for i in reg["items"]}
    repo_owner = {k: REG.name for k in reg.get("repos", {})}
    _PARTS.clear()
    for f in fragment_files():
        frag = json.loads(f.read_text(encoding="utf-8"))
        if isinstance(frag, list):
            frag = {"items": frag}
        _PARTS[f.name] = {k: v for k, v in frag.items() if k not in ("items", "repos")}
        for it in frag.get("items", []):
            if it["id"] in owner:
                sys.exit(f"Duplicate item id {it['id']!r}: in {owner[it['id']]} and {f.name}.")
            owner[it["id"]] = f.name
            reg["items"].append(it)
        for k, r in (frag.get("repos") or {}).items():
            if k in repo_owner:
                sys.exit(f"Duplicate repo key {k!r}: in {repo_owner[k]} and {f.name}.")
            repo_owner[k] = f.name
            reg.setdefault("repos", {})[k] = r
    _OWNER.clear()
    _OWNER.update({"item:" + i: n for i, n in owner.items() if n != REG.name})
    _OWNER.update({"repo:" + k: n for k, n in repo_owner.items() if n != REG.name})
    return reg


def save(reg):
    """Write the main file without fragment items or repos; write each fragment back with its own entries."""
    main = dict(reg)
    main["items"] = [i for i in reg["items"] if "item:" + i["id"] not in _OWNER]
    main["repos"] = {k: r for k, r in reg.get("repos", {}).items() if "repo:" + k not in _OWNER}
    REG.write_text(json.dumps(main, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    for f in fragment_files():
        frag = dict(_PARTS.get(f.name, {}))
        frag["items"] = [i for i in reg["items"] if _OWNER.get("item:" + i["id"]) == f.name]
        repos = {k: r for k, r in reg.get("repos", {}).items() if _OWNER.get("repo:" + k) == f.name}
        if repos:
            frag["repos"] = repos
        text = json.dumps(frag, ensure_ascii=False, indent=1) + "\n"
        if f.read_text(encoding="utf-8") != text and (frag["items"] or repos):
            f.write_text(text, encoding="utf-8")


def repo_url(reg, key):
    return (reg.get("forks") or {}).get(key) or reg["repos"][key]["url"]


def pick(reg, ids, include_disabled=False):
    items = reg["items"]
    if ids:
        known = {i["id"] for i in items}
        bad = [i for i in ids if i not in known]
        if bad:
            sys.exit(f"Unknown id(s): {', '.join(bad)}. Run `python3 scripts/sources.py status` for the list.")
        return [i for i in items if i["id"] in ids]
    return [i for i in items if i.get("enabled", True) or include_disabled]


def git(*args, cwd=None, check=True):
    p = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True)
    if check and p.returncode:
        sys.exit(f"git {' '.join(args)} failed:\n{p.stderr.strip() or p.stdout.strip()}")
    return p


def patterns(item):
    """Sparse-checkout patterns (gitignore style, anchored at the repo root) for one registry item."""
    if item.get("sparse"):
        return list(item["sparse"])
    path = item["path"].strip("/")
    is_dir = item["format"] in ("fordham-json", "freebible-json", "morphgnt", "morphhb")
    pats = ["/" + path + ("/" if is_dir and path != "." else "")]
    return pats + ["/" + p for p in item.get("extra_files", [])]


def source_path(item):
    return RAW / item["repo"] / ("" if item["path"] == "." else item["path"])


# ---- fetch -------------------------------------------------------------------------------------------------------
def fetch_download(reg, key):
    """A "repo" that is one file on a web site (eBible's USFX zips): `download` is the file name, `url` where it is, `ref`
    its SHA-256 as downloaded, and `extract` the members to unpack beside it. The zip is kept as downloaded."""
    import urllib.request
    import zipfile
    r = reg["repos"][key]
    data = urllib.request.urlopen(urllib.request.Request(r["url"], headers={"User-Agent": "bible-study-catalogue-script"}), timeout=120).read()
    if hashlib.sha256(data).hexdigest() != r["ref"]:
        sys.exit(f"{key}: {r['url']} has SHA-256 {hashlib.sha256(data).hexdigest()}, but config/sources.json pins {r['ref']}")
    shutil.rmtree(RAW / key, ignore_errors=True)
    (RAW / key).mkdir(parents=True)
    (RAW / key / r["download"]).write_bytes(data)
    with zipfile.ZipFile(RAW / key / r["download"]) as z:
        for name in r["extract"]:
            if "/" in name or "\\" in name or name.startswith("."):
                sys.exit(f"{key}: refusing to unpack {name!r}")
            (RAW / key / name).write_bytes(z.read(name))
    (RAW / key / "COMMIT").write_text(r["ref"] + "\n", encoding="utf-8")


def fetch_repo(reg, key, items):
    if reg["repos"][key].get("download"):
        return fetch_download(reg, key)
    sha = reg["repos"][key]["ref"]
    url = repo_url(reg, key)
    d = CACHE / key
    d.mkdir(parents=True, exist_ok=True)
    if not (d / ".git").exists():
        git("init", "-q", cwd=d)
        git("sparse-checkout", "init", "--no-cone", cwd=d)
    if git("remote", cwd=d).stdout.split():
        git("remote", "set-url", "origin", url, cwd=d)
    else:
        git("remote", "add", "origin", url, cwd=d)
    # README and license files travel with the data: they are the record of what the upstream allowed.
    pats = sorted({p for it in items for p in patterns(it)} | {"/README*", "/LICENSE*"})
    git("sparse-checkout", "set", "--no-cone", *pats, cwd=d)
    if git("cat-file", "-e", f"{sha}^{{commit}}", cwd=d, check=False).returncode:
        print(f"  {key}: fetching {sha[:10]} from {url}")
        p = git("fetch", "-q", "--depth", "1", "--filter=blob:none", "origin", sha, cwd=d, check=False)
        if p.returncode:
            sys.exit(f"Could not fetch commit {sha} from {url}.\n{p.stderr.strip()}\n"
                     "If this is a fork, make sure it contains that commit (sync the fork with its upstream first).")
    git("checkout", "-q", "--detach", sha, cwd=d)
    head = git("rev-parse", "HEAD", cwd=d).stdout.strip()
    if head != sha:
        sys.exit(f"{key}: checked out {head}, expected {sha}")
    vendor(key, sha)
    missing = [it["id"] for it in items if not source_path(it).exists()]
    if missing:
        sys.exit(f"{key}: path not found at the pinned commit for: {', '.join(missing)}. Check `path` in config/sources.json.")


def vendor(key, sha):
    """Replace sources/<repo> with the files just checked out, and record the commit they came from."""
    # A symbolic link would be copied as whatever it points at on this computer, and then published.
    links = [str(p.relative_to(CACHE / key)) for p in (CACHE / key).rglob("*") if p.is_symlink() and ".git" not in p.parts[len(CACHE.parts):]]
    if links:
        sys.exit(f"{key}: the upstream has symbolic links, which are not accepted: {', '.join(links[:5])}")
    shutil.rmtree(RAW / key, ignore_errors=True)
    shutil.copytree(CACHE / key, RAW / key, ignore=shutil.ignore_patterns(".git"))
    (RAW / key / "COMMIT").write_text(sha + "\n", encoding="utf-8")


def vendored_commit(key):
    f = RAW / key / "COMMIT"
    return f.read_text(encoding="utf-8").strip() if f.exists() else None


def cmd_fetch(a, reg=None, only_missing=False):
    reg = reg or load()
    wanted = pick(reg, a.ids)
    if only_missing:
        wanted = [i for i in wanted if vendored_commit(i["repo"]) != reg["repos"][i["repo"]]["ref"] or not source_path(i).exists()]
    repos = sorted({i["repo"] for i in wanted})
    for key in repos:
        # sources/<repo> is replaced as a whole, so fetch every enabled text of that repo, not only the ones asked for
        asked = [i for i in wanted if i["repo"] == key]
        enabled = [i for i in reg["items"] if i["repo"] == key and i.get("enabled", True)]
        fetch_repo(reg, key, list({i["id"]: i for i in enabled + asked}.values()))
    print(f"Fetched {len(repos)} repo(s) into {RAW.relative_to(ROOT)}/" if repos else f"{RAW.relative_to(ROOT)}/ is complete: nothing to download")


# ---- import ------------------------------------------------------------------------------------------------------
def coverage(tagged):
    """(human text, partial?) describing which books a text contains."""
    ids = [b["osisID"] for b in tagged["books"]]
    ot = sum(1 for b in ids if b in OT)
    nt = sum(1 for b in ids if b in NAMES and b not in OT)
    other = len(ids) - ot - nt
    miss = lambda pool: [b for b in pool if b not in ids]  # noqa: E731
    if ot == 39 and nt == 27:
        return "Complete: 66 books" + (f" plus {other} deuterocanonical or other books" if other else ""), False
    if ot == 0 and nt >= 1:
        m = miss(ORDER[39:])
        if nt == 27:
            return "New Testament only (27 books)", False
        return (f"New Testament only: {nt} of 27 books" + (f" (missing {', '.join(m)})" if 0 < len(m) <= 4 else "")), True
    if nt == 0 and ot >= 1:
        m = miss(OT)
        if ot == 39:
            return "Old Testament only (39 books)", False
        return (f"Old Testament only: {ot} of 39 books" + (f" (missing {', '.join(m)})" if 0 < len(m) <= 4 else "")), True
    return f"Partial: {ot} of 39 Old Testament and {nt} of 27 New Testament books", True


def blob_url(reg, it):
    if reg["repos"][it["repo"]].get("download"):
        return reg["repos"][it["repo"]]["url"]
    base = repo_url(reg, it["repo"])   # the fork when one is configured: that is where the pinned commit lives
    sha = reg["repos"][it["repo"]]["ref"]
    kind = "tree" if it["path"] == "." or it["format"] in ("fordham-json", "freebible-json", "morphgnt", "morphhb") else "blob"
    return f"{base}/{kind}/{sha}" + ("" if it["path"] == "." else "/" + it["path"].replace(" ", "%20"))


def build_key(reg, it):
    h = hashlib.sha1()
    fixed = corrections.verses("text/" + it["id"])  # config/errata.tsv: a changed row imports the text again
    h.update(json.dumps({**it, "errata": fixed} if fixed else it, sort_keys=True).encode())
    h.update(reg["repos"][it["repo"]]["ref"].encode())
    code = {"commentary": ("commentary.py",), "parallels": ("parallels.py", "versify.py")}.get(it["type"], ("convert.py",))
    if it["format"] == "usfx-lxx":
        code += ("lxx_greek.py", "import_brenton.py", "versify.py")
    for f in (*code, "canon.py"):
        h.update((Path(__file__).resolve().parent / f).read_bytes())
    return h.hexdigest()[:12]


def apply_errata(tagged, errata):
    """Replace verses the source file has wrong: {"1Sam.17.20": "text"}, from config/errata.tsv."""
    left = dict(errata)
    for b in tagged["books"]:
        for ch in b["chapters"]:
            for v in ch["verses"]:
                text = left.pop(f"{b['osisID']}.{ch['n']}.{v['n']}", None)
                if text is not None:
                    v.pop("w", None)
                    v["t"] = text
    if left:
        sys.exit(f"errata for verses the source does not have: {', '.join(left)}")


def kjv_refs(xrefs):
    """The source follows newer English Bibles where they differ from the KJV's verse numbers."""
    def one(ref):
        parts = []
        for r in ref.split("-"):
            b, c, v = r.split(".")
            b, c, v = versify.KJV_MOVES.get((b, int(c), int(v)), (b, int(c), int(v)))
            parts.append(f"{b}.{c}.{v}")
        return parts[0] if len(set(parts)) == 1 else "-".join(parts)

    def per_book(ref):  # "2Chr.36.21-Ezra.1.2" becomes one range in each book
        a, _, z = ref.partition("-")
        if not z or a.split(".")[0] == z.split(".")[0]:
            return [ref]
        counts = versify.kjv_counts()
        book, start = a.split(".")[0], z.split(".")[0]
        last = max(c for b, c in counts if b == book)
        return [one(f"{a}-{book}.{last}.{counts[(book, last)]}"), one(f"{start}.1.1-{z}")]
    out = {}
    for ref, targets in xrefs.items():
        merged = out.setdefault(one(ref), [])
        merged.extend(t for x in targets for t in per_book(one(x)) if t not in merged)
    return out


def find_content(item_id):
    return [p.parent for p in CONTENT.glob("*/*/meta.json") if p.parent.name == item_id]


def write_json(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


def import_item(reg, it, force=False, adopt=False):
    d = CONTENT / it["type"] / it["id"]
    others = [p for p in find_content(it["id"]) if p != d]
    if others:
        print(f"  SKIP {it['id']}: id already used by {others[0].relative_to(ROOT)}; rename it in config/sources.json")
        return False
    mf = d / "meta.json"
    old = json.loads(mf.read_text(encoding="utf-8")) if mf.exists() else {}
    if old and old.get("managed") != "sources" and not adopt:
        print(f"  SKIP {it['id']}: {mf.relative_to(ROOT)} was not created by this tool (use --adopt to replace it)")
        return False
    key = build_key(reg, it)
    if not force and old.get("build_key") == key and (d / generated(it)).exists():
        print(f"  {it['id']}: up to date")
        return True
    src = source_path(it)
    if not src.exists() or vendored_commit(it["repo"]) != reg["repos"][it["repo"]]["ref"]:
        print(f"  SKIP {it['id']}: not in sources/ at the pinned commit (run `python3 scripts/sources.py fetch {it['id']}`)")
        return False

    fmt = it["format"]
    if it["type"] == "commentary":
        if fmt != "mhenry-md":
            sys.exit(f"{it['id']}: unknown commentary format {fmt}")
        data = commentary.mhenry_to_commentary(src)
        d.mkdir(parents=True, exist_ok=True)
        write_json(d / GENCOMM, data)
        chapters = sum(len(c) for c in data.values())
        write_meta(reg, it, mf, key, GENCOMM, coverage=f"{len(data)} books, {chapters} chapters")
        print(f"  {it['id']}: {len(data)} books, {chapters} chapters, {(d / GENCOMM).stat().st_size / 1e6:.1f} MB")
        return True

    if it["type"] == "crossrefs":
        if fmt != "openbible":
            sys.exit(f"{it['id']}: unknown cross-reference format {fmt}")
        data = kjv_refs(convert.openbible_to_xrefs(src, top=None))  # every link with a positive vote, best first
        d.mkdir(parents=True, exist_ok=True)
        write_json(d / GENXREF, data)
        links = sum(len(v) for v in data.values())
        write_meta(reg, it, mf, key, GENXREF, coverage=f"{links:,} links from {len(data):,} verses")
        print(f"  {it['id']}: {links:,} links from {len(data):,} verses, {(d / GENXREF).stat().st_size / 1e6:.1f} MB")
        return True

    if it["type"] == "parallels":
        if fmt != "ubs-parallels":
            sys.exit(f"{it['id']}: unknown parallel-passage format {fmt}")
        data = parallels.convert(src)
        d.mkdir(parents=True, exist_ok=True)
        write_json(d / GENPAR, data)
        for ref in data["unmapped"]:
            print(f"    note: no English verse for {ref}")
        write_meta(reg, it, mf, key, GENPAR, coverage=f"{len(data['groups']):,} groups")
        print(f"  {it['id']}: {len(data['groups']):,} groups, {len(data['unmapped'])} unmapped, {(d / GENPAR).stat().st_size / 1e6:.1f} MB")
        return True

    red, extra, extra_files = {}, {}, {}
    if fmt in ("usfx", "zefania", "osis", "usx", "usfm"):
        tagged, red, info = convert.convert_bible(src, fmt, it.get("books"))
        for w in info["warnings"][:3]:
            print(f"    note: {w}")
    elif fmt == "usfx-lxx":  # LANG-02: Brenton's Greek text, placed as the English Brenton is (scripts/lxx_greek.py)
        import lxx_greek
        tagged, extra_files["labels.json"] = lxx_greek.to_tagged(src)
    elif fmt == "fordham-json":
        tagged = convert.fordham_to_tagged(src)
    elif fmt == "morphhb":
        tagged = convert.morphhb_to_tagged(src)
    elif fmt == "freebible-json":
        tagged = convert.freebible_to_tagged(src)
    elif fmt == "scrollmapper":
        tagged = convert.scrollmapper_to_tagged(src)
    elif fmt == "morphgnt":
        bridge = {}
        bf = CONTENT / it["bridge_from"] / "text.json" if it.get("bridge_from") else None
        if bf and bf.exists():
            bridge = convert.strongs_bridge(json.loads(bf.read_text(encoding="utf-8")))
        elif bf:
            print(f"    note: {bf.relative_to(ROOT)} not found, so Strong's numbers cannot be linked. Run the migration, then re-run this import.")
        tagged, st = convert.morphgnt_to_tagged(src, bridge)
        if st["linked"]:
            extra["note"] = f"Strong's numbers were linked for {st['linked'] * 100 // st['words']}% of words by matching lemmas with the Nestle 1904 text."
        else:
            it = {**it, "tagging": "none"}
    else:
        sys.exit(f"{it['id']}: unknown format {fmt}")

    apply_errata(tagged, corrections.verses("text/" + it["id"]))
    cov, partial = coverage(tagged)
    d.mkdir(parents=True, exist_ok=True)
    write_json(d / GEN, tagged)
    for name, data in extra_files.items():
        write_json(d / name, data)
    for stale in (d / GENRED,):
        stale.unlink(missing_ok=True)
    if red:
        write_json(d / GENRED, red)
    for rel in it.get("extra_files", []):
        s = RAW / it["repo"] / rel
        if s.exists():
            shutil.copyfile(s, d / "upstream-license.json")

    write_meta(reg, it, mf, key, GEN, coverage=cov, partial=partial, **({"redfile": GENRED} if red else {}), **extra)
    nred = f", {len(red)} red-letter verses" if red else ""
    print(f"  {it['id']}: {cov}{nred}, {(d / GEN).stat().st_size / 1e6:.1f} MB")
    return True


def write_meta(reg, it, mf, key, file, **extra):
    r = reg["repos"][it["repo"]]
    meta = {k: it[k] for k in ("id", "type", "name", "short", "lang", "region", "script", "year", "license", "license_url", "license_url_2",
                              "attribution", "description", "tagging", "share_alike", "machine_translation", "order", "versification", "rights") if k in it}
    meta.update({k: it[k] for k in ("via", "via_url", "publisher", "publisher_url") if it.get(k)})
    meta.update(
        source=f"{r['url'].split('github.com/')[-1]} · {it['path']}" if it["path"] != "." else r["url"].split("github.com/")[-1],
        source_url=blob_url(reg, it), repo_url=r["url"], commit=r["ref"], path=it["path"],
        managed="sources", build_key=key, file=file, **extra)
    if it.get("note"):
        meta["note"] = (meta.get("note", "") + " " + it["note"]).strip()
    write_json(mf, {k: v for k, v in meta.items() if v not in (None, "")})


def cmd_import(a, reg=None):
    reg = reg or load()
    ok = sum(import_item(reg, it, a.force, a.adopt) for it in pick(reg, a.ids))
    print(f"Imported {ok} item(s). Next: python3 scripts/build.py")


def cmd_sync(a):
    reg = load()
    cmd_fetch(a, reg, only_missing=True)
    cmd_import(a, reg)


# ---- status / pin / notices ----------------------------------------------------------------------------------------
def cmd_status(a):
    reg = load()
    print(f"{'id':16} {'type':11} {'lang':5} {'on':3} {'repo@commit':26} {'imported':9} license")
    for it in reg["items"]:
        r = reg["repos"][it["repo"]]
        mf = CONTENT / it["type"] / it["id"] / "meta.json"
        state = "-"
        if mf.exists():
            m = json.loads(mf.read_text(encoding="utf-8"))
            state = "yes" if m.get("build_key") == build_key(reg, it) and (mf.parent / generated(it)).exists() else "stale"
        print(f"{it['id']:16} {it['type']:11} {it['lang']:5} {'yes' if it.get('enabled', True) else 'no':3} {it['repo'] + '@' + r['ref'][:7]:26} {state:9} {it['license']}")
    print("\nRepositories:")
    for k, r in reg["repos"].items():
        fork = (reg.get("forks") or {}).get(k)
        print(f"  {k:16} {r['url']} @ {r['ref'][:10]} ({r.get('commit_date', '?')})" + (f"  -> using fork {fork}" if fork else ""))


def cmd_pin(a):
    reg = load()
    for key, r in reg["repos"].items():
        if a.repo and key != a.repo or r.get("download"):   # a downloaded file has no upstream HEAD: its SHA-256 is the pin
            continue
        ref = a.ref or "HEAD"
        url = repo_url(reg, key)   # follows the fork when one is configured
        out = git("ls-remote", url, ref, check=False).stdout.split()
        if not out:
            print(f"  {key}: could not resolve {ref} at {url}")
            continue
        if out[0] == r["ref"]:
            print(f"  {key}: already at {out[0][:10]}")
            continue
        print(f"  {key}: {r['ref'][:10]} -> {out[0][:10]}")
        print(f"     review: {url}/compare/{r['ref'][:10]}...{out[0][:10]}")
        r["ref"], r["commit_date"] = out[0], datetime.date.today().isoformat()
    reg["checked"] = datetime.date.today().isoformat()
    save(reg)
    print("Registry updated. Re-run `sync`, check the texts, then commit config/sources.json.")


def via_note(it):
    """INFRA-01: ' Obtained through <via>.' (linked) for an item that came through another site; empty for any other item."""
    if not it.get("via"):
        return ""
    return f" Obtained through [{it['via']}]({it['via_url']})." if it.get("via_url") else f" Obtained through {it['via']}."


def unlisted_lines(listed):
    """SRC-CHECK: a section for every text under content/ that the sections above do not name yet (the hand-made importers:
    Brenton, WEB, Strong's, Nestle 1904, Textus Receptus, Byzantine, Webster, Spurgeon, SBLGNT apparatus). Its name, license,
    credit and source come from the text's own meta.json. scripts/check_sources.py reports any text still missing."""
    out = []
    for p in sorted(CONTENT.glob("*/*/meta.json")):
        m = json.loads(p.read_text(encoding="utf-8"))
        if not m.get("name") or m.get("name") in listed or f"`{m.get('id')}`" in listed:
            continue
        if "ccel.org/ccel/" in str(m.get("source_url", "")) and m["source_url"].split("ccel.org/ccel/", 1)[1].split("?")[0].strip("/") in listed:
            continue
        if not out:
            out += ["", "## Other texts", ""]
        lic = f"[{m['license']}]({m['license_url']})" if m.get("license_url") else m.get("license", "")
        src = f" Source: {m['source_url']}" if m.get("source_url") else (f" Source: {m['source']}." if m.get("source") else "")
        out.append(f"- **{m['name']}** (`{m.get('id')}`). {lic}. {m.get('attribution', '')}{src}")
    return out


def cmd_notices(a):
    reg = load()
    its = [i for i in reg["items"] if i.get("enabled", True)]
    out = ["# Notices: third-party texts", "",
           "Generated by `python3 scripts/sources.py notices` from `config/sources.json`. Do not edit by hand.", "",
           "Every text below is fetched from the named repository at the pinned commit and converted without changing its wording "
           "(markup and cross references are dropped; verse text, and where present Strong's numbers and red-letter marks, are kept. Footnotes, headings, psalm titles and italics of some texts are shown separately, from the same files). "
           "Share-alike texts keep their license when redistributed here.", "",
           "When the site is built, leftover footnotes and markup are removed, encoding damage is repaired (Italian, Hungarian) "
           "and psalm titles printed at the end of the previous psalm are moved to their own (`scripts/cleanup.py`). "
           "Strong's numbers that came with a translation are checked against the Hebrew and Greek of the same verse, and those that "
           "cannot be relied on are left out, often more than half (`scripts/tags.py`).", "",
           "## Repositories", ""]
    for k, r in reg["repos"].items():
        out += [f"- **[{r['url'].split('github.com/')[-1]}]({r['url']})** at `{r['ref'][:12]}` ({r.get('commit_date', '')}). {r.get('license_note', '')}"]
    out += ["", "## Texts", "", "| Text | Language | License | Source (pinned) |", "|---|---|---|---|"]
    for it in sorted(its, key=lambda i: (i["lang"], i["name"])):
        lic = f"[{it['license']}]({it['license_url']})" if it.get("license_url") else it["license"]
        out.append(f"| {it['name']} (`{it['id']}`) | {it['lang']} | {lic} | [{it['path'] if it['path'] != '.' else it['repo']}]({blob_url(reg, it)}){via_note(it)} |")
    noted = [i for i in its if i.get("note")]
    if noted:
        out += ["", "## Notes on particular texts", "", "The Sources pane shows the same notes under each text.", ""]
        out += [f"- **{i['name']}.** {i['note']}" for i in sorted(noted, key=lambda i: i["name"])]
    sa = [i for i in its if i.get("share_alike")]
    if sa:
        out += ["", "## Share-alike texts", "",
                "These are licensed CC BY-SA. If you copy, change or redistribute the text, you must credit the source, say what you changed, "
                "and release your version under the same license: " + ", ".join(i["name"] for i in sa) + "."]
    mt = [i for i in its if i.get("machine_translation")]
    if mt:
        out += ["", "## Machine translations", "",
                "Made by the free-bible project with large language models, not by a translation committee: " + ", ".join(i["name"] for i in mt) + "."]
    shown = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(CONTENT.glob("manuscript/*/meta.json"))]
    out += ["", "## Manuscript images", "", "Shown from their holders' servers (`scripts/manuscripts.py`); their indexes are in `sources/manuscripts/`.", ""]
    out += [f"- **{m['name']}.** {m['license']}. {m.get('attribution', '')}" for m in shown if m.get("license")]
    sword = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(CONTENT.glob("*/*/meta.json"))]
    sword = [m for m in sword if str(m.get("source", "")).startswith("CrossWire")]
    out += ["", "## From CrossWire SWORD modules", "", "Module files are kept in `sources/sword/` (`scripts/sword.py`). Public domain is CrossWire's statement.", ""]
    out += [f"- **{m['name']}.** {m.get('attribution', '')}" for m in sword]
    other = [json.loads((CONTENT / "commentary" / i / "meta.json").read_text(encoding="utf-8")) for i in ("calvin", "rashi")]
    out += ["", "## Calvin and Rashi", "",
            "Files are kept in `sources/tcp-calvin/` (`scripts/calvin.py`) and `sources/sefaria-rashi/` (`scripts/rashi.py`), "
            "pinned by SHA-256 in `config/`.", ""]
    out += [f"- **{m['name']}.** {m['license']}. {m.get('attribution', '')} Source: {m['source_url']}" for m in other]
    words = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(CONTENT.glob("lexicon/*/meta.json"))]
    extra = [json.loads(p.read_text(encoding="utf-8")) for kind in ("lexica", "map", "guide", "notes", "wordlist")
             for p in sorted(CONTENT.glob(f"{kind}/*/meta.json"))]
    out += ["", "## Lexicons, places, reading guides and notes", "",
            "Originals are kept, compressed, in `sources/lexica/`, `sources/places/`, `sources/topics/` and `sources/creeds/`, "
            "with their licence files, and pinned by SHA-256 in `config/extras.json` (`scripts/extras.py`). They are "
            "converted and reformatted here; the places data is also shortened. The translators' and study notes are kept in "
            "`sources/unfoldingword-*` and `sources/tyndale-notes*`, pinned by commit in `config/notes.json` (`scripts/studynotes.py`). Books are "
            "kept in `sources/books/`, pinned in `config/books.json` (`scripts/books.py`).", ""]
    out += ["The grammar books read as page images keep only their lists of images, in `sources/grammar-books/` (`scripts/grammar_books.py`).", ""]
    extra += [m for m in words if m.get("managed") == "studynotes"]  # Biblica's dictionary (OB-03)
    for m in extra:
        lic = f"[{m['license']}]({m['license_url']})" if m.get("license_url") else m.get("license", "")
        src = f" Source: {m['source_url']}" + (f" at `{m['commit'][:12]}`." if m.get("commit") else "") if m.get("source_url") else ""
        out.append(f"- **{m['name']}.** {lic}. {m.get('attribution', '')}{src}")
    books = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(CONTENT.glob("sermon/*/meta.json"))]
    books = [m for m in books if m.get("managed") == "gutenberg"]
    out += ["", "## Sermons from Project Gutenberg", "",
            "The HTML files are kept unchanged in `sources/gutenberg-sermons/`, pinned by SHA-256 in `config/gutenberg-sermons.json` "
            "(`scripts/gutenberg_sermons.py`; the larger collections are pinned in `config/gutenberg-collections.json`, "
            "`scripts/gutenberg_collections.py`). Title pages, contents, prefaces, advertisements and Gutenberg's own header and licence "
            "are left out; the sermons' wording is unchanged.", ""]
    out += [f"- **{m['name']}** (`{m['id']}`). {m['license']}. {m['attribution']} Source: {m['source_url']}" for m in books]
    books = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(CONTENT.glob("sermon/*/meta.json"))]
    out += ["", "## German, Portuguese and French sermons from Wikisource", "",
            "Each page's HTML is kept unchanged in `sources/wikisource-sermons/`, pinned by SHA-256 in `config/wikisource-sermons.json` "
            "(`scripts/wikisource_sermons.py`). Wikisource's page numbers, navigation and editors' notes are left out; the sermons' "
            "wording is as the page shows it. The works are public domain by age; Wikisource offers its pages under CC BY-SA 4.0.", ""]
    out += [f"- **{m['name']}** (`{m['id']}`). {m['license']}. {m['attribution']} Source: {m['source_url']}"
            for m in books if m.get("managed") == "wikisource"]
    out += ["", "## Background texts (not Scripture)", "",
            "Raw TEI files are kept in `sources/background/` (`scripts/import_background.py`).", ""]
    for p in sorted(CONTENT.glob("background/*/meta.json")):
        m = json.loads(p.read_text(encoding="utf-8"))
        if m.get("managed") != "background":  # CCEL works are listed below, others by unlisted_lines
            continue
        out.append(f"- **{m['name']}.** [{m['license']}]({m['license_url']}). {m['attribution']} Source: {m['source_url']} at `{m['commit'][:12]}` "
                   "(also OpenGreekAndLatin/First1KGreek).")
    out += ["", "## Dictionaries for other languages", "", "Originals are kept in `sources/dictionaries/` (`scripts/dictionaries.py`).", ""]
    out += [f"- **{m['name']}.** {m.get('license', '')}. {m.get('attribution', '')}" for m in words if m.get("managed") == "dictionaries"]
    out += ["", "## Encyclopedia, lexicons and handbooks", "",
            "Originals are kept in `sources/isbe/` and `sources/ubs-dictionaries/`, pinned by SHA-256 in `config/articles.json` "
            "(`scripts/articles.py`). They are converted and reformatted here. The CC BY-SA ones may be copied, changed and "
            "redistributed if you credit the source, say what you changed and use the same license.", ""]
    out += [f"- **{m['name']}.** {m.get('license', '')}. {m.get('attribution', '')}"
            + (f" Source: {m['source_url']}" + (f" at `{m['commit'][:12]}`." if m.get("commit") else "")) for m in words if m.get("managed") == "articles"]
    out += ["", "## Verse numbering tables", "",
            "Used by `scripts/build.py` to show every text under English (KJV) verse numbers: "
            "[Copenhagen Alliance versification-specification](https://github.com/Copenhagen-Alliance/versification-specification) "
            "(data CC BY-SA 4.0; `sources/versification/`) and, for the Hebrew, `VerseMap.xml` from openscriptures/morphhb (CC BY 4.0)."]
    import ccel
    out += ccel.notice_lines()  # CCEL-01: works from the Christian Classics Ethereal Library, from config/ccel/
    out += unlisted_lines("\n".join(out))  # any other text under content/ that no section above names (SRC-CHECK)
    out += ["", "## Credit lines", ""]
    for it in sorted(its, key=lambda i: i["name"]):
        if it.get("attribution"):
            out += [f"**{it['name']}.** {it['attribution']}{via_note(it)}", ""]
    (ROOT / "NOTICE.md").write_text("\n".join(out) + "\n", encoding="utf-8")
    print("Wrote NOTICE.md")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name, fn, helptext in (("fetch", cmd_fetch, "download at the pinned commits into sources/"), ("import", cmd_import, "convert into content/"),
                               ("sync", cmd_sync, "download what is missing, then import")):
        p = sub.add_parser(name, help=helptext)
        p.add_argument("ids", nargs="*")
        p.add_argument("--force", action="store_true", help="re-convert even if up to date")
        p.add_argument("--adopt", action="store_true", help="replace items that were not created by this tool")
        p.set_defaults(fn=fn)
    sub.add_parser("status").set_defaults(fn=cmd_status)
    p = sub.add_parser("pin")
    p.add_argument("--repo")
    p.add_argument("--ref", help="branch or tag to resolve (default: the upstream HEAD)")
    p.set_defaults(fn=cmd_pin)
    sub.add_parser("notices").set_defaults(fn=cmd_notices)
    a = ap.parse_args()
    a.fn(a)


if __name__ == "__main__":
    main()
