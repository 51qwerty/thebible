"""1 Enoch: content/ holds every word of the source file, and the importer rebuilds it byte for byte."""
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


class Enoch(unittest.TestCase):
    def test_verify(self):
        r = subprocess.run([sys.executable, str(ROOT / "scripts" / "verify" / "enoch.py")], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_reimport_changes_nothing(self):
        files = sorted((ROOT / "content" / "background" / "enoch").iterdir())
        before = [f.read_bytes() for f in files]
        subprocess.run([sys.executable, str(ROOT / "scripts" / "import_enoch.py"), "convert"], check=True, capture_output=True)
        self.assertEqual(before, [f.read_bytes() for f in files])


if __name__ == "__main__":
    unittest.main()
