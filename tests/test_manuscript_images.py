import io
import json
import sys
import tempfile
import unittest
import urllib.error
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import manuscript_images as mi  # noqa: E402

JPEG = b"\xff\xd8\xff\xe0 test \xff\xd9"
BOD = "https://iiif.bodleian.ox.ac.uk/iiif/image/{}/full/1400,/0/default.jpg"


class Fake:
    def __init__(self, answer=lambda url: JPEG):
        self.calls, self.answer, self.now = [], answer, 0.0

    def get(self, url):
        self.calls.append((self.now, url))
        return self.answer(url)

    def sleep(self, seconds):
        self.now += seconds

    def clock(self):
        return self.now


def http_error(code):
    def answer(url):
        raise urllib.error.HTTPError(url, code, "no", {}, io.BytesIO())
    return answer


class Images(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.content, self.dest = Path(tmp.name) / "content", Path(tmp.name) / "dest"
        self.add("kennicott-bible", "CC BY-NC 4.0", [
            {"ref": ["Gen.1"], "label": "fol. 9v: Genesis 1:1 to 1:26", "url": BOD.format("a")},
            {"ref": ["Gen.1", "Gen.2"], "label": "fol. 10r: about Genesis 1 to 2", "url": BOD.format("b"), "near": ["Gen.3"]}])

    def add(self, item_id, licence, images=None, **more):
        d = self.content / item_id
        d.mkdir(parents=True)
        (d / "meta.json").write_text(json.dumps({"id": item_id, "license": licence, **more}))
        if images is not None:
            (d / "images.json").write_text(json.dumps(images))

    def run_it(self, fake, **more):
        self.log = []
        return mi.run(self.content, self.dest, get=fake.get, sleep=fake.sleep, clock=fake.clock, log=self.log.append, **more)

    def meta(self, item_id="kennicott-bible"):
        return json.loads((self.dest / item_id / "metadata.json").read_text())

    def test_names_and_metadata(self):
        self.run_it(Fake())
        files = self.meta()["files"]
        self.assertEqual([f["file"] for f in files], ["kennicott-bible_fol-009v_Gen-1.jpg",
                                                      "kennicott-bible_fol-010r_estimated_Gen-1-2.jpg"])
        self.assertEqual((files[1]["estimated"], files[1]["may_also_show"], files[1]["bytes"]), (True, ["Gen.3"], len(JPEG)))
        self.assertIn("Bodleian", self.meta()["holder"])
        index = json.loads((self.dest / "index.json").read_text())
        self.assertEqual(index["manuscripts"][0]["files"], 2)

    def test_locators_without_a_folio(self):
        self.assertEqual(mi.locator({"label": "Matthew 1:1", "page": "https://archive.org/details/x/page/n24/mode/1up"}, 1),
                         "scan-n0024")
        self.assertEqual(mi.locator({"label": "BP V f 1, side 2: Genesis 8"}, 1), "BP-V-f-1_side-02")
        self.assertEqual(mi.locator({"label": "Colour: x", "page": "https://h/view/MS/2"}, 1), "page-002")

    def test_resumes_and_repairs(self):
        self.run_it(Fake())
        fake = Fake()
        self.assertEqual(self.run_it(fake)["present"], 2)
        self.assertEqual(fake.calls, [])
        (self.dest / "kennicott-bible" / "kennicott-bible_fol-009v_Gen-1.jpg").write_bytes(b"damaged")
        self.run_it(fake)
        self.assertEqual([u for _, u in fake.calls], [BOD.format("a")])

    def test_rate_limit_and_limit(self):
        fake = Fake()
        self.run_it(fake)
        self.assertGreaterEqual(fake.calls[1][0] - fake.calls[0][0], 1.0)
        self.add("other", "Public domain", [{"url": BOD.format(x)} for x in "cde"])
        self.assertEqual(self.run_it(Fake(), limit=1)["fetched"], 1)

    def test_stops_on_403_and_429(self):
        for code in (403, 429):
            fake = Fake(http_error(code))
            result = self.run_it(fake)
            self.assertEqual(len(fake.calls), 1)
            self.assertEqual(result["stopped"], {"iiif.bodleian.ox.ac.uk": f"HTTP {code}"})

    def test_backs_off_and_rejects_non_images(self):
        fake = Fake(lambda url: b"<html>")
        self.assertEqual(self.run_it(fake)["failed"], 2)
        times = [t for t, _ in fake.calls]
        self.assertEqual((times[1] - times[0], times[2] - times[1]), (10.0, 30.0))
        self.assertEqual(list(self.dest.rglob("*.jpg")), [])

    def test_only_permitted_items(self):
        self.add("unreviewed", "Public domain", [{"url": "https://example.org/a.jpg"}])
        self.add("reserved", "All rights reserved", [{"url": BOD.format("r")}])
        self.add("held", "CC BY-NC 4.0", [{"url": "https://images.lib.cam.ac.uk/iiif/x.jp2/full/max/0/default.jpg"}])
        self.add("linked", "Links only", links=[{"url": "https://digi.vatlib.it/"}])
        fake = Fake()
        self.run_it(fake)
        self.assertEqual({u for _, u in fake.calls}, {BOD.format("a"), BOD.format("b")})
        self.run_it(fake, only=["held"], accept_terms=["held"])
        self.assertIn("cam.ac.uk", fake.calls[-1][1])

    def test_dry_run_writes_and_asks_nothing(self):
        fake = Fake()
        self.assertEqual(self.run_it(fake, dry_run=True)["planned"], 2)
        self.assertEqual(fake.calls, [])
        self.assertFalse(self.dest.exists())


if __name__ == "__main__":
    unittest.main()
