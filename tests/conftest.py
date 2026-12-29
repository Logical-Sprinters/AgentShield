"""Keep the test suite from rewriting the published metrics file.

`data/corpus/results.json` is tracked, because a fresh clone should be able to serve the
audit pane before it has evaluated anything. Any route that recomputes metrics writes
that file, so running the suite used to leave the working tree dirty — which then looks
like "uncommitted changes" in a submitted zip. Tests write to a temp path instead; the
metrics themselves are unchanged and still asserted against the committed baseline.
"""
import os
import tempfile

os.environ.setdefault(
    "AGENTSHIELD_RESULTS_OUT",
    os.path.join(tempfile.mkdtemp(prefix="agentshield-results-"), "results.json"),
)
