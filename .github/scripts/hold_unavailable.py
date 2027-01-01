#!/usr/bin/env python3
"""Keeps a link that answers 503 out of lychee's report until it lasts a week.

A 503 says that the server cannot answer now. One response cannot tell an
outage, which is over in hours, from a page that is gone behind a server that
keeps answering 503, so the difference is taken from time: a link is reported
when it still answers 503 in a later run, a week after the first. Every other
failure is reported at once.

Usage: hold_unavailable.py REPORT STATE

REPORT is lychee's Markdown report, rewritten without the links held back.
STATE is a JSON object from each link that answers 503 to when it was first
seen doing so, in UTC. It is read if it exists, and written for the next run; a
link that no longer answers 503 leaves it, and starts again if it comes back.

Prints `report=true` when something is left to report, and `report=false`
otherwise, for $GITHUB_OUTPUT.
"""

import json
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

# A failed link in lychee's Markdown: `* [503] <https://...> (at 1:2) | ...`.
# The brackets hold a status code, or a word such as ERROR or TIMEOUT.
ENTRY = re.compile(r"^\* \[([^\]]+)\] <([^>]*)>")

# A week, less a day: the scheduler starts a weekly run hours early or late.
# Longer than a day or two so that a run started by hand soon after another
# does not count as the second week.
LASTING = timedelta(days=6)


def review(report, seen, now):
    """The report without the links held back, the new state, and whether
    anything is left to report."""
    state = {}
    held = []
    kept = []
    failures = 0
    for line in report.split("\n"):
        entry = ENTRY.match(line)
        if entry is None:
            kept.append(line)
            continue
        status, url = entry.groups()
        if status == "503":
            state[url] = seen.get(url, now.isoformat())
            if now - datetime.fromisoformat(state[url]) < LASTING:
                if url not in held:
                    held.append(url)
                continue
        failures += 1
        kept.append(line)
    text = without_empty_headings("\n".join(kept))
    if held:
        # The summary's counts are lychee's and include these.
        text += "\n## Not reported yet\n\n"
        text += "These answered 503 and are reported if they still do next week.\n\n"
        text += "".join("* <%s>\n" % url for url in held)
    return text, state, failures > 0


def without_empty_headings(text):
    """Drops a `### Errors in FILE` whose every link was held back, and then a
    `## Errors per input` with no file left under it."""
    text = re.sub(r"^### [^\n]*\n\s*(?=^#|^\[|\Z)", "", text, flags=re.MULTILINE)
    return re.sub(
        r"^## \w+ per input\n\s*(?=^## |^\[|\Z)", "", text, flags=re.MULTILINE
    )


def main():
    report, state = Path(sys.argv[1]), Path(sys.argv[2])
    seen = json.loads(state.read_text(encoding="utf-8")) if state.exists() else {}
    text, seen, left = review(
        report.read_text(encoding="utf-8"), seen, datetime.now(timezone.utc)
    )
    report.write_text(text, encoding="utf-8")
    state.write_text(json.dumps(seen, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print("report=%s" % ("true" if left else "false"))


if __name__ == "__main__":
    main()
