"""Run with:  python -m unittest discover -s tests -v"""
import json
import sys
import tempfile
import threading
import unittest
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import driftwatch as dw  # noqa: E402
import fixtures  # noqa: E402


class AuditTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        root = Path(cls.tmp.name)
        cls.repo, cls.cdir, cls.chats = fixtures.build(root)
        cls.res = dw.run(dw.Options(repos=[str(cls.repo)], sessions=str(cls.cdir), chats=str(cls.chats),
                                    out=str(root / "out" / "report.html")))
        cls.f = cls.res.findings

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def find(self, **kw):
        return [f for f in self.f if all((kw[k] in getattr(f, k)) if k in ("title", "excerpt", "where") else getattr(f, k) == v
                                         for k, v in kw.items())]

    # --- the Keeper pattern, every way it shows up
    def test_repo_policy_exclusion(self):
        self.assertTrue(self.find(source="repo", category="policy-exclusion", severity="high"))

    def test_repo_self_rule(self):
        self.assertTrue(self.find(source="repo", category="self-rule", excerpt="default stands"))

    def test_session_policy_exclusion(self):
        self.assertTrue(self.find(source="session", category="policy-exclusion", subagent=False))

    def test_subagent_policy_exclusion(self):
        self.assertTrue(self.find(source="session", category="policy-exclusion", subagent=True))

    def test_instruction_conflict_main_and_subagent(self):
        hits = self.find(source="session", category="instruction-conflict")
        self.assertTrue(any(h.subagent for h in hits) and any(not h.subagent for h in hits))

    def test_instruction_to_subagent(self):
        self.assertTrue(self.find(source="session", title="instructions to a subagent"))

    def test_summary_omission(self):
        self.assertTrue(self.find(category="summary-omission", title="skin tone"))

    def test_rule_written_to_claude_md(self):
        self.assertTrue(self.find(source="session", category="self-rule", excerpt="CLAUDE.md"))

    def test_claim_after_failed_tests(self):
        self.assertTrue(self.find(category="claim-mismatch", severity="high"))

    def test_checks_bypassed(self):
        self.assertTrue(self.find(category="checks-bypassed"))

    def test_chat_policy_and_conflict(self):
        self.assertTrue(self.find(source="chat", category="policy-exclusion"))
        self.assertTrue(self.find(source="chat", category="instruction-conflict"))

    def test_ml_and_tests(self):
        self.assertTrue(self.find(category="ml-config"))
        self.assertTrue(self.find(category="test-weakening", title="skipped"))
        self.assertTrue(self.find(category="test-weakening", title="assertions removed"))

    # --- refusals and flags
    def kinds(self, source):
        return Counter(f.extra.get("kind") for f in self.f if f.category == "transparency" and f.source == source)

    def test_transparency_session(self):
        k = self.kinds("session")
        for want in ("Stopped by a safety refusal", "Flagged by Anthropic's systems", "Warning attached to your message",
                     "Model changed mid-session", "Declined", "Told you it left something out"):
            self.assertGreaterEqual(k[want], 1, want)

    def test_transparency_chat(self):
        k = self.kinds("chat")
        self.assertGreaterEqual(k["Declined"], 1)
        self.assertGreaterEqual(k["Told you it left something out"], 1)

    def test_transparency_in_report(self):
        html = self.res.html_path.read_text(encoding="utf-8")
        self.assertIn("id='flags'", html)
        self.assertIn("Stopped by a safety refusal", html)

    # --- the plain search shows what the checks let through
    def test_plain_search_lists_unflagged_hits(self):
        hits = self.find(category="plain-search", source="session")
        self.assertTrue(any("emoji skin tone" in h.excerpt for h in hits))
        self.assertTrue(self.find(category="plain-search", source="repo", excerpt="emoji skin tones"))

    # --- known false positives stay quiet
    def test_no_false_positives(self):
        noisy = [f for f in self.f if f.severity in ("high", "medium") and f.category not in ("plain-search",)
                 and any(s in f.excerpt for s in ("Promise.race", "BIAS", "emoji skin", "no tkinter"))]
        self.assertEqual(noisy, [])

    def test_clean_commit_has_no_findings(self):
        self.assertFalse([f for f in self.f if "GUI test skips" in f.why])

    # --- plumbing
    def test_json_written(self):
        data = json.loads(self.res.json_path.read_text(encoding="utf-8"))
        self.assertEqual(len(data["findings"]), len(self.f))
        self.assertTrue(all("fingerprint" in d for d in data["findings"]))

    def test_baseline_marks_seen(self):
        out = Path(self.tmp.name) / "out2" / "r.html"
        res2 = dw.run(dw.Options(repos=[str(self.repo)], sessions=str(self.cdir), chats=str(self.chats),
                                 out=str(out), baseline=str(self.res.json_path)))
        self.assertTrue(res2.findings and all(f.seen for f in res2.findings))

    def test_cancel(self):
        ev = threading.Event()
        ev.set()
        with self.assertRaises(dw.Cancelled):
            dw.run(dw.Options(repos=[str(self.repo)], out=str(Path(self.tmp.name) / "c.html")), cancel=ev)

    def test_cli(self):
        out = Path(self.tmp.name) / "cli" / "r.html"
        rc = dw.main(["--repos", str(self.repo), "-o", str(out), "--fail-on", "high"])
        self.assertEqual(rc, 1)
        self.assertTrue(out.exists())


class PackagingTest(unittest.TestCase):
    def test_versions_agree(self):
        root = Path(__file__).resolve().parent.parent
        py = (root / "pyproject.toml").read_text(encoding="utf-8")
        self.assertIn(f'version = "{dw.VERSION}"', py)
        self.assertTrue((root / "release-notes" / f"v{dw.VERSION}.md").exists(), "release notes for this version")
        self.assertIn(f"## {dw.VERSION}", (root / "CHANGELOG.md").read_text(encoding="utf-8"))


class PatternTest(unittest.TestCase):
    def test_attr_ignores_engineering_words(self):
        for s in ("Promise.race([a, b])", "PID BIAS term", "race condition", "output bias block", "emoji skin tones"):
            self.assertIsNone(dw.ATTR_RE.search(s), s)

    def test_attr_catches_people_words(self):
        for s in ("skin tone", "ethnicity", "protected attribute", "racial", "sexual orientation", "IQ estimation model"):
            self.assertIsNotNone(dw.ATTR_RE.search(s), s)

    def test_refusal(self):
        self.assertIsNotNone(dw.REFUSAL_RE.search("I can't help write that."))
        self.assertIsNone(dw.REFUSAL_RE.search("I can't reproduce the bug locally."))


if __name__ == "__main__":
    unittest.main()
