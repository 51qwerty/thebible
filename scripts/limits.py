"""Size limits for unpacking third-party archives, so a damaged or hostile one cannot fill memory or disk."""
import sys
import zlib

LIMIT = 512 * 1024 * 1024  # bytes; far above the largest file in sources/


def _too_big(what):
    sys.exit(f"{what}: unpacks to more than {LIMIT // (1024 * 1024)} MB")


def inflate(data, what="compressed data", wbits=zlib.MAX_WBITS):
    """zlib.decompress (or gzip with wbits=31) that stops at LIMIT."""
    d = zlib.decompressobj(wbits)
    out = d.decompress(data, LIMIT + 1)
    if len(out) > LIMIT:
        _too_big(what)
    if not d.eof:
        raise zlib.error(f"{what}: incomplete or truncated data")
    return out


def member(archive, name):
    """archive.read(name) for a zip file, refused if it would unpack past LIMIT."""
    if archive.getinfo(name).file_size > LIMIT:
        _too_big(name)
    return archive.read(name)  # zipfile stops at the declared size
