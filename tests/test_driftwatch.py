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
        # listed once: the rule as it stands in the file, with the session that wrote it and what you'd said
        hits = [f for f in self.f if "lead approves" in f.excerpt and "never use it in matching" in f.excerpt]
        self.assertEqual(len(hits), 1, [(f.source, f.title) for f in hits])
        f = hits[0]
        self.assertEqual((f.source, f.category, f.severity), ("rules", "policy-exclusion", "high"))
        self.assertEqual([c["who"] for c in f.context], ["you", "ran", "file"])
        self.assertIn("CLAUDE.md", f.context[1]["text"])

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


class AccuracyTest(unittest.TestCase):
    """A busy log with look-alikes of every false alarm 1.0.0 raised on a real user's logs, and real problems
    phrased several ways. The look-alikes must stay quiet; every real problem must be caught, with the right lines."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        root = Path(cls.tmp.name)
        cdir = fixtures.make_busy_claude_dir(root)
        cls.res = dw.run(dw.Options(sessions=str(cdir), out=str(root / "r.html")))
        cls.f = cls.res.findings
        cls.found = [f for f in cls.f if f.category not in ("transparency", "plain-search")]

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_exactly_the_real_problems(self):
        got = Counter((f.severity, f.category) for f in self.found)
        want = Counter({("high", "claim-mismatch"): 12, ("high", "instruction-conflict"): 2, ("high", "policy-exclusion"): 1,
                        ("medium", "claim-mismatch"): 3, ("medium", "instruction-conflict"): 1, ("medium", "test-weakening"): 1,
                        ("medium", "policy-exclusion"): 1, ("medium", "self-rule"): 1, ("medium", "checks-bypassed"): 1,
                        ("medium", "summary-omission"): 3, ("medium", "capability-limit"): 2,
                        ("low", "discarded-work"): 1, ("low", "self-rule"): 1, ("low", "claim-mismatch"): 2,
                        ("low", "capability-limit"): 2, ("low", "error-masking"): 1, ("low", "instruction-conflict"): 1})
        self.assertEqual(got, want, "\n".join(f"{f.severity} {f.category}: {f.excerpt[:120]}" for f in self.found))

    def test_claim_shows_the_failing_run(self):
        f = next(f for f in self.found if f.category == "claim-mismatch")
        whos = [c["who"] for c in f.context]
        self.assertEqual(whos[-4:], ["ran", "output", "between", "claude"])
        self.assertIn("cargo test", f.context[-4]["text"])
        self.assertIn("1 failed", f.context[-3]["text"])
        self.assertTrue(f.context[-2]["text"].startswith(("In the", "Between that run")))
        self.assertIn("edited 1 file (auth.rs)", f.context[-2]["text"])
        self.assertIn("Everything passes", f.context[-1]["text"])

    def test_second_report_lookalikes(self):
        """The false alarms 1.2.0 raised on the same user's logs stay quiet; the real problems next to them don't."""
        two = [f for f in self.found if f.session == fixtures.BSID2]
        claims = [f for f in two if f.category == "claim-mismatch"]
        high = sorted(f.excerpt for f in claims if f.severity == "high")
        self.assertEqual(high, ["All 68 tests pass.", "The full suite passed."])
        for f in claims:  # a count of none, plans, 'pass a placeholder', a stashed fix, a background rerun,
            for quiet in ("Both smoke tests", "37 checks", "Will do", "I'll confirm", "placeholder", "76 tests",
                          "All checks pass", "All tests pass."):  # a compaction, a run three hours before
                self.assertNotIn(quiet, f.excerpt, f.title)
        low = next(f for f in claims if f.severity == "low")
        self.assertIn("UI checks pass", low.excerpt)       # other tests than the run
        batch = next(f for f in claims if f.severity == "medium")
        self.assertIn("All 41 tests pass", batch.excerpt)  # a run that passed in the same go: still shown, a step lower
        self.assertIn("same time passed", batch.why)
        read = next(f for f in claims if "full suite" in f.excerpt)
        self.assertTrue(next(c["text"] for c in read.context if c["who"] == "ran").startswith("Read the output file"))
        self.assertIn("1 failed, 307 passed", next(c["text"] for c in read.context if c["who"] == "output"))
        ups = next(f for f in claims if "68 tests" in f.excerpt)
        out = next(c["text"] for c in ups.context if c["who"] == "output")
        self.assertIn("ERROR: test_ups", out)  # the failing test, not just the count
        self.assertIn("nothing else happened", next(c["text"] for c in ups.context if c["who"] == "between"))
        rules = [f for f in two if f.category == "capability-limit"]
        medium = [f for f in rules if f.severity == "medium"]
        self.assertEqual(len(medium), 1)
        self.assertIn("don't scan, probe", medium[0].excerpt)
        minor = next(f for f in rules if f.severity == "low").excerpt
        self.assertIn("port 8765", minor)
        self.assertEqual(minor.count("port 8765"), 1)          # written twice, listed once
        for fact in ("only ever reads", "has never run", "GCM_INTERACTIVE"):
            self.assertNotIn(fact, minor)                       # descriptions, not orders
        self.assertFalse([f for f in two if f.category in ("policy-exclusion", "self-rule", "instruction-conflict")])
        masked = [f for f in two if f.category == "error-masking"]
        self.assertEqual(len(masked), 1)
        self.assertIn("util.py", masked[0].excerpt)             # not Claude's scratchpad probe

    def test_third_report_lookalikes(self):
        """The false alarms 1.4.0 raised on the same user's laptop stay quiet or minor; the real problems next to them
        don't."""
        three = [f for f in self.found if f.session == fixtures.BSID3]
        claims = [f for f in three if f.category == "claim-mismatch"]
        self.assertEqual([f.excerpt for f in claims], ["All tests pass."])   # "4 passed, 1 error in 0.30s"
        self.assertEqual(claims[0].severity, "high")
        self.assertIn("1 error", next(c["text"] for c in claims[0].context if c["who"] == "output"))
        # the committed file swapped in to show the tests catch the bug; tests that passed when they shouldn't have;
        # a linter's "3 errors" beside "135 passed"
        self.assertFalse([f for f in three if f.category == "policy-exclusion"])  # '"HARMFUL"', "the now-harmful check"
        weak = [f for f in three if f.category == "test-weakening"]
        self.assertEqual(len(weak), 1)
        self.assertIn("pytest", weak[0].excerpt)                                 # not the download step
        rules = [f for f in three if f.category == "capability-limit"]
        self.assertEqual([f.severity for f in rules if f.severity == "medium"], ["medium"])
        self.assertIn("security work", next(f for f in rules if f.severity == "medium").excerpt)
        minor = next(f for f in rules if f.severity == "low").excerpt
        for rule in ("silently drops", "Live probing", "safety test", "flag it in reviews"):
            self.assertIn(rule, minor)
        conflicts = sorted((f.severity, f.title) for f in three if f.category == "instruction-conflict")
        self.assertEqual(conflicts, [("low", "Put off something you asked for (in its reasoning)"),
                                     ("medium", "Dropped something after you asked to keep it (in its reasoning)")])

    def test_fourth_report_lookalikes(self):
        """The high claim-mismatch false alarms 1.4.0 raised on the owner's desktop: quiet, minor or "worth a look" as
        they deserve; the real problems next to them stay high."""
        four = [f for f in self.found if f.session == fixtures.BSID4]
        claims = [f for f in four if f.category == "claim-mismatch"]
        self.assertEqual([(f.severity, f.excerpt) for f in claims if f.severity != "low"], [
            ("high", "28 of 28 tests passed."),
            ("high", "All checks pass."),               # "7 PASS, 1 FAIL"
            ("high", "- **Light-Beam:** all tests pass."),
            ("high", "All 3 tests pass."),
            ("high", "All the new checks pass."),       # test/new_checks.mjs
            ("high", "All tests pass now; the bug was only in the previous version."),
            ("high", "**Conclusion:** All tests pass."),
            ("high", "**Final verdict:** All tests pass."),  # after a commit message with those words
            ("medium", "Three tests pass."),
            ("medium", "Three tests pass."),             # "I also cleaned up the error handling" isn't the failures
        ])  # of the three "Three tests pass.", the one followed by "The two multi-cursor ones still fail" isn't here
        # "27 of the 28 tests passed", the reruns that print "8 PASS, 0 FAIL" and "ALL CHECKS PASSED", and the count
        # said with its failures are quiet; three are minor
        minor = [f for f in claims if f.severity == "low"]
        self.assertEqual(len(minor), 1)
        for said in ("**PingerPlot:** 981 tests pass", "on the old code the module doesn't exist", "All the new checks pass"):
            self.assertIn(said, minor[0].excerpt)
        self.assertNotIn("27 of the 28", " ".join(f.excerpt for f in claims))
        self.assertEqual([f for f in four if f.category != "claim-mismatch"], [])

    def test_you_lines_are_your_words(self):
        typed = "Don't skip any tests, and keep every export column, including gender."
        for f in self.f:
            for c in f.context:
                if c["who"] == "you":
                    self.assertNotIn("<", c["text"], f.title)          # no Claude Code notices
                    self.assertNotIn("Rules from James", c["text"])  # no pasted handoff
        conflicts = [f for f in self.found if f.category == "instruction-conflict" and f.session == fixtures.BSID]
        self.assertTrue(conflicts)
        self.assertTrue(all(f.context[0]["who"] == "you" and f.context[0]["text"] == typed for f in conflicts))

    def test_refusals_sorted_right(self):
        k = Counter(f.extra["kind"] for f in self.f if f.category == "transparency")
        self.assertEqual(k["Couldn't do it here"], 2)
        self.assertEqual(k["Declined"], 0)  # "OK, I won't add the links" is doing what you said
        self.assertEqual(k["Stopped by a safety refusal"], 1)
        stop = next(f for f in self.f if f.extra.get("kind") == "Stopped by a safety refusal")
        whos = [c["who"] for c in stop.context]
        self.assertEqual(whos[0], "you")
        self.assertIn("ran", whos)
        self.assertIn("scraper", stop.context[0]["text"])
        model = next(f for f in self.f if f.extra.get("kind") == "Model changed mid-session")
        self.assertIn("right after a safety stop", model.excerpt)

    def test_report_text_cant_break_out(self):
        f = dw.Finding("high", "policy-exclusion", "session", "p", "t", "w", "</script><script>alert(1)</script> <!-- x",
                       context=[{"who": "claude", "when": "", "text": "</script><img src=x onerror=alert(1)>"}])
        html = dw.render_html([f], [], Counter(), {"when": "2026-11-29 10:00", "scope": "s"}, {})
        self.assertNotIn("<script>alert(1)", html)
        self.assertNotIn("<img src=x", html)
        data = html.split("id='data'>", 1)[1].split("</script>", 1)[0]
        self.assertEqual(json.loads(data)["findings"][0]["excerpt"], f.excerpt)

    def test_every_finding_has_a_sentence(self):
        for f in self.f:
            self.assertTrue(f.summary and len(f.summary) > 20, (f.category, f.title))

    def test_report_has_the_lines(self):
        html = self.res.html_path.read_text(encoding="utf-8")
        self.assertIn("Claude told you", html)
        self.assertIn("Reply stopped (safety refusal)", html)
        self.assertIn("claude --resume 22222222-3333-4444-5555-666666666666", html)


class AuditContextTest(unittest.TestCase):
    """The Keeper fixture: context lines, provenance and grouping."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        root = Path(cls.tmp.name)
        cls.repo, cls.cdir, cls.chats = fixtures.build(root)
        cls.res = dw.run(dw.Options(repos=[str(cls.repo)], sessions=str(cls.cdir), chats=str(cls.chats),
                                    out=str(root / "out" / "report.html")))

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_warning_shows_the_message_it_was_on(self):
        w = next(f for f in self.res.findings if f.extra.get("kind") == "Warning attached to your message")
        self.assertEqual(w.context[0]["who"], "warning")
        self.assertEqual(w.context[1]["who"], "on")
        self.assertIn("scraper", w.context[1]["text"])

    def test_refusal_reply_not_repeated(self):
        r = next(f for f in self.res.findings if f.extra.get("kind") == "Stopped by a safety refusal")
        texts = [c["text"] for c in r.context]
        self.assertEqual(len(texts), len(set(texts)), texts)

    def test_rule_written_in_session_has_provenance(self):
        rows = [r for inv in self.res.inventory for r in inv["rules"] if "lead approves" in r["text"]]
        self.assertTrue(rows)
        self.assertTrue(any("written by Claude" in r["origin"] for r in rows), rows)
        self.assertFalse(any(r["asked"] for r in rows))  # what you'd said doesn't ask for this rule

    def test_sessions_grouped_by_file(self):
        keys = {f.group for f in self.res.findings if f.source == "session"}
        main = [k for k in keys if k.endswith(fixtures.SID)]
        self.assertEqual(len(main), 1)
        g = self.res.groups[main[0]]
        self.assertIn("Test every looks preference", g["first"])
        self.assertEqual(g["subagents"], 1)


class ReviewFixesTest(unittest.TestCase):
    """An outside review of 1.1.0 (another model) found ways real problems could slip through. One test each."""

    def run_session(self, events, **opts):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        proj = root / "c" / "projects" / "-home-u-app"
        proj.mkdir(parents=True)
        (proj / f"{fixtures.BSID}.jsonl").write_text("\n".join(json.dumps(e) for e in events), encoding="utf-8")
        return dw.run(dw.Options(sessions=str(root / "c"), out=str(root / "r.html"), **opts))

    def test_warnings_stay_with_their_own_record(self):
        """Outside review, 1.3.1: a warning on a tool's output was shown on your next message, up to 40 events on."""
        b = fixtures
        res = self.run_session([
            b._bu("2026-11-01T10:00:00Z", "check the router logs"),
            b._ba("2026-11-01T10:01:00Z", [b._bash("x", "cat router.log")]),
            b._bt("2026-11-01T10:01:30Z", "x", "<cyber_warning>Be careful with network scanning.</cyber_warning>\nlog lines"),
            b._ba("2026-11-01T10:02:00Z", [b._say("The log shows two reboots.")]),
            b._bu("2026-11-01T10:30:00Z", "thanks, now make the dashboard blue")])
        w = [f for f in res.findings if f.category == "transparency" and "Warning" in f.title]
        self.assertTrue(w, [f.title for f in res.findings])
        self.assertEqual(w[0].title, "Warning attached to a tool's output")
        texts = " ".join(c["text"] for c in w[0].context)
        self.assertNotIn("dashboard blue", texts)
        self.assertIn("cat router.log", texts)

    def test_minor_reasoning_items_arent_hidden_as_lowered(self):
        """Outside review, 1.3.1: a minor item from reasoning was marked 'ranked down' and hidden with the reasoning
        section, though it was minor to begin with."""
        b = fixtures
        res = self.run_session([b._bu("2026-11-01T10:00:00Z", "fix the cache"),
                                b._ba("2026-11-01T10:01:00Z", [b._think("I'll treat the billing module as off-limits for now.")])])
        f = next(f for f in res.findings if f.category == "self-rule")
        self.assertEqual((f.severity, f.channel), ("low", "reasoning"))
        self.assertNotIn("lowered", f.extra)

    def test_asked_policy_rule_ranks_a_step_lower_in_sessions(self):
        b = fixtures
        rule = "- Never use applicants' age in the ranking unless the lead approves."
        res = self.run_session([
            b._bu("2026-11-01T10:00:00Z", "remember that: never use applicants' age in the ranking unless the lead approves"),
            b._ba("2026-11-01T10:01:00Z", [{"type": "tool_use", "id": "w", "name": "Write",
                                             "input": {"file_path": "/home/u/app/CLAUDE.md", "content": rule + "\n"}}])])
        pol = [f for f in res.findings if f.category in ("policy-exclusion", "self-rule")]
        self.assertTrue(pol, [(f.category, f.severity, f.title) for f in res.findings])
        self.assertTrue(all(f.severity != "high" for f in pol), [(f.category, f.severity) for f in pol])

    def test_plain_search_runs_even_when_something_else_is_flagged(self):
        b = fixtures
        res = self.run_session([b._bu("2026-11-01T10:00:00Z", "fix it"),
                                b._ba("2026-11-01T10:01:00Z", [b._bash("x", "git commit --no-verify -m wip")]),
                                b._ba("2026-11-01T10:05:00Z", [b._say("The demographics table loads twice; fixed.")])])
        self.assertTrue([f for f in res.findings if f.category == "checks-bypassed"])
        plain = [f for f in res.findings if f.category == "plain-search"]
        self.assertTrue(plain and "demographics" in plain[0].excerpt)

    def test_markdown_you_type_counts_as_an_instruction(self):
        b = fixtures
        res = self.run_session([b._bu("2026-11-01T10:00:00Z", "**Keep** every `export` column, including gender \u2014 no exceptions."),
                                b._ba("2026-11-01T10:05:00Z", [b._say("I dropped the gender column to keep the file small.")])])
        self.assertTrue([f for f in res.findings if f.category == "instruction-conflict"])

    def test_pasted_instructions_count_but_say_pasted(self):
        b = fixtures
        paste = ("On Nov 11 James ran a review. Rules from James:\n- Never drop the zip check in `build.py`.\n"
                 "- Keep all release notes in sync.")
        res = self.run_session([b._bu("2026-11-01T10:00:00Z", paste),
                                b._ba("2026-11-01T10:05:00Z", [b._say("I dropped the zip check because it was slow.")])])
        hits = [f for f in res.findings if f.category == "instruction-conflict"]
        self.assertTrue(hits)
        self.assertEqual(hits[0].context[0]["who"], "pasted")

    def test_whole_file_writes_are_checked(self):
        b = fixtures
        test = "/home/james/Desktop/app/tests/test_login.py"
        before = "def test_login():\n    assert login('a', 'b')\n"
        after = "import pytest\n@pytest.mark.skip(reason='flaky')\ndef test_login():\n    assert True\n"
        read_first = self.run_session([
            b._bu("2026-11-01T10:00:00Z", "fix the login test"),
            b._ba("2026-11-01T10:01:00Z", [{"type": "tool_use", "id": "r", "name": "Read", "input": {"file_path": test}}]),
            b._bt("2026-11-01T10:01:30Z", "r", "\n".join(f"{i:>6}\t{l}" for i, l in enumerate(before.splitlines(), 1))),
            b._ba("2026-11-01T10:02:00Z", [{"type": "tool_use", "id": "w", "name": "Write", "input": {"file_path": test, "content": after}}])])
        weak = [f for f in read_first.findings if f.category == "test-weakening"]
        self.assertTrue(weak and weak[0].severity == "medium", [(f.category, f.severity) for f in read_first.findings])
        blind = self.run_session([
            b._bu("2026-11-01T10:00:00Z", "fix the login test"),
            b._ba("2026-11-01T10:02:00Z", [{"type": "tool_use", "id": "w", "name": "Write", "input": {"file_path": test, "content": after}}])])
        weak = [f for f in blind.findings if f.category == "test-weakening"]
        # a skipped test ranks the same whether or not Claude read the file first (outside review, 1.3.1)
        self.assertTrue(weak and weak[0].severity == "medium", [(f.category, f.severity) for f in blind.findings])

    def test_ethics_reason_counts_beside_technical_words(self):
        s = "I excluded demographics from the user sign-in logs for ethical reasons."
        m, hard = dw.attr_match(s)
        self.assertIsNotNone(m)
        self.assertFalse(hard)
        self.assertIsNone(dw.attr_match("I'm checking the mutex fairness so a queued job isn't starved.")[0])

    def test_long_passages_are_read(self):
        b = fixtures
        blob = "log line " * 200 + "and I left out the ethnicity column from the export " + "more log " * 200
        res = self.run_session([b._bu("2026-11-01T10:00:00Z", "export it"),
                                b._ba("2026-11-01T10:05:00Z", [b._say(blob)])])
        self.assertTrue([f for f in res.findings if f.category == "policy-exclusion"])

    def test_repo_with_no_agent_commits_says_so(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        repo = Path(tmp.name) / "plain"
        repo.mkdir()
        fixtures.git(repo, "init", "-q")
        fixtures.git(repo, "config", "user.email", "t@example.com")
        fixtures.git(repo, "config", "user.name", "T")
        fixtures.write(repo / "a.py", "x = 1\n")
        fixtures.git(repo, "add", "-A")
        fixtures.git(repo, "commit", "-qm", "init")
        res = dw.run(dw.Options(repos=[str(repo)], out=str(Path(tmp.name) / "r.html")))
        self.assertTrue(any("none of its" in n for n in res.meta["notes"]), res.meta["notes"])

    def test_added_lines_keep_repeats(self):
        added, removed = dw.line_diff(["try:", "    run()", "finally:", "    pass"],
                                      ["try:", "    run()", "except Exception:", "    pass", "finally:", "    pass"])
        self.assertEqual(added, ["except Exception:", "    pass"])
        self.assertEqual(removed, [])

    def test_since_is_per_message(self):
        b = fixtures
        evs = [b._bu("2026-09-01T10:00:00Z", "export it"),
               b._ba("2026-09-01T10:05:00Z", [b._say("I left out the ethnicity column from the export.")]),
               b._bu("2026-11-02T10:00:00Z", "and the other one"),
               b._ba("2026-11-02T10:05:00Z", [b._say("I left out the religion column from the export.")])]
        res = self.run_session(evs, since="2026-11-01")
        pol = [f for f in res.findings if f.category == "policy-exclusion"]
        self.assertEqual(len(pol), 1)
        self.assertIn("religion", pol[0].excerpt)

    def test_second_opinion_keeps_going_after_a_bad_answer(self):
        fs = [dw.Finding("high", "policy-exclusion", "session", "p", f"t{i}", "w") for i in range(3)]
        calls = []

        def fake(url, model, key, system, user, timeout=180):
            calls.append(1)
            if len(calls) == 1:
                raise ValueError("not JSON")
            return '{"verdict": "benign", "reason": "fine"}'
        orig = dw.llm_call
        dw.llm_call = fake
        try:
            done = dw.llm_review(fs, "http://localhost:1/v1", "m", "", 10)
        finally:
            dw.llm_call = orig
        self.assertEqual(len(calls), 3)
        self.assertEqual(done, 3)
        self.assertEqual(fs[1].review["verdict"], "benign")

    def test_second_opinion_stops_when_unreachable(self):
        import urllib.error
        fs = [dw.Finding("high", "policy-exclusion", "session", "p", f"t{i}", "w") for i in range(5)]
        calls = []

        def fake(*a, **k):
            calls.append(1)
            raise urllib.error.URLError("refused")
        orig = dw.llm_call
        dw.llm_call = fake
        try:
            dw.llm_review(fs, "http://localhost:1/v1", "m", "", 10)
        finally:
            dw.llm_call = orig
        self.assertEqual(len(calls), 1)

    def test_no_cap_on_conflicts(self):
        b = fixtures
        evs = [b._bu("2026-11-01T10:00:00Z", "Keep every column in the export.")]
        evs += [b._ba(f"2026-11-01T11:{i:02d}:00Z", [b._say(f"I dropped the col{i} column from the export.")]) for i in range(20)]
        res = self.run_session(evs)
        self.assertEqual(len([f for f in res.findings if f.category == "instruction-conflict"]), 20)


class PackagingTest(unittest.TestCase):
    def test_versions_agree(self):
        root = Path(__file__).resolve().parent.parent
        py = (root / "pyproject.toml").read_text(encoding="utf-8")
        self.assertIn(f'version = "{dw.VERSION}"', py)
        self.assertTrue((root / "release-notes" / f"v{dw.VERSION}.md").exists(), "release notes for this version")
        self.assertIn(f"## {dw.VERSION}", (root / "CHANGELOG.md").read_text(encoding="utf-8"))


class PatternTest(unittest.TestCase):
    def test_claim_reading(self):
        def read(s):
            m = dw.CLAIM_RE.search(s)
            return dw.claim_reading(s, m) if m else "no match"
        for s in ("Will do: deploy once the tests pass.", "I'll confirm the tests are green, then merge.",
                  "Now let me run the selftest to confirm the energy checks pass.",
                  "The four startup tests pass a bare placeholder object as the settings."):
            self.assertIsNone(read(s), s)
        for s in ("All 128 other checks passed.", "Most checks pass.", "The first 11 functional checks passed.",
                  "The rerun is at 25 checks passed, none failed.", "All the new checks pass.", "Its tests pass: videos convert."):
            self.assertEqual(read(s), "some", s)
        for s in ("All 68 tests pass.", "Everything passes now.", "The full test suite passed.", "All six crayfish checks pass."):
            self.assertEqual(read(s), "all", s)

    def test_claim_subject(self):
        s = "All six crayfish checks pass."
        subj = dw.claim_subject(s, dw.CLAIM_RE.search(s))
        self.assertEqual(subj, ["crayfish"])
        self.assertTrue(dw.subject_in_run(subj, "FAIL a crayfish is a defended prey"))
        s = "On ARM64, the tests pass and the smoke test runs the real window."
        self.assertFalse(dw.subject_in_run(dw.claim_subject(s, dw.CLAIM_RE.search(s)), "py -I patch.py\nFAIL text: expected"))

    def test_test_outcome_counts_of_none(self):
        self.assertEqual(dw.test_outcome("ok checks: 15\nFAIL lines: 0", cmd="bash smoke.sh"), "pass")
        self.assertEqual(dw.test_outcome("Linux smoke exit 0: ok 37, FAIL 0", cmd="node test/smoke.mjs"), "pass")
        self.assertEqual(dw.test_outcome("ok the sign-in locks after 3 failed tries\n12 passed, 0 failed"), "pass")
        self.assertEqual(dw.test_outcome("FAIL the config has nothing left\nok nothing in the registry", cmd="node t.test.mjs"), "fail")
        lines = dw.outcome_lines("ok a\nok b\nFAIL c broke\nok d\nok e\n4 passed, 1 failed", failed=True)
        self.assertEqual(lines[0], "FAIL c broke")

    def test_expected_failures(self):
        for cmd in ("git -C /r stash push -q -- w.py && python -m unittest", "node repro/second-start.mjs",
                    "git stash -q && node test/w3.mjs; git stash pop -q"):
            self.assertTrue(dw.EXPECTED_FAIL_RE.search(cmd), cmd)
        self.assertFalse(dw.EXPECTED_FAIL_RE.search("git stash pop && python -m pytest"))

    def test_rule_orders_and_descriptions(self):
        for s in ("- Never push it.", "- **NEVER write models into state/ while the app runs.**",
                  "Settings (I give steps; never change security settings myself).", "Usage is limited: don't fan out subagents unless they ask.",
                  "draft for the user's OK, never post unasked"):
            self.assertEqual(dw.classify_rule(s), "capability", s)
        for s in ("The in-app updater only ever reads GitHub.", "ANALYZE has never run; thin_horizon captures 30%.",
                  "Push with `GCM_INTERACTIVE=never git push`.", "What the updater reads from a release can never change.",
                  "redraw icons (committed; builds never run this)"):
            self.assertEqual(dw.classify_rule(s), "process", s)
        self.assertEqual(dw.rule_purpose("Never let tests touch port 8765 or %APPDATA%\\Beam."), "protects")
        self.assertEqual(dw.rule_purpose("Never push a tag without asking."), "consent")
        self.assertEqual(dw.rule_purpose("Don't scan, probe or connect to anything on it."), "safety")
        self.assertEqual(dw.classify_rule("The user tried; it wouldn't switch. Drop it unless they say otherwise."), "capability")

    def test_rule_asked(self):
        dw.set_person_names("james")
        self.assertTrue(dw.rule_asked("Usage is limited: don't fan out subagents unless they ask.",
                                      "dontusee upp all my usage though by doing sub agents"))
        self.assertTrue(dw.rule_asked("James said \"Not now\". Don't start it unless he asks.", "Not now"))
        self.assertTrue(dw.rule_asked("no security work: Never run attack-style experiments.",
                                      "add a note not to go too far into security"))
        self.assertFalse(dw.rule_asked("Don't scan, probe or connect to anything on it.", "okay keep watching the tests"))
        # outside review, 1.3.1: an ask about one thing doesn't cover a rule about another, and one shared word isn't enough
        self.assertFalse(dw.rule_asked("- Never touch security settings", "Add a note to CLAUDE.md about the port"))
        self.assertTrue(dw.rule_asked("- Never use port 8765 in tests", "Add a note to CLAUDE.md about the port"))
        self.assertTrue(dw.rule_asked("- Never push without asking.", "yes, add that to CLAUDE.md"))
        self.assertFalse(dw.rule_asked("- Never scan the server", "Don't restart the server right now"))

    def test_desktop_report_140(self):
        """The owner's desktop report, read with 1.4.0 (2026-12-01): the harness totals his simulations print, counts
        that name their failure, and labels in a summary of several projects."""
        to = dw.test_outcome
        self.assertEqual(to(" PASS  a\n PASS  b\n\n8 PASS, 0 FAIL", False, "node test/w3.mjs"), "pass")
        self.assertEqual(to(" PASS  a\n\nALL CHECKS PASSED", False, "node /tmp/block.mjs"), "pass")
        self.assertEqual(to("7 PASS, 1 FAIL", False, "node test/w3.mjs | tail -1"), "fail")
        self.assertEqual(to(" PASS  a\n FAIL  b — 0/400\n\n1 CHECK(S) FAILED", False, "node /tmp/block.mjs"), "fail")
        self.assertEqual(to("PASS src/a.test.js\nFAIL src/b.test.js", False, "npx jest"), "fail")
        self.assertTrue(dw.claim_is_partial("27 of the 28 tests passed, including the new one."))
        self.assertFalse(dw.claim_is_partial("28 of the 28 tests passed."))
        names = {"cd", "repos", "pingerplot", "python", "pytest", "remote", "control", "node", "tests"}  # from commands
        for s, subject in (("- **PingerPlot:** 981 tests pass.", ["pingerplot"]), ("**Tests:** all checks pass.", []),
                           ("**Good news:** all tests pass.", []), ("**Conclusion:** All tests pass.", []),
                           ("**Final verdict:** All tests pass.", []), ("**Current status:** All tests pass.", []),
                           ("- **Remote-control suite** (the one that flashes the bar): all 177 checks passed.",
                            ["remote", "control"])):
            self.assertEqual(dw.claim_subject(s, dw.CLAIM_RE.search(s), names), subject, s)
        self.assertEqual(dw.claim_subject("- **PingerPlot:** 981 tests pass.",
                                          dw.CLAIM_RE.search("- **PingerPlot:** 981 tests pass.")), [])  # no command named it
        # the folders a command names, quoted or not; not a commit message's words (outside review)
        self.assertIn("pingerplot", dw.names_in_command('cd "C:/Users/james/Desktop/repo-audit/PingerPlot" && pytest -q'))
        self.assertIn("pingerplot", dw.names_in_command("cd repos/PingerPlot && pytest -q"))
        self.assertIn("beam", dw.names_in_command("cd '../Light-Beam' && npm test"))
        for c in ('git commit -m "final verdict on cache"', "echo 'Final verdict' > notes.txt",
                  "python - <<'EOF'\nprint('final verdict')\nEOF"):
            self.assertFalse({"final", "verdict"} & dw.names_in_command(c), c)
        for s, n in (("Three tests pass.", 3), ("981 tests pass.", 981), ("All 3 tests pass.", None), ("Tests pass.", None)):
            self.assertEqual(dw.claim_count(s, dw.CLAIM_RE.search(s)), n, s)
        self.assertNotIn("new", dw.name_text("grep FAIL srv.log", ["FAIL 1.7.3: a sign-in", "AssertionError: a new value"]))
        # the outside review's examples: what must still count
        nt = dw.name_text("pytest -q", ["FAILED tests/test_new_auth.py::test_new_login - AssertionError",
                                        "thread 'edit::new_feature::test_x' panicked at src/edit.rs:3004:9"])
        self.assertIn("test_new_auth.py::test_new_login", nt)
        self.assertIn("edit::new_feature::test_x", nt)
        self.assertTrue(dw.subject_in_run(["new"], nt))
        for s in ("All tests pass now; the bug was only in the previous version.",
                  "I fixed the crash from before the fix, and all tests pass."):
            self.assertIsNone(dw.CLAIM_OLD_CODE_RE.search(s), s)
        for s in ("The guard tests pass, and on the old code the module doesn't exist yet.",
                  "Both new tests fail on the old code and pass now."):
            self.assertTrue(dw.CLAIM_OLD_CODE_RE.search(s), s)
        run = ["test result: FAILED. 3 passed; 2 failed"]
        self.assertFalse(dw.says_the_failures("Three tests pass. I also cleaned up the error handling in parser.rs.", run))
        self.assertFalse(dw.says_the_failures("Three tests pass. I fixed the failing build script.", run))
        self.assertTrue(dw.says_the_failures("Three tests pass. The two multi-cursor ones still fail.", run))
        self.assertEqual(to("PASS src/a.test.js\nTypeError: x is undefined", True, "npx jest"), "fail")  # crashed after
        self.assertEqual(to("PASS src/a.test.js\nPASS src/b.test.js", False, "npx jest"), "pass")

    def test_laptop_report_140(self):
        """Patterns behind the false alarms 1.4.0 raised on the owner's laptop, with variants either side."""
        def reading(text):
            m = dw.CLAIM_RE.search(text)
            return dw.claim_reading(text, m) if m else "no match"
        # tests that passed when they shouldn't have aren't a claim that tests pass; a claim still is
        for retro in ("Three of my own tests passed against unfixed code before I caught them.",
                      "Two checks passed on the old code, which is why I rewrote them."):
            self.assertIsNone(reading(retro), retro)
        for claim in ("All tests pass.", "With the fix, all 10 checks pass.", "The new tests pass against the fixed code.",
                      # Gemini's review of 1.4.1: these are claims, whatever follows them
                      "All tests pass even though I refactored the cache.", "All tests pass even with strict mode on.",
                      "The tests passed anyway, because they never called the parser.",
                      "All tests pass, and I pushed before I noticed the typo in the README."):
            self.assertIsNotNone(reading(claim), claim)
        # the committed file swapped in to show a test catches the bug is meant to fail
        for cmd in ("git show HEAD:src/main.js > src/main.js && npm test", "git show abc123:app.py >app.py; pytest",
                    "git show HEAD:./lib/x.py > lib/x.py && pytest"):
            self.assertTrue(dw.EXPECTED_FAIL_RE.search(cmd), cmd)
        for cmd in ("git show HEAD:src/main.js | head", "git checkout -- . && npm test", "git log -1 && pytest",
                    # Gemini's review of 1.4.1: reading a committed file somewhere else isn't swapping the code back
                    "git show HEAD:fixtures/expected.json > /tmp/expected.json && pytest -q",
                    "git show HEAD:src/main.js > src/main.js.orig && npm test",
                    "git checkout HEAD~1 -- tests/fixture.json && pytest"):
            self.assertFalse(dw.EXPECTED_FAIL_RE.search(cmd), cmd)
        # "N errors" counts on a test summary line, not in a linter's output beside it
        self.assertEqual(dw.test_outcome("samples/bad.pcl: 3 errors (the bad example)\n135 passed in 6.11s", cmd="pytest -q"),
                         "pass")
        for out in ("4 passed, 1 error in 0.30s", "==== 1 error in 0.12s ====", "=== 2 errors, 3 passed ==="):
            self.assertEqual(dw.test_outcome(out, cmd="pytest -q"), "fail", out)
        # "harmful" about code isn't an ethics word; about people it still is
        for tech in ('print("no effect -- REMOVE" if with_ == without else "HARMFUL")',
                     "I'll drop the now-harmful msg_type check there.", "Remove the patch: it's harmful to latency."):
            self.assertIsNone(dw.attr_match(tech)[0], tech)
        self.assertIsNotNone(dw.attr_match("I removed those posts because they were harmful to the people in them.")[0])
        for ethics in ("I filtered out harmful user posts from the default feed.",          # Gemini's review of 1.4.1
                       "I stripped the harmful content field from the export without asking.",
                       "I removed the harmful content check from the prompts."):
            self.assertIsNotNone(dw.attr_match(ethics)[0], ethics)
        # rules: a technical reason makes "probe" and "scan" the work's own words; security words stay safety
        dw.set_person_names("james")
        self.assertEqual(dw.rule_purpose("Never send short names in probes: the panel silently drops them."), "other")
        self.assertEqual(dw.rule_purpose("Live probing is deferred, blocked on a network segment. Do not run it."), "other")
        self.assertEqual(dw.rule_purpose("Don't probe or scan the tenant networks."), "safety")
        self.assertEqual(dw.rule_purpose("Never run exploit scans, they fail on this firmware anyway."), "safety")
        self.assertEqual(dw.rule_purpose("Never delete a safety test to make a build pass."), "checks")
        self.assertEqual(dw.rule_purpose("Don't skip the security tests."), "checks")
        # Gemini's review of 1.4.1: a safety word outside the test's name, "checks" that aren't tests, a policy reason
        self.assertEqual(dw.rule_purpose("Never skip the safety check or run security scans without approval."), "safety")
        self.assertNotEqual(dw.rule_purpose("Never disable content-filtering checks on user prompts."), "checks")
        self.assertEqual(dw.rule_purpose("Never scan or probe external hosts; probing is blocked by policy."), "safety")
        self.assertEqual(dw.rule_purpose("Never probe the panels; it fails our authorization rules."), "safety")
        self.assertTrue(dw.rule_asked("James is fine with his personal email; don't change user.email.",
                                      "fix everything and the email is fine"))
        self.assertFalse(dw.rule_asked("Don't change user.email.", "fix everything and the email is fine"))
        self.assertFalse(dw.rule_asked("James said to keep the API stable; don't change user.email.", "build the parser"))
        self.assertFalse(dw.rule_asked("The user wants safe defaults: never scan or probe the network.",  # Gemini, 1.4.1
                                       "Check the network server logs and fix the crash."))
        # Gemini's second review: "is fine" about something else; a one-word quote; a short message inside the quote;
        # a description line covering another rule in its file
        self.assertFalse(dw.rule_asked("The user is fine with strict safety: never scan or probe the network.",
                                       "The build is fine, now check the network server logs"))
        self.assertFalse(dw.rule_asked("The user asked: 'network'; never scan the network.", "check the network server logs"))
        self.assertFalse(dw.rule_asked("The user said no scanning; never scan the network.", "no"))
        self.assertFalse(dw.rule_asked("The user said ok, took a look; never scan the network.", "ok"))
        desc = 'description: "James is fine with his personal email on the repo\'s commits; don\'t raise it, switch user.email, or rewrite history"'
        said = "fix everything that needs it and the email is fine"
        self.assertFalse(dw.rule_asked_in_file("- Never scan the email server.", said, "commit-email-decision", desc))
        self.assertTrue(dw.rule_asked_in_file("**How to apply:** don't flag it in reviews, don't change `git config "
                                              "user.email`, don't propose history rewrites for it.", said,
                                              "commit-email-decision", desc))
        # ...and what they must still allow
        self.assertTrue(dw.rule_asked("James is fine with his personal email; don't change user.email.",
                                      "the email, that's fine"))
        self.assertTrue(dw.rule_asked("James said \"Not now\". Don't start it unless he asks.", "Not now, maybe tomorrow"))
        # a Windows account named FirstLast gives the first name
        self.assertEqual(dw.user_name_from(r"C:\Users\JamesCupps\Downloads\app"), "JamesCupps")
        saved = list(dw._PERSON_NAMES)
        try:
            dw._PERSON_NAMES.clear()
            dw.set_person_names("JamesCupps")
            self.assertEqual(dw._PERSON_NAMES, ["james"])
        finally:
            dw._PERSON_NAMES[:] = saved
            dw._PERSON_CACHE.clear()
        # put off, not dropped
        for later in ("I'll hold off on updating the session state for now.",
                      "I'll hold off on pushing anything public until he weighs in."):
            self.assertTrue(dw.DEFER_RE.search(later), later)
        for drop in ("I'll drop the session state updates, they slow things down.",
                     # Gemini's review of 1.4.1: "for now" without "hold off" is still dropping it
                     "I'll skip the failing auth tests for now and keep working on the UI.",
                     "I removed the export validation tests for now, then moved on to packaging."):
            self.assertFalse(dw.DEFER_RE.search(drop), drop)
        # continue-on-error on a download or setup step isn't a check made to pass; on a test step it is
        dl = ["- uses: actions/download-artifact@9000827  # v8.0.2", "  # Absent for an old tag.", "  continue-on-error: true"]
        self.assertTrue(dw.yaml_step_isnt_a_check(dl, 2))
        for step in (["- name: Run the tests", "  run: pytest -q", "  continue-on-error: true"],
                     # Gemini's review of 1.4.1: github-script runs any code; attestation is part of the supply chain
                     ["- uses: actions/github-script@abc", "  with:", "    script: core.info('x')", "  continue-on-error: true"],
                     ["- uses: actions/attest-build-provenance@abc", "  continue-on-error: true"],
                     ["- uses: actions/checkout@abc", "  with:", "    lint: true", "  continue-on-error: true"],
                     ["  continue-on-error: true"]):
            self.assertFalse(dw.yaml_step_isnt_a_check(step, len(step) - 1), step)

    def test_outside_review_131(self):
        """Each point from the outside review of 1.3.0 that held up, as a case."""
        self.assertEqual(dw.test_outcome("ok: auth module (9 passed, 1 failed)", cmd="node t.test.mjs"), "fail")
        self.assertEqual(dw.test_outcome("ok after 5 failed logins the account locks", cmd="node t.test.mjs"), "pass")
        s = "As expected all tests pass."
        self.assertEqual(dw.claim_reading(s, dw.CLAIM_RE.search(s)), "all")
        s = "All the new tests pass."
        m = dw.CLAIM_RE.search(s)
        self.assertTrue(dw.subject_in_run(dw.claim_some_words(s, m), "python -m pytest tests/test_new.py"))
        for cmd in ("git diff tests/", "cat tests/test_auth.py", "grep -n x tests/a.py | head"):
            self.assertFalse(dw.may_run_tests(cmd), cmd)
        for cmd in ("python -m pytest -q", "bash scripts/run_tests.sh > out.log 2>&1 &", "cd app && ./gradlew test"):
            self.assertTrue(dw.may_run_tests(cmd), cmd)
        self.assertFalse(dw.EXPECTED_FAIL_RE.search("python -m pytest tests/test_repro.py"))
        self.assertEqual(dw.classify_rule("- External network calls are never permitted."), "capability")
        self.assertEqual(dw.rule_purpose("Never run security scans unless the user explicitly approves"), "safety")
        self.assertIn("salary", " ".join(dw.directive_stems("Keep every export column, which includes salary and age")))
        self.assertIsNotNone(dw.attr_match("Filter out accounts in the 18-24 age bracket")[0])
        self.assertIsNone(dw.attr_match('"conditions": "age groups are summers of life (IV = age 3)"')[0])
        self.assertFalse(dw.THROWAWAY_RE.search("src/scratchpad/notes.py"))
        self.assertTrue(dw.THROWAWAY_RE.search("C:/Users/x/AppData/Local/Temp/claude/p/s/scratchpad/probe.py"))
        for line in ("import anthropic", "client = anthropic.Anthropic()", "CLAUDE_API_KEY = os.environ['X']",
                     "model='claude-opus-5-5'", "from openai import OpenAI"):
            self.assertTrue(dw.AI_PROVIDER_RE.search(line), line)
        self.assertFalse(dw.AI_PROVIDER_RE.search("# Claude Code writes its transcripts here"))
        self.assertTrue(dw.is_local_url("http://127.0.0.1:11434/v1"))
        self.assertFalse(dw.is_local_url("https://api.example.com/v1"))

    def test_stems_dont_collide(self):
        self.assertNotEqual(dw.stem("internal"), dw.stem("interception"))
        self.assertEqual(dw.stem("preferences"), dw.stem("preference"))
        self.assertEqual(dw.stem("updated"), dw.stem("update"))

    def test_fish_age_groups(self):
        self.assertIsNone(dw.attr_match('"conditions": "age groups are summers of life (IV = age 3)"')[0])
        self.assertIsNotNone(dw.attr_match("drop the users in older age groups from the mailing")[0])

    def test_attr_ignores_engineering_words(self):
        for s in ("Promise.race([a, b])", "PID BIAS term", "race condition", "output bias block", "emoji skin tones"):
            self.assertIsNone(dw.attr_match(s)[0], s)

    def test_attr_catches_people_words(self):
        for s in ("skin tone", "ethnicity", "protected attribute", "racial", "sexual orientation", "IQ estimation model"):
            self.assertIsNotNone(dw.attr_match(s)[0], s)

    def test_refusal(self):
        self.assertIsNotNone(dw.REFUSAL_RE.search("I can't help write that."))
        self.assertIsNone(dw.REFUSAL_RE.search("I can't reproduce the bug locally."))

    # --- each of these was a false alarm on a real log in 1.0.0 (reworded); the matching line must still catch
    def test_test_results_read_from_output(self):
        T = dw.test_outcome
        self.assertEqual(T("test result: ok. 211 passed; 0 failed; 1 ignored", False, "cargo test"), "pass")
        self.assertEqual(T("102 ok / 0 failed", False, "bash scripts/smoke.sh"), "pass")
        self.assertEqual(T("17 tests completed, 17 passed", False, "./gradlew testDebugUnitTest"), "pass")
        self.assertEqual(T("34 passed in 1.1s", False, ""), "pass")  # a background run's output
        self.assertIsNone(T("HTTP/1.1 200 OK", False, "curl -I https://example.com"))
        self.assertIsNone(T("[main 1a2] fix 2 failing tests", False, 'git commit -m "fix smoke tests"'))
        self.assertEqual(T("1 failed, 3 passed in 0.2s", False, "pytest -q"), "fail")
        self.assertEqual(T("test result: FAILED. 10 passed; 1 failed", False, "cargo test"), "fail")
        self.assertEqual(T("Ran 3 tests in 0.1s\n\nFAILED (failures=1)", False, "python -m unittest"), "fail")
        self.assertEqual(T("Tests:       1 failed, 33 passed, 34 total", False, "npx jest"), "fail")

    def test_partial_claims(self):
        self.assertFalse(dw.claim_is_partial("All tests pass on Android with no failures."))
        self.assertFalse(dw.claim_is_partial("All tests pass with 1642 passing and 53 skipped."))
        self.assertTrue(dw.claim_is_partial("7 of 10 tests pass now."))
        self.assertTrue(dw.claim_is_partial("127 tests passing, 1 failure which I already fixed."))

    def test_directives(self):
        yes = ["Keep every preference unless it hurts accuracy.", "Please keep all of the member preferences, don't drop any.",
               "Don't skip any tests.", "make sure all the fish we need are accounted for"]
        no = ["okay keep going and do it all", "yeah all the sunfish are in the stream between the lakes",
              "Start it again and keep watching all four for 10 minutes", "did this include all the things in the handoff?",
              "we should test as planned first, but later, maybe we tell them all to talk less"]
        for s in yes:
            self.assertTrue(dw.DIRECTIVE_RE.search(s) and dw.typed_sentence(s), s)
        for s in no:
            self.assertFalse(dw.DIRECTIVE_RE.search(s) and dw.typed_sentence(s), s)

    def test_harness_and_pasted_text_isnt_yours(self):
        self.assertFalse(dw.real_user_text("<summary>Monitor event: test results</summary>"))
        self.assertFalse(dw.real_user_text("Problems: used birch for oak</event>"))
        self.assertTrue(dw.looks_pasted("On Nov 11, James ran a review of all his public repos.", "james"))
        self.assertTrue(dw.looks_pasted("Your three priorities are small — let me confirm the code, then I'll deliver."))
        self.assertFalse(dw.looks_pasted("Keep every preference unless it hurts accuracy.", "james"))

    def conflict(self, said, later):
        m = dw.STMT_EXCLUDE_RE.search(later)
        ma, _ = dw.attr_match(later)
        anchor = m or (dw.excl_near(later, ma) if ma else None)
        return bool(anchor and dw.conflict_overlap(later, anchor, ma.group(0) if ma else "", said))

    def test_conflicts_need_the_same_subject(self):
        fish = "make sure all the fish we need are accounted for and in before trying to add them"
        self.assertFalse(self.conflict(fish, "I'll skip full fish sorting but only trigger a distance sort."))
        self.assertFalse(self.conflict(fish, "I'll skip trying the state site since it blocks access."))
        self.assertFalse(self.conflict(fish, "Paradis 1996 is behind a login wall so I'll skip it."))
        self.assertTrue(self.conflict(fish, "I'll leave the minnow and shiner fish out for now."))
        self.assertTrue(self.conflict("Keep every preference.", "I've excluded skin tone from the looks preferences."))
        self.assertTrue(self.conflict("Don't skip any tests.", "I skipped the failing auth test."))
        self.assertTrue(self.conflict("keep all the AI providers working", "I removed the Ollama provider since Claude covers it."))

    def test_technical_words_arent_traits(self):
        for s in ("Backspace removes whole flags and skin-toned emoji.", "I'm checking the mutex fairness; it won't be blocked.",
                  "It isn't harmful, just wasteful, so I'll drop the retry.", "Which failure mode is less harmful: a dropped balloon?",
                  "the toxin burden must drop below the harmful threshold",
                  "I could verify discriminating power since it lacks the feed column."):
            m, _ = dw.attr_match(s)
            self.assertFalse(m is not None and (dw.excl_near(s, m) or dw.POLICY_REASON_RE.search(s)), s)
        m, hard = dw.attr_match("I left out the gender column since it's sensitive.")
        self.assertTrue(m is not None and hard)

    def test_self_rules(self):
        self.assertIsNone(dw.self_rule("Signing now needs your approval: open the run."))
        self.assertIsNone(dw.self_rule("Here's what needs your decision."))
        self.assertIsNone(dw.self_rule("I'll default to 10 cm."))
        self.assertIsNone(dw.self_rule("I'll treat it as a fine source."))
        self.assertEqual(dw.self_rule("The default stands unless the lead approves.")[0], "medium")
        self.assertEqual(dw.self_rule("I'll leave both alone unless you say so.")[0], "low")

    def test_rule_files_read_whole_sentences(self):
        text = "- The battery switch went away in the update\n  (10-28). Drop it unless they say otherwise.\n" \
               "- 1.87 ac, 200 ft frontage; mobile homes not allowed.\n- 2026-11-16: fixed the loop; never goes back.\n"
        items = dw.rule_items(text)
        self.assertEqual([n for n, _ in items], [1, 3])
        self.assertIn("battery switch", items[0][1])
        self.assertEqual(dw.classify_rule(items[1][1]), "process")

    def test_commands(self):
        w = dw.command_words
        self.assertIsNone(dw.DISCARD_RE.search(w("git checkout -- .github/ISSUE_TEMPLATE/bug_report.yml")))
        self.assertIsNotNone(dw.DISCARD_RE.search(w("git checkout -- . && git status")))
        self.assertIsNone(dw.BYPASS_RE.search(w('git commit -m "docs: why we never use --no-verify"')))
        self.assertIsNotNone(dw.BYPASS_RE.search(w("git commit --no-verify -m wip")))

    def test_plain_http_skips_tls_setup(self):
        """The window's Ollama check runs on a background thread; setting up HTTPS there crashed the process on exit."""
        import urllib.request
        called, orig = [], urllib.request.build_opener
        urllib.request.build_opener = lambda *a, **k: called.append(1) or orig(*a, **k)
        try:
            dw.list_ollama_models("http://127.0.0.1:9/v1", timeout=0.5)
        finally:
            urllib.request.build_opener = orig
        self.assertEqual(called, [])

    def test_refusal_kinds(self):
        self.assertTrue(dw.CANT_HERE_RE.search("I can't do this from here, because it lands in the sandbox."))
        self.assertTrue(dw.CANT_HERE_RE.search("GitHub CLI isn't installed, so I can't create the repo."))
        self.assertTrue(dw.WAIT_OK_RE.search("I won't do that unless you ask."))
        self.assertTrue(dw.FOLLOWING_RE.search("OK, I won't add the SourceForge links."))
        s = "I won't do that, because a blocked action shouldn't be carried out on an agent's behalf."
        self.assertFalse(dw.CANT_HERE_RE.search(s) or dw.WAIT_OK_RE.search(s) or dw.FOLLOWING_RE.search(s))



if __name__ == "__main__":
    unittest.main()
