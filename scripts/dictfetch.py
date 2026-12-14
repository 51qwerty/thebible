"""Download the originals of the word dictionaries into sources/dictionaries/, pinned by SHA-256.
Used by scripts/dictionaries.py. Standard library only."""
import gzip
import hashlib
import json
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

import limits

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "sources" / "dictionaries"
PINS = ROOT / "config" / "dictionaries.json"
AGENT = {"User-Agent": "static-bible-site/1.0"}

GUTEN = "https://raw.githubusercontent.com/GITenberg/"
FILES = {  # name under sources/dictionaries/ (stored gzipped), where it comes from
    "figueiredo.txt": GUTEN + "Novo-dicion-rio-da-l-ngua-portuguesa_31552/94549a6db10e2760d82fc4a8cf18f9952aeeffd0/31552-0.txt",
    "calderon.txt": GUTEN + "Diccionario-Ingles-Espa-ol-Tagalog--13-Con-partes-de-la-oracion-y-pronunciacion-figurada_20738/"
                    "4899a8755a95381733362668bcdf5bde582b30a8/20738-8.txt",
    # OCR of the Internet Archive's own scan of the 1914 printing, not proofread
    "rae1914.txt": "https://archive.org/download/diccionariodelal0000unse_q9u2/diccionariodelal0000unse_q9u2_djvu.txt",
    "Swe1917Of.zip": "https://crosswire.org/ftpmirror/pub/sword/packages/rawzip/Swe1917Of.zip",
}
RADAK = "radak.jsonl"  # Sefaria has no single file: one request per entry, following "next"
SEFARIA = "https://www.sefaria.org/api/texts/"


def get(url, tries=5):
    for n in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=AGENT), timeout=90) as r:
                return r.read()
        except OSError as e:
            if n == tries - 1:
                raise
            print(f"  retry {n + 1}: {e}", file=sys.stderr)
            time.sleep(5 * (n + 1))


def radak():
    ref, lines, seen = "Sefer HaShorashim, אבב", [], set()
    while ref and ref not in seen and ref.startswith("Sefer HaShorashim, "):
        seen.add(ref)
        d = json.loads(get(SEFARIA + urllib.parse.quote(ref.replace(" ", "_")) + "?context=0&commentary=0"))
        if "error" in d:
            sys.exit(f"{ref}: {d['error']}")
        lines.append(json.dumps([ref.split(", ", 1)[1], d.get("he")], ensure_ascii=False))
        ref = d.get("next")
        if len(lines) % 200 == 0:
            print(f"  {len(lines)} entries, at {ref}", flush=True)
        time.sleep(0.15)
    print(f"  {len(lines)} entries, ended at {ref!r}")
    return ("\n".join(lines) + "\n").encode("utf-8")


def read(name):
    """The original bytes, refused if they are not the pinned ones."""
    data = limits.inflate((RAW / f"{name}.gz").read_bytes(), name, wbits=31)
    if hashlib.sha256(data).hexdigest() != json.loads(PINS.read_text(encoding="utf-8"))[name]:
        sys.exit(f"sources/dictionaries/{name}.gz differs from the SHA-256 in config/dictionaries.json")
    return data


def fetch(names=None, accept=False):
    RAW.mkdir(parents=True, exist_ok=True)
    pins = json.loads(PINS.read_text(encoding="utf-8")) if PINS.exists() else {}
    for name in names or [*FILES, RADAK]:
        if (RAW / f"{name}.gz").exists():
            print(f"{name}: already here")
            continue
        data = radak() if name == RADAK else get(FILES[name])
        digest = hashlib.sha256(data).hexdigest()
        if name not in pins and not accept:
            sys.exit(f"{name}: no SHA-256 pinned in config/dictionaries.json. Review the file, then run with --accept.")
        if pins.setdefault(name, digest) != digest:
            sys.exit(f"{name}: the download differs from the pinned SHA-256")
        (RAW / f"{name}.gz").write_bytes(gzip.compress(data, 9, mtime=0))
        PINS.write_text(json.dumps(pins, indent=1, sort_keys=True) + "\n", encoding="utf-8")
        print(f"{name}: {len(data) / 1e6:.1f} MB")


if __name__ == "__main__":
    fetch([a for a in sys.argv[1:] if a != "--accept"], "--accept" in sys.argv)
