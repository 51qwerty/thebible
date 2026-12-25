"""The one-command test runner (tests/browser/run.py), without a browser or a network."""
import contextlib
import io
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "browser"))
import run  # noqa: E402


class Discovery(unittest.TestCase):
    def test_every_check_file_is_loaded(self):
        checks = run.load_checks()
        files = {p.stem for p in (run.HERE / "checks").glob("check_*.py")}
        self.assertEqual({c["id"].split(".")[0] for c in checks}, files)
        for c in checks:
            self.assertTrue(c["title"] and set(c["sizes"]) <= {"phone", "desktop"}, c["id"])


class Verdict(unittest.TestCase):
    def finish(self, *statuses):
        with contextlib.redirect_stdout(io.StringIO()):
            report = run.Report()
            for status in statuses:
                report.add(status, "x")
            return report.finish()

    def test_a_failure_wins(self):
        self.assertEqual(self.finish("PASS", "NOT RUN", "FAIL"), 1)

    def test_what_did_not_run_is_not_a_pass(self):
        self.assertEqual(self.finish("PASS", "NOT RUN"), 2)
        self.assertEqual(self.finish(), 2)

    def test_pass(self):
        self.assertEqual(self.finish("PASS"), 0)


class ChangedFolder(unittest.TestCase):
    def test_a_switch_and_back_is_noticed(self):
        with tempfile.TemporaryDirectory() as folder:
            def git(*args):
                subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", "-c", "commit.gpgsign=false",
                                *args], cwd=folder, check=True, capture_output=True)
            git("init", "-q")
            git("commit", "-q", "--allow-empty", "-m", "one")
            before = run.checkout_state(folder)
            report = run.Report()
            with contextlib.redirect_stdout(io.StringIO()):
                run.check_unchanged(report, before, folder)
                self.assertEqual(report.lines, [])
                git("switch", "-q", "-c", "other")
                git("switch", "-q", "-")
                run.check_unchanged(report, before, folder)
            self.assertEqual(report.count("NOT RUN"), 1)


class Version(unittest.TestCase):
    OLD, NEW = "a" * 40, "b" * 40

    def ask(self, served, released=None, target="stage"):
        """served: what build-info says on each read, the last one from then on."""
        reads, ticks = list(served), [0]

        def read(base):
            seen = reads.pop(0) if len(reads) > 1 else reads[0]
            return (seen, None) if len(seen) == 40 else (None, seen)

        def sleep(seconds):
            ticks[0] += seconds
        return run.version.same_version("http://x/", target, self.NEW, ".", read=read, released=lambda tag, folder: released,
                                        sleep=sleep, clock=lambda: ticks[0], say=lambda text: None)

    def test_waits_for_the_deploy(self):
        self.assertEqual(self.ask([self.OLD, self.OLD, self.NEW], released=self.NEW), (self.NEW, None))

    def test_stops_at_once_when_another_commit_was_released(self):
        seen, stop = self.ask([self.OLD], released=self.OLD)
        self.assertIsNone(seen)
        self.assertIn("was released from", stop)

    def test_gives_up_and_says_so(self):
        self.assertIn("still serves", self.ask([self.OLD], released=self.NEW)[1])

    def test_a_version_that_cannot_be_read_is_not_passed_over(self):
        self.assertIn("HTTP 403", self.ask(["HTTP 403"])[1])
        self.assertIn("HTTP 403", self.ask(["HTTP 403"], target="http://x/")[1])

    def test_a_copy_without_build_info_can_be_tested_by_address(self):
        self.assertEqual(self.ask(["HTTP 404"], target="http://x/"), ("", None))

    def test_a_release_during_the_run_voids_the_result(self):
        report = run.Report()
        report.void.append("The site changed")
        with contextlib.redirect_stdout(io.StringIO()):
            report.add("FAIL", "x")
            self.assertEqual(report.finish(), 2)


class Addresses(unittest.TestCase):
    def test_remembered_and_prod_worked_out_from_stage(self):
        with tempfile.TemporaryDirectory() as folder:
            store = Path(folder) / "a.json"
            self.assertIsNone(run.resolve("stage", None, store))
            run.resolve("stage", "https://thebible-stage.example.workers.dev", store)
            self.assertEqual(run.resolve("stage", None, store), "https://thebible-stage.example.workers.dev")
            self.assertEqual(run.resolve("prod", None, store), "https://thebible.example.workers.dev")


if __name__ == "__main__":
    unittest.main()
