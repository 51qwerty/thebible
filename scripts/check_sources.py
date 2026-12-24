#!/usr/bin/env python3
"""Check that every text the site publishes is cited, licensed and listed in NOTICE.md. Standard library only.

  python3 scripts/check_sources.py            check; exit 1 on any error that is not in config/source-baseline.json
  python3 scripts/check_sources.py --all      also print warnings and the known (baselined) errors

What it reads: config/sources.json and config/sources.d/*.json (the registry), content/*/*/meta.json (what the
site shows; the Sources pane is built from these), NOTICE.md, the folders in sources/, and site/ (external loads).

Checks (each finding has a code, shown in the output):
  LIC-MISSING     no license recorded
  LIC-FORBIDDEN   non-commercial (NC), no-derivatives (ND) or "all rights reserved" / "permission" only. The brief rejects these.
  LIC-SHARE       a BY-SA license without share_alike set in the record (so the record does not say the text is share-alike)
  LIC-LINK        a Creative Commons license without a link to its license text
  LIC-UNKNOWN     a license wording this check does not recognise (warning: read it and add the case here if it is fine)
  LIC-OWNER       a copyright statement (©) that the owner has approved by name (warning: see config/source-baseline.json)
  CREDIT-MISSING  no credit line (attribution) for a text that is not public domain; or no source link at all
  CREDIT-PD       public domain text with no credit line (warning: the brief asks for the reason it is public domain)
  NOTICE-MISSING  the text is not named in NOTICE.md (by its name, its id, or its CCEL work)
  SOURCE-UNLISTED a folder in sources/ that no text, list or NOTICE.md entry names (its files are not listed anywhere)
  SITE-EXTERNAL   site/ loads a script, style, image or font from another host
  BASELINE-STALE  a baseline entry that no longer happens: remove it from config/source-baseline.json

config/source-baseline.json lists known findings the owner has seen, each with a reason. A finding in it does not fail
the check, so a new problem does. Remove an entry once its problem is fixed (the check says when it is stale).
Nothing here fills in a license or a credit: a missing one is reported, not guessed.
"""
import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REG = ROOT / "config" / "sources.json"
FRAG = ROOT / "config" / "sources.d"
BASELINE = ROOT / "config" / "source-baseline.json"
NOTICE = ROOT / "NOTICE.md"

FORBIDDEN = re.compile(r"\bNC\b|-NC\b|\bND\b|non-?commercial|no[- ]deriv|all rights reserved|permission", re.I)
PUBLIC = re.compile(r"public domain|free to copy|\bCC0\b", re.I)
BYSA = re.compile(r"BY-SA", re.I)
CCBY = re.compile(r"\bCC BY\b", re.I)
COPYRIGHT = re.compile(r"©|copyright", re.I)
# Wordings the check knows. Anything else gets LIC-UNKNOWN (a warning) until someone reads it and adds it here.
KNOWN = re.compile(r"public domain|free to copy|\bCC0\b|\bCC BY|links only|nothing is republished", re.I)

# Owner decisions that name a text, so the owner's approval is on record (docs/AGENT_BRIEF.md, recorded decisions)
OWNER_APPROVED = {"danish"}


class Report:
    def __init__(self):
        self.errors = []   # (key, text)
        self.warnings = []

    def error(self, code, key, text):
        self.errors.append((f"{code}:{key}", text))

    def warn(self, code, key, text):
        self.warnings.append((f"{code}:{key}", text))


def read_json(p):
    return json.loads(p.read_text(encoding="utf-8"))


def registry_items():
    """Enabled registry items from config/sources.json and config/sources.d/*.json (the same rule as scripts/sources.py)."""
    items = list(read_json(REG)["items"])
    for f in sorted(FRAG.glob("*.json")) if FRAG.is_dir() else []:
        frag = read_json(f)
        items += frag if isinstance(frag, list) else frag.get("items", [])
    return [i for i in items if i.get("enabled", True)]


def content_metas():
    out = []
    for p in sorted((ROOT / "content").glob("*/*/meta.json")):
        out.append((p.relative_to(ROOT / "content").parts[0], read_json(p)))
    return out


def ccel_work(m):
    """The CCEL work a text comes from, as NOTICE.md writes it (e.g. 'wesley/sermons'), or ''."""
    url = m.get("source_url") or ""
    if "ccel.org/ccel/" in url:
        return url.split("ccel.org/ccel/", 1)[1].split("?")[0].strip("/")
    return ""


def check_license(r, key, m, label):
    lic = m.get("license") or ""
    if not lic.strip():
        r.error("LIC-MISSING", key, f"{label}: no license recorded")
        return
    if FORBIDDEN.search(lic) and not PUBLIC.search(lic.split("(")[0]):
        r.error("LIC-FORBIDDEN", key, f"{label}: '{lic}' (non-commercial, no-derivatives or permission-only terms are not republished)")
    if BYSA.search(lic) and not m.get("share_alike"):
        r.error("LIC-SHARE", key, f"{label}: '{lic}' includes BY-SA but share_alike is not set in the record")
    if CCBY.search(lic) and not m.get("license_url"):
        r.error("LIC-LINK", key, f"{label}: '{lic}' has no license_url")
    if COPYRIGHT.search(lic):
        if m.get("id") in OWNER_APPROVED:
            r.warn("LIC-OWNER", key, f"{label}: copyright statement, approved by the owner (recorded decision)")
        else:
            r.error("LIC-FORBIDDEN", key, f"{label}: copyright statement '{lic}' with no recorded owner approval")
    elif not KNOWN.search(lic):
        r.warn("LIC-UNKNOWN", key, f"{label}: '{lic}' is not a wording this check knows; read it")


def check_credit(r, key, m, label):
    lic = m.get("license") or ""
    if re.search(r"links only|nothing is republished", lic, re.I):
        return  # the site links to the text and shows none of it
    has_source = bool(m.get("source_url") or m.get("source") or m.get("repo_url"))
    if not has_source:
        r.error("CREDIT-MISSING", key, f"{label}: no source or source_url")
    if not (m.get("attribution") or "").strip():
        if PUBLIC.search(lic) and not CCBY.search(lic) and not BYSA.search(lic):
            r.warn("CREDIT-PD", key, f"{label}: public domain with no credit line")
        elif lic.strip():
            r.error("CREDIT-MISSING", key, f"{label}: '{lic}' needs a credit line (attribution)")


def check_notice(r, key, m, label, notice):
    names = [m.get("name") or "", f"`{m.get('id')}`" if m.get("id") else ""]
    work = ccel_work(m)
    covered = any(n and n in notice for n in names) or (work and work in notice)
    if not covered:
        r.error("NOTICE-MISSING", key, f"{label}: not named in NOTICE.md (regenerate it, or the generator does not list this text)")


def check_sources_dirs(r, texts_blob, notice):
    for d in sorted(p for p in (ROOT / "sources").iterdir() if p.is_dir() and not p.name.startswith(".")):
        name = d.name
        if f"sources/{name}" in notice or f"`{name}`" in notice or f"{name}/" in texts_blob or f'"{name}' in texts_blob or f"{name}\"" in texts_blob:
            continue
        r.error("SOURCE-UNLISTED", name, f"sources/{name}/ is not named by any text, list or NOTICE.md entry")


EXTERNAL = [
    re.compile(r"<(?:script|img|link|iframe|source|video|audio)\b[^>]*\b(?:src|href)\s*=\s*[\"']https?://[^\"']+", re.I),
    re.compile(r"@import\s+(?:url\()?[\"']?https?://", re.I),
    re.compile(r"url\(\s*[\"']?https?://", re.I),
    re.compile(r"\bimport\s*\(?\s*[\"']https?://|\bfrom\s+[\"']https?://", re.I),
]


def check_site(r):
    for p in sorted((ROOT / "site").rglob("*")):
        if not p.is_file() or "data" in p.relative_to(ROOT / "site").parts[:1] or p.suffix not in {".html", ".css", ".js", ".webmanifest"}:
            continue
        text = p.read_text(encoding="utf-8", errors="replace")
        for rx in EXTERNAL:
            for m in rx.finditer(text):
                r.error("SITE-EXTERNAL", str(p.relative_to(ROOT)), f"loads from another host: {m.group(0)[:120]}")
                break


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--all", action="store_true", help="also print warnings and known findings")
    a = ap.parse_args()

    r = Report()
    notice = NOTICE.read_text(encoding="utf-8") if NOTICE.exists() else ""
    items = registry_items()
    metas = content_metas()

    content_ids = {m.get("id") for _, m in metas}
    for it in items:
        if it["id"] in content_ids:
            continue  # checked below, from its content record
        key = f"registry:{it['id']}"
        label = f"{it['id']} ({it.get('name', '')})"
        check_license(r, key, it, label)
        check_credit(r, key, it, label)
        check_notice(r, key, it, label, notice)

    for kind, m in metas:
        key = f"content:{kind}/{m['id']}"
        label = f"{kind}/{m['id']} ({m.get('name', '')})"
        if not m.get("id") or not m.get("name"):
            r.error("LIC-MISSING", key, f"{label}: record has no id or name")
            continue
        check_license(r, key, m, label)
        check_credit(r, key, m, label)
        check_notice(r, key, m, label, notice)

    blob = json.dumps([read_json(p) for p in sorted(REG.parent.glob("*.json"))] + [read_json(p) for p in sorted(FRAG.glob("*.json"))]
                      + [m for _, m in metas], ensure_ascii=False)
    check_sources_dirs(r, blob, notice)
    check_site(r)
    variants = ROOT / "site" / "variants" / "variants.json"
    if variants.exists():
        vm = read_json(variants).get("meta", {})
        vkey = "site:variants"
        vm = {"id": "variants", **vm, "name": vm.get("title", "variants")}
        check_license(r, vkey, vm, "site/variants (Notes on major textual variants)")
        check_credit(r, vkey, vm, "site/variants (Notes on major textual variants)")

    known = {}
    if BASELINE.exists():
        known = {e["id"]: e.get("why", "") for e in read_json(BASELINE).get("known", [])}
    error_ids = {k for k, _ in r.errors}
    new = [(k, t) for k, t in r.errors if k not in known]
    held = [(k, t) for k, t in r.errors if k in known]
    stale = [k for k in known if k not in error_ids and k not in {w for w, _ in r.warnings}]
    for k in stale:
        new.append((f"BASELINE-STALE:{k}", f"{k} is in config/source-baseline.json but no longer happens; remove it"))

    if a.all:
        for k, t in r.warnings:
            print(f"warning  {t}")
        for k, t in held:
            print(f"known    {t}  [{known[k]}]")
    for k, t in new:
        print(f"ERROR    {t}")
    print(f"sources: {len(items)} registry items, {len(metas)} content records, {len(r.errors)} errors "
          f"({len(held)} known in config/source-baseline.json, {len(new)} new), {len(r.warnings)} warnings")
    sys.exit(1 if new else 0)


if __name__ == "__main__":
    main()
