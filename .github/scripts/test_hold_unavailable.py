#!/usr/bin/env python3
"""Tests for hold_unavailable.py."""

import contextlib
import io
import json
import os
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from hold_unavailable import REPORT, STATE, main, review  # noqa: E402

NOW = datetime(2026, 12, 28, 10, 57, tzinfo=timezone.utc)
DOWN = "https://doi.org/10.1007/978-3-540-30144-8_34"
GONE = "https://example.com/gone"


def line(status, url):
    return "* [%s] <%s> (at 66:199) | Rejected status code: %s" % (status, url, status)


def report(**files):
    text = "# Summary\n\n| Status | Count |\n|---|---|\n| Errors | 2 |\n"
    text += "\n## Errors per input\n"
    for name, lines in files.items():
        text += "\n### Errors in %s.md\n\n%s\n" % (name, "\n".join(lines))
    return text + "\n\n[Full Github Actions output](https://example.com/run)\n"


def ago(**time):
    return (NOW - timedelta(**time)).isoformat()


class HoldUnavailable(unittest.TestCase):
    def test_a_first_503_is_held_and_remembered(self):
        text, state, left = review(report(a=[line(503, DOWN)]), {}, NOW)
        self.assertFalse(left)
        self.assertEqual(state, {DOWN: NOW.isoformat()})
        self.assertNotIn("Errors in a.md", text)
        self.assertNotIn("Errors per input", text)
        self.assertIn("[Full Github Actions output]", text)

    def test_a_503_a_week_later_is_reported(self):
        # Two weekly runs can start well under seven days apart.
        first = ago(days=6, hours=15)
        text, state, left = review(report(a=[line(503, DOWN)]), {DOWN: first}, NOW)
        self.assertTrue(left)
        self.assertEqual(state, {DOWN: first})
        self.assertIn(line(503, DOWN), text)

    def test_a_run_by_hand_soon_after_is_not_a_second_week(self):
        first = ago(hours=3)
        _, state, left = review(report(a=[line(503, DOWN)]), {DOWN: first}, NOW)
        self.assertFalse(left)
        self.assertEqual(state, {DOWN: first})

    def test_a_link_that_answers_again_is_forgotten(self):
        _, state, left = review("# Summary\n", {DOWN: ago(days=7)}, NOW)
        self.assertFalse(left)
        self.assertEqual(state, {})

    def test_every_other_failure_is_reported_at_once(self):
        for status in (403, 404, 410, 500, "ERROR", "TIMEOUT"):
            text, state, left = review(report(a=[line(status, GONE)]), {}, NOW)
            self.assertTrue(left, status)
            self.assertEqual(state, {}, status)
            self.assertIn(line(status, GONE), text)

    def test_a_held_link_leaves_the_others_in_the_report(self):
        text, _, left = review(
            report(a=[line(503, DOWN)], b=[line(503, DOWN), line(404, GONE)]), {}, NOW
        )
        self.assertTrue(left)
        self.assertNotIn("Errors in a.md", text)
        self.assertIn("Errors in b.md\n\n" + line(404, GONE), text)
        self.assertNotIn(line(503, DOWN), text)
        self.assertEqual(text.count("* <%s>" % DOWN), 1)

    def test_the_files_are_rewritten_and_the_result_printed(self):
        before = os.getcwd()
        self.addCleanup(os.chdir, before)
        with tempfile.TemporaryDirectory() as directory:
            os.chdir(directory)
            REPORT.parent.mkdir()
            for _ in range(2):
                REPORT.write_text(report(a=[line(503, DOWN)]), encoding="utf-8")
                printed = io.StringIO()
                with contextlib.redirect_stdout(printed):
                    main()
                self.assertEqual(printed.getvalue(), "report=false\n")
                self.assertEqual(list(json.loads(STATE.read_text())), [DOWN])
            self.assertNotIn(line(503, DOWN), REPORT.read_text(encoding="utf-8"))
            os.chdir(before)


if __name__ == "__main__":
    unittest.main()
