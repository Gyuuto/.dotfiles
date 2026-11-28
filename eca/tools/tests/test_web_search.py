"""Specification tests for tools/web_search.py.

OFFLINE: the seams named in the module docstring — ``search_once`` (network)
and ``sleep`` (backoff waits) — are monkeypatched; the ddgs module itself is
swapped into ``sys.modules`` for the one test that exercises the real
``search_once`` routing.

Written to run under BOTH runners:
    python -m unittest tools/tests/test_web_search.py
    python -m pytest tools/tests/test_web_search.py   (if pytest installed)

The spec under test is tools/web_search.md: first-try success prints the
result JSON to stdout (exit 0, no sleeps); failures retry on the backoff
schedule with no pointless sleep after the last attempt; the final failure
emits a single-line JSON {error, hint} on stderr (exit 1); an empty final
result list is still success; news mode routes to DDGS().news; argument
clamping and empty/unsubstituted-token tolerance.
"""
import contextlib
import io
import json
import sys
import types
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import web_search as ws  # noqa: E402


class SeamCase(unittest.TestCase):
    def setUp(self):
        self._search = ws.search_once
        self._sleep = ws.sleep
        self.sleeps = []
        ws.sleep = lambda s: self.sleeps.append(s)

    def tearDown(self):
        ws.search_once = self._search
        ws.sleep = self._sleep

    def fake_search(self, outcomes):
        "Queue results or exceptions into the search_once seam."
        queue = list(outcomes)
        self.search_calls = []

        def search(query, mode, max_results, timeout, region=None):
            self.search_calls.append(mode)
            item = queue.pop(0)
            if isinstance(item, Exception):
                raise item
            return item

        ws.search_once = search


class TestRetryLoop(SeamCase):
    RESULTS = [{"title": "t", "href": "https://a.test", "body": "b"}]

    def test_first_try_success_no_sleeps(self):
        self.fake_search([self.RESULTS])
        code, payload = ws.run_search("q", "text", 5, 15, 4, ws.DEFAULT_BACKOFF)
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(payload), self.RESULTS)
        self.assertEqual(self.sleeps, [])

    def test_fail_fail_success_sleeps_schedule_prefix(self):
        boom = RuntimeError("DDGSException: No results found.")
        self.fake_search([boom, boom, self.RESULTS])
        code, payload = ws.run_search("q", "text", 5, 15, 4, ws.DEFAULT_BACKOFF)
        self.assertEqual(code, 0)
        self.assertEqual(self.sleeps, [2.0, 5.0])

    def test_all_fail_error_json_with_hint_and_no_trailing_sleep(self):
        boom = RuntimeError("No results found.")
        self.fake_search([boom] * 4)
        code, payload = ws.run_search("q", "text", 5, 15, 4, ws.DEFAULT_BACKOFF)
        self.assertEqual(code, 1)
        obj = json.loads(payload)
        self.assertIn("RuntimeError", obj["error"])
        self.assertEqual(obj["hint"], ws.RATE_LIMIT_HINT)
        self.assertEqual(self.sleeps, [2.0, 5.0, 10.0])  # 3 waits, none after last

    def test_backoff_shorter_than_retries_repeats_last_value(self):
        boom = RuntimeError("x")
        self.fake_search([boom] * 6)
        code, _ = ws.run_search("q", "text", 5, 15, 6, [1.0, 2.0])
        self.assertEqual(code, 1)
        self.assertEqual(self.sleeps, [1.0, 2.0, 2.0, 2.0, 2.0])

    def test_empty_final_result_is_success_after_retries(self):
        self.fake_search([[], []])
        code, payload = ws.run_search("q", "text", 5, 15, 2, ws.DEFAULT_BACKOFF)
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(payload), [])
        self.assertEqual(self.sleeps, [2.0])  # empty first attempt retried once

    def test_japanese_results_not_ascii_escaped(self):
        results = [{"title": "日本の半導体", "href": "https://a.test", "body": "本文"}]
        self.fake_search([results])
        code, payload = ws.run_search("日本の 半導体", "text", 5, 15, 4, ws.DEFAULT_BACKOFF)
        self.assertEqual(code, 0)
        self.assertIn("日本の半導体", payload)  # ensure_ascii=False

    def test_region_forwarded_to_seam(self):
        seen = {}
        def search(query, mode, max_results, timeout, region=None):
            seen["region"] = region
            return [{"t": 1}]
        ws.search_once = search
        ws.run_search("q", "text", 5, 15, 1, [1.0], region="ja-jp")
        self.assertEqual(seen["region"], "ja-jp")


class TestSearchOnceRouting(unittest.TestCase):
    "Exercise the real search_once with a fake ddgs module."

    def setUp(self):
        self._mod = sys.modules.get("ddgs")
        calls = {"text": [], "news": []}
        self.calls = calls

        class FakeDDGS:
            def __init__(self, timeout=None):
                self.timeout = timeout

            def text(self, query, **kwargs):
                calls["text"].append((query, kwargs))
                return [{"kind": "text"}]

            def news(self, query, **kwargs):
                calls["news"].append((query, kwargs))
                return [{"kind": "news"}]

        mod = types.ModuleType("ddgs")
        mod.DDGS = FakeDDGS
        sys.modules["ddgs"] = mod

    def tearDown(self):
        if self._mod is not None:
            sys.modules["ddgs"] = self._mod
        else:
            sys.modules.pop("ddgs", None)

    def test_text_mode(self):
        out = ws.search_once("q", "text", 5, 15)
        self.assertEqual(out, [{"kind": "text"}])
        self.assertEqual(self.calls["news"], [])

    def test_news_mode(self):
        out = ws.search_once("q", "news", 5, 15)
        self.assertEqual(out, [{"kind": "news"}])
        self.assertEqual(self.calls["text"], [])

    def test_region_kwarg_passed_through(self):
        ws.search_once("q", "text", 7, 11, region="ja-jp")
        self.assertEqual(self.calls["text"], [("q", {"max_results": 7, "region": "ja-jp"})])


class TestMainContract(SeamCase):
    def test_success_main_prints_json_stdout_exit_0(self):
        self.fake_search([[{"title": "t"}]])
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = ws.main(["q"])
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out.getvalue().strip()), [{"title": "t"}])

    def test_failure_main_prints_one_json_line_to_stderr_exit_1(self):
        boom = RuntimeError("No results found.")
        self.fake_search([boom, boom, boom, boom])
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            code = ws.main(["q"])
        self.assertEqual(code, 1)
        self.assertEqual(err.getvalue().count("\n"), 1)  # exactly one line
        obj = json.loads(err.getvalue())
        self.assertIn("hint", obj)


class TestArgParsing(unittest.TestCase):
    def test_defaults(self):
        args = ws.parse_args(["query"])
        self.assertEqual(
            (args.mode, args.max_results, args.retries, args.timeout, args.region),
            ("text", 5, 4, 15, None),
        )

    def test_empty_and_unsubstituted_tokens_mean_unset(self):
        args = ws.parse_args(["{{query}}", "--mode", "", "--max-results", "{{max_results}}"])
        self.assertEqual((args.mode, args.max_results), ("text", 5))

    def test_mode_validation(self):
        args = ws.parse_args(["q", "--mode", "image"])
        self.assertEqual(args.mode, "text")
        args = ws.parse_args(["q", "--mode", "news"])
        self.assertEqual(args.mode, "news")

    def test_clamping_and_backoff_parsing(self):
        args = ws.parse_args(["q", "--max-results", "99", "--retries", "0", "--backoff", "1,2,,3"])
        self.assertEqual((args.max_results, args.retries), (20, 1))
        self.assertEqual(args.backoff, [1.0, 2.0, 3.0])

    def test_unknown_flags_ignored(self):
        args = ws.parse_args(["q", "--whatever", "x"])
        self.assertEqual(args.query, "q")


if __name__ == "__main__":
    unittest.main()
