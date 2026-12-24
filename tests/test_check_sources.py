import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import check_sources as cs  # noqa: E402


class LicenseRules(unittest.TestCase):
    def codes(self, m, key="content:bible/x"):
        r = cs.Report()
        cs.check_license(r, key, m, "x")
        cs.check_credit(r, key, m, "x")
        return sorted({k.split(":")[0] for k, _ in r.errors}), sorted({k.split(":")[0] for k, _ in r.warnings})

    def test_public_domain_needs_no_link(self):
        self.assertEqual(self.codes({"license": "Public domain", "source": "a", "attribution": "x"}), ([], []))

    def test_public_domain_without_credit_is_a_warning(self):
        self.assertEqual(self.codes({"license": "Public domain", "source": "a"}), ([], ["CREDIT-PD"]))

    def test_nc_is_rejected(self):
        errs, _ = self.codes({"license": "CC BY-NC 4.0 (non-commercial use only)", "license_url": "u", "source": "a", "attribution": "x"})
        self.assertEqual(errs, ["LIC-FORBIDDEN"])

    def test_share_alike_must_be_recorded(self):
        errs, _ = self.codes({"license": "CC BY-SA 4.0", "license_url": "u", "source": "a", "attribution": "x"})
        self.assertEqual(errs, ["LIC-SHARE"])
        errs, _ = self.codes({"license": "CC BY-SA 4.0", "license_url": "u", "share_alike": True, "source": "a", "attribution": "x"})
        self.assertEqual(errs, [])

    def test_cc_by_needs_link_and_credit(self):
        errs, _ = self.codes({"license": "CC BY 4.0", "source": "a", "attribution": "x"})
        self.assertEqual(errs, ["LIC-LINK"])
        errs, _ = self.codes({"license": "CC BY 4.0", "license_url": "u", "source": "a"})
        self.assertEqual(errs, ["CREDIT-MISSING"])

    def test_missing_license_and_source(self):
        errs, _ = self.codes({"attribution": "x"})
        self.assertEqual(errs, ["CREDIT-MISSING", "LIC-MISSING"])

    def test_links_only_needs_no_credit(self):
        self.assertEqual(self.codes({"license": "Links only; nothing is republished here", "source": "a"}), ([], []))

    def test_owner_approved_copyright_is_a_warning(self):
        errs, warns = self.codes({"id": "danish", "license": "OT © Det Danske Bibelselskab (1931)", "source": "a", "attribution": "x"}, "content:bible/danish")
        self.assertEqual((errs, warns), ([], ["LIC-OWNER"]))

    def test_unrecognised_wording_is_a_warning(self):
        _, warns = self.codes({"license": "Some new terms", "source": "a", "attribution": "x"})
        self.assertEqual(warns, ["LIC-UNKNOWN"])


class CcelNotice(unittest.TestCase):
    def test_work_path_is_read_from_source_url(self):
        self.assertEqual(cs.ccel_work({"source_url": "https://ccel.org/ccel/wesley/sermons?x=1"}), "wesley/sermons")
        self.assertEqual(cs.ccel_work({"source_url": "https://github.com/x"}), "")


if __name__ == "__main__":
    unittest.main()
