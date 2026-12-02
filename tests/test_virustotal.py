"""packaging/virustotal.py: VirusTotal's verdict on a release's files, read without the network."""
import importlib.util
import os
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("virustotal", HERE.parent / "packaging" / "virustotal.py")
vt = importlib.util.module_from_spec(spec)
spec.loader.exec_module(vt)


def results(**flags):
    """68 engines that found nothing, and the ones given (engine=detection) calling the file malicious."""
    out = {f"Engine{i}": {"category": "undetected", "result": None} for i in range(68)}
    for name, det in flags.items():
        out[name] = {"category": "malicious", "result": det}
    return out


class ScanTest(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.d, True)
        self.exe = self.d / "Driftwatch.exe"
        self.exe.write_bytes(b"MZ program")
        self.line = self.d / "line.md"
        self.summary = self.d / "summary.md"
        p = mock.patch.dict(os.environ, {"GITHUB_STEP_SUMMARY": str(self.summary), "VT_API_KEY": "k"})
        p.start()
        self.addCleanup(p.stop)

    def run_scan(self, res):
        v = {"name": "Driftwatch.exe", "sha": "a" * 64, "results": res, "uploaded": True}
        with mock.patch.object(vt, "verdict", lambda path: v):
            return vt.scan([str(self.exe)], str(self.line))

    def test_small_engines_are_warnings(self):
        """The machine-learning engines that flagged the unsigned 1.4.1 builds: a warning, and the notes line."""
        self.assertEqual(self.run_scan(results(**{"Bkav Pro": "W32.Malware.9B3B5B4", "DeepInstinct": "MALICIOUS",
                                                  "SecureAge": "Malicious"})), 0)
        self.assertIn("Driftwatch.exe: 3 of 71 engines flag it", self.line.read_text())
        self.assertIn("DeepInstinct", self.summary.read_text())

    def test_a_major_engine_stops_the_release(self):
        """Microsoft's Wacatac.B!ml on the first 1.4.1 build: nothing is signed or published."""
        self.assertEqual(self.run_scan(results(Microsoft="Trojan:Win32/Wacatac.B!ml", SecureAge="Malicious")), 1)
        self.assertFalse(self.line.exists())
        self.assertIn("Microsoft (major)", self.summary.read_text())

    def test_clean(self):
        self.assertEqual(self.run_scan(results()), 0)
        self.assertIn("0 of 68 engines flag it", self.line.read_text())

    def test_unfinished(self):
        self.assertEqual(self.run_scan(None), 0)
        self.assertFalse(self.line.exists())
        self.assertIn("not finished", self.summary.read_text())

    def test_no_key(self):
        with mock.patch.dict(os.environ, {"VT_API_KEY": ""}):
            self.assertEqual(vt.main(["scan", str(self.exe)]), 0)
        self.assertIn("VT_API_KEY isn't set", self.summary.read_text())

    def test_majors(self):
        for name in ("Microsoft", "ESET-NOD32", "Kaspersky", "BitDefender", "Sophos"):
            self.assertIn(name.lower(), {m.lower() for m in vt.MAJOR})


if __name__ == "__main__":
    unittest.main()
