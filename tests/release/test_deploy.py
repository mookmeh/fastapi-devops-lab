"""Exercise failure and interruption paths without touching a container engine."""
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from scripts.release import deploy


class ReleaseTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.state = Path(temp.name)
        self.activations = []
        self.stops = []
        self.broken = {"bad"}

        def run(*args, **kwargs):
            if "up" in args:
                self.activations.append(kwargs["env"]["API_IMAGE"])
            if "stop" in args:
                self.stops.append(kwargs["env"]["API_IMAGE"])
            if "unittest" in args and self.activations[-1] in self.broken:
                raise subprocess.CalledProcessError(1, args)
            return subprocess.CompletedProcess(args, 0, "abc\n")

        mock = patch("scripts.release.run", side_effect=run)
        mock.start()
        self.addCleanup(mock.stop)

    def release(self, ref):
        deploy(ref, self.state, "test", 10)

    def test_verified_image_is_committed(self):
        self.release("good")
        self.assertEqual((self.state / "current").read_text(), "good")
        self.assertFalse((self.state / "pending").exists())

    def test_rejected_image_restores_previous_and_reports_failure(self):
        self.release("good")
        with self.assertRaises(subprocess.CalledProcessError):
            self.release("bad")
        self.assertEqual(self.activations, ["good", "bad", "good"])
        self.assertEqual((self.state / "current").read_text(), "good")
        self.assertFalse((self.state / "pending").exists())

    def test_first_failure_stops_api(self):
        with self.assertRaises(subprocess.CalledProcessError):
            self.release("bad")
        self.assertEqual(self.stops, ["bad"])
        self.assertFalse((self.state / "current").exists())

    def test_retry_recovers_interrupted_release_first(self):
        self.release("good")
        (self.state / "pending").write_text("interrupted")
        self.release("next")
        self.assertEqual(self.activations, ["good", "good", "next"])
        self.assertEqual((self.state / "current").read_text(), "next")

    def test_failed_recovery_preserves_journal_for_retry(self):
        self.release("good")
        self.broken.add("good")
        with self.assertRaises(subprocess.CalledProcessError):
            self.release("bad")
        self.assertEqual((self.state / "pending").read_text(), "bad")
        self.broken.remove("good")
        self.release("next")
        self.assertEqual(self.activations[-2:], ["good", "next"])
