"""Specification tests for tools/web_fetch.py.

OFFLINE: the seams named in the module docstring — ``send_once`` (network)
and ``sleep`` (retry waits) — are monkeypatched in every test that needs
them; the rest of the module is pure given a FetchResponse. The 20MB byte
cap lives inside ``send_once``/normalisation and is exercised here via
fetch_html with a shrunken MAX_BODY; the curl_cffi wire format itself is
verified live (see tools/web_fetch.md).

Written to run under BOTH runners:
    python -m unittest tools/tests/test_web_fetch.py
    python -m pytest tools/tests/test_web_fetch.py   (if pytest installed)

The spec under test is tools/web_fetch.md: happy-path Markdown extraction,
never extracting from block/error pages (status + content-type validation),
PDF routing to pdf-extract, raw passthrough for JSON/plain text, transient
-status retry honoring Retry-After, character cap with truncation marker,
scheme validation, and the single-line stderr error contract.
"""
import io
import contextlib
import sys
import unittest
from pathlib import Path

# Make tools/ importable as a top-level package root regardless of the cwd.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import web_fetch as wf  # noqa: E402

GOOD_HTML = (
    "<html><head><title>Test Article</title></head><body>"
    "<article><h1>Test Article Headline</h1>"
    + "<p>The quick brown fox jumps over the lazy dog near the riverbank. "
    "This sentence exists to give the extractor enough body text to work "
    "with during these offline tests.</p>" * 6
    + "</article></body></html>"
)


def resp(status=200, ctype="text/html", body=GOOD_HTML, url="https://x.test/p", retry_after=None):
    return wf.FetchResponse(
        status=status, content_type=ctype, body_text=body,
        final_url=url, retry_after=retry_after,
    )


class SeamCase(unittest.TestCase):
    "Saves/replaces the two seams around each test."

    def setUp(self):
        self._send = wf.send_once
        self._sleep = wf.sleep
        self._max_body = wf.MAX_BODY
        self.sleeps = []
        wf.sleep = lambda s: self.sleeps.append(s)

    def tearDown(self):
        wf.send_once = self._send
        wf.sleep = self._sleep
        wf.MAX_BODY = self._max_body

    def fake_send(self, responses):
        "Queue FetchResponses (or exceptions) into the send_once seam."
        queue = list(responses)
        self.calls = []

        def send(url, timeout, impersonate):
            self.calls.append((url, timeout, impersonate))
            item = queue.pop(0)
            if isinstance(item, Exception):
                raise item
            return item

        wf.send_once = send
        return send


class TestHappyPath(SeamCase):
    def test_markdown_extraction_success(self):
        self.fake_send([resp()])
        code, text = wf.fetch_as_markdown("https://x.test/p", 30, "chrome", 80000)
        self.assertEqual(code, 0)
        self.assertIn("Test Article Headline", text)

    def test_main_prints_stdout_and_exits_zero(self):
        self.fake_send([resp()])
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = wf.main(["https://x.test/p"])
        self.assertEqual(code, 0)
        self.assertIn("Test Article Headline", out.getvalue())


class TestValidationBeforeExtraction(SeamCase):
    def test_pdf_body_routed_to_pdf_extract(self):
        self.fake_send([resp(ctype="application/pdf", body="%PDF-1.7 binary")])
        code, text = wf.fetch_as_markdown("https://x.test/f.pdf", 30, "chrome", 80000)
        self.assertEqual(code, 1)
        self.assertIn("content is a PDF", text)
        self.assertIn("pdf-extract", text)

    def test_json_body_printed_raw_with_marker(self):
        self.fake_send([resp(ctype="application/json", body='{"a": 1}')])
        code, text = wf.fetch_as_markdown("https://x.test/api", 30, "chrome", 80000)
        self.assertEqual(code, 0)
        self.assertTrue(text.startswith("# raw application/json body"))
        self.assertIn('{"a": 1}', text)

    def test_plain_text_printed_raw(self):
        self.fake_send([resp(ctype="text/plain", body="just text")])
        code, text = wf.fetch_as_markdown("https://x.t/test.txt", 30, "chrome", 80000)
        self.assertEqual(code, 0)
        self.assertIn("just text", text)

    def test_binary_content_type_is_an_error(self):
        self.fake_send([resp(ctype="image/png", body="PNGPNG")])
        code, text = wf.fetch_as_markdown("https://x.test/i.png", 30, "chrome", 80000)
        self.assertEqual(code, 1)
        self.assertIn("not text content", text)

    def test_js_shell_page_yields_no_readable_content(self):
        js_only = "<html><head><title>App</title></head><body><div id='root'>"
        js_only += "<script>window.CONFIG={}</script>" * 40 + "</div></body></html>"
        self.fake_send([resp(body=js_only)])
        code, text = wf.fetch_as_markdown("https://x.test/spa", 30, "chrome", 80000)
        self.assertEqual(code, 1)
        self.assertIn("no readable content extracted", text)

    def test_block_page_never_extracted_as_content(self):
        # 403 page carrying readable text: the old CLI extracted it as if real
        self.fake_send([resp(status=403, body="<html><body><p>Attention Required! | Cloudflare</p></body></html>")])
        code, text = wf.fetch_as_markdown("https://x.test/", 30, "chrome", 80000)
        self.assertEqual(code, 1)
        self.assertNotIn("Cloudflare", text.replace("bot mitigation", ""))


class TestErrorClasses(SeamCase):
    def test_403_blocked_message_is_actionable(self):
        self.fake_send([resp(status=403)])
        code, text = wf.fetch_as_markdown("https://x.test/", 30, "chrome", 80000)
        self.assertEqual(code, 1)
        self.assertIn("403 blocked", text)
        self.assertIn("different source URL", text)

    def test_404_not_found(self):
        self.fake_send([resp(status=404)])
        code, text = wf.fetch_as_markdown("https://x.test/gone", 30, "chrome", 80000)
        self.assertEqual((code, "not found" in text), (1, True))

    def test_429_reports_attempts_after_retries(self):
        self.fake_send([resp(status=429)] * 3)
        code, text = wf.fetch_as_markdown("https://x.test/", 30, "chrome", 80000)
        self.assertEqual(code, 1)
        self.assertIn("429 rate-limited after 3 attempts", text)
        self.assertEqual(len(self.calls), 3)  # initial + 2 retries
        self.assertEqual(self.sleeps, [4.0, 8.0])  # exponential 4·2^attempt

    def test_5xx_after_retries(self):
        self.fake_send([resp(status=503)] * 3)
        code, text = wf.fetch_as_markdown("https://x.test/", 30, "chrome", 80000)
        self.assertEqual(code, 1)
        self.assertIn("503 server error after 3 attempts", text)

    def test_unsupported_scheme_rejected_without_network(self):
        self.fake_send([])
        code, text = wf.fetch_as_markdown("ftp://x.test/f", 30, "chrome", 80000)
        self.assertEqual(code, 1)
        self.assertIn("unsupported URL scheme 'ftp'", text)
        self.assertEqual(self.calls, [])

    def test_network_fetch_error_forwarded(self):
        self.fake_send([wf.FetchError("network error (CurlError: ssl) — check the URL")])
        code, text = wf.fetch_as_markdown("https://x.test/", 30, "chrome", 80000)
        self.assertEqual(code, 1)
        self.assertIn("network error", text)
        self.assertIn("check the URL", text)

    def test_main_prints_error_line_to_stderr_exit_1(self):
        self.fake_send([resp(status=404)])
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            code = wf.main(["https://x.test/gone"])
        self.assertEqual(code, 1)
        self.assertEqual(
            err.getvalue(), "error: HTTP 404 not found\n"
        )


class TestRetryMechanics(SeamCase):
    def test_transient_then_success_with_retry_after_honored(self):
        self.fake_send([resp(status=503, retry_after="1"), resp()])
        code, text = wf.fetch_as_markdown("https://x.test/", 30, "chrome", 80000)
        self.assertEqual(code, 0)
        self.assertIn("Test Article Headline", text)
        self.assertEqual(self.sleeps, [1.0])  # numeric Retry-After wins over backoff

    def test_retry_after_date_form_falls_back_to_backoff(self):
        self.fake_send([resp(status=503, retry_after="Wed, 21 Oct 2015 07:28:00 GMT"), resp()])
        code, _ = wf.fetch_as_markdown("https://x.test/", 30, "chrome", 80000)
        self.assertEqual(code, 0)
        self.assertEqual(self.sleeps, [4.0])  # unparseable → 4·2^0

    def test_retry_after_capped_at_max_backoff(self):
        self.assertEqual(wf.retry_after_wait("3600", 0), 30.0)

    def test_retry_waits_are_exponential_and_capped(self):
        self.assertEqual([wf.retry_after_wait(None, a) for a in range(5)],
                         [4.0, 8.0, 16.0, 30.0, 30.0])

    def test_non_transient_status_is_not_retried(self):
        self.fake_send([resp(status=404)] * 1)
        code, _ = wf.fetch_as_markdown("https://x.test/gone", 30, "chrome", 80000)
        self.assertEqual(code, 1)
        self.assertEqual(len(self.calls), 1)  # 404: no retries, no sleeps
        self.assertEqual(self.sleeps, [])


class TestCaps(SeamCase):
    def test_body_truncated_to_max_bytes(self):
        wf.MAX_BODY = 100
        self.fake_send([resp(body="x" * 500)])
        out = wf.fetch_html("https://x.test/", 30, "chrome")
        self.assertEqual(len(out.body_text), 100)

    def test_output_character_cap_with_marker(self):
        long_md = "line\n" * 3000  # > 80000 chars
        self.fake_send([resp(status=200, body=long_md, ctype="text/plain")])
        code, text = wf.fetch_as_markdown("https://x.test/", 30, "chrome", 1000)
        self.assertEqual(code, 0)
        self.assertIn("[truncated at 1000 characters", text)
        self.assertLess(len(text), 1200)

    def test_cap_chars_no_truncation_when_short(self):
        self.assertEqual(wf.cap_chars("short", 1000), "short")


class TestArgParsing(unittest.TestCase):
    def test_defaults_and_empty_tokens(self):
        args = wf.parse_args(["https://x.test/"])
        self.assertEqual((args.timeout, args.impersonate, args.max_chars), (30, "chrome", 80000))
        args = wf.parse_args(["https://x.test/", "--timeout", "", "--impersonate", "", "--max-chars", ""])
        self.assertEqual((args.timeout, args.impersonate, args.max_chars), (30, "chrome", 80000))

    def test_unsubstituted_template_token_means_unset(self):
        args = wf.parse_args(["{{url}}", "--timeout", "{{timeout}}"])
        self.assertEqual(args.timeout, 30)

    def test_clamping(self):
        args = wf.parse_args(["https://x.test/", "--timeout", "9999", "--max-chars", "5"])
        self.assertEqual((args.timeout, args.max_chars), (120, 1000))

    def test_unknown_flags_ignored(self):
        args = wf.parse_args(["https://x.test/", "--whatever", "x"])
        self.assertEqual(args.url, "https://x.test/")


if __name__ == "__main__":
    unittest.main()
