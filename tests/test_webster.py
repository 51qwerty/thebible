"""scripts/originals.py webster(): an entry keeps everything under its heading, paragraph by paragraph."""
import json
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import originals  # noqa: E402

RAW = """*** START OF THIS BOOK ***

A-
A-

Defn: A prefix.

ABANDON
A*ban"don, v.t.
Etym: [OF.
abandoner.]

1. To cast out.

------
Note: kept.

CONSOLATION GAME; CONSOLATION
RACE
Con`so*la"tion game.
"""


class Webster(unittest.TestCase):
    def test_whole_entries(self):
        with mock.patch.object(originals, "read", return_value=RAW.replace("\n", "\r\n").encode()):
            got = json.loads(originals.webster())
        self.assertEqual(got["a-"], "A-\nDefn: A prefix.")
        self.assertEqual(got["abandon"], 'A\u2217ban"don, v.t. Etym: [OF. abandoner.]\n1. To cast out.\n------ Note: kept.')
        self.assertEqual(got["consolation race"], 'Con`so\u2217la"tion game.')


if __name__ == "__main__":
    unittest.main()
