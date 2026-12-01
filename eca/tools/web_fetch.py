"""Fetch a URL and print its main content as Markdown.

Spec: tools/web_fetch.md. Downloads with curl_cffi Chrome TLS/JA3
impersonation (which passes fingerprint-based bot blocks that plain urllib3 /
curl clients hit), validates status + content-type, then extracts main
content with trafilatura (markdown). One-line actionable errors on stderr,
exit 1; Markdown on stdout, exit 0.

Network seam for tests: send_once(). Clock seam: sleep().
"""

from __future__ import annotations

import argparse
import re
import sys
import time
from dataclasses import dataclass

# statuses retried like trafilatura does (its FORCE_STATUS set), incl. 429
TRANSIENT_STATUSES = frozenset(
    {429, 500, 502, 503, 504, 509, 520, 521, 522, 523, 524, 598}
)
MAX_STATUS_RETRIES = 2  # extra attempts on transient statuses
MAX_BACKOFF = 30  # cap for retry sleeps, seconds
MAX_BODY = 20_000_000  # decompressed body cap, bytes (trafilatura's bound)
DEFAULT_MAX_CHARS = 80_000  # markdown characters printed
HTML_TYPES = ("text/html", "application/xhtml+xml", "text/xml", "application/xml")

try:
    from curl_cffi import CurlFollow
    from curl_cffi import requests as cffi_requests

    HAS_CURL_CFFI = True
except ImportError:  # degrade to trafilatura's own (urllib3) downloader
    HAS_CURL_CFFI = False


@dataclass
class FetchResponse:
    "Normalized download result: what classify() and extraction need."

    status: int
    content_type: str  # media type only, parameters stripped
    body_text: str  # decoded body, already capped to MAX_BODY bytes
    final_url: str
    retry_after: str | None = None


class FetchError(Exception):
    "One-line actionable error for the tool contract."


def sleep(seconds: float) -> None:  # clock seam
    time.sleep(seconds)


def send_once(url: str, timeout: int, impersonate: str) -> FetchResponse:
    "Single HTTP exchange (network seam; the retry loop lives in fetch_html)."
    if not HAS_CURL_CFFI:
        return _send_once_trafilatura(url, timeout)
    with cffi_requests.Session(
        impersonate=impersonate,
        timeout=timeout,
        allow_redirects=CurlFollow.SAFE,
    ) as session:
        try:
            resp = session.get(url)
        except Exception as err:  # curl_cffi raises many transport error types
            name = type(err).__name__
            text = str(err)
            if "redirect" in name.lower() or "redirect" in text.lower():
                raise FetchError(f"too many redirects for URL {url}") from err
            if "timeout" in name.lower() or "timeout" in text.lower():
                raise FetchError(
                    f"timed out after {timeout}s — page may be slow or dead"
                ) from err
            raise FetchError(
                f"network error ({name}: {text[:200]}) — check the URL"
            ) from err
    body = resp.content[:MAX_BODY]
    encoding = getattr(resp, "encoding", None) or "utf-8"
    ctype = (resp.headers.get("content-type") or "").split(";")[0].strip().lower()
    return FetchResponse(
        status=resp.status_code,
        content_type=ctype,
        body_text=body.decode(encoding, errors="replace"),
        final_url=str(resp.url),
        retry_after=resp.headers.get("retry-after"),
    )


def _send_once_trafilatura(url: str, timeout: int) -> FetchResponse:
    "Fallback path when curl_cffi is unavailable (documented, rarely used)."
    import trafilatura

    html = trafilatura.fetch_url(url)
    if html is None:
        raise FetchError(
            f"download failed for {url} (curl_cffi missing, trafilatura "
            "urllib3 path also failed: status/redirect/TLS — see stderr log)"
        )
    return FetchResponse(
        status=200,
        content_type="text/html",
        body_text=html[:MAX_BODY],
        final_url=url,
    )


def retry_after_wait(raw: str | None, attempt: int) -> float:
    "Seconds to sleep: numeric Retry-After capped, else exponential backoff."
    if raw:
        try:
            return min(float(raw), float(MAX_BACKOFF))
        except ValueError:
            pass  # HTTP-date form or garbage: fall back to exponential
    return min(float(MAX_BACKOFF), 4.0 * (2 ** attempt))


def fetch_html(url: str, timeout: int, impersonate: str) -> FetchResponse:
    "GET with transient-status retries honoring Retry-After."
    last: FetchResponse | None = None
    for attempt in range(MAX_STATUS_RETRIES + 1):
        resp = send_once(url, timeout, impersonate)
        if len(resp.body_text) > MAX_BODY:  # guarantee the cap for any seam
            resp.body_text = resp.body_text[:MAX_BODY]
        last = resp
        if resp.status in TRANSIENT_STATUSES and attempt < MAX_STATUS_RETRIES:
            sleep(retry_after_wait(resp.retry_after, attempt))
            continue
        return resp
    assert last is not None
    return last


def cap_chars(text: str, max_chars: int, kind: str = "page") -> str:
    "Truncate long output with a visible marker line."
    if len(text) <= max_chars:
        return text
    return (
        text[:max_chars]
        + f"\n\n[truncated at {max_chars} characters; the {kind} continues "
        f"beyond this point]"
    )


def error_for_status(status: int, attempts: int, url: str) -> str:
    "Map a final non-200 status to the spec's single-line error classes."
    if status in (401, 403):
        blocked = "blocked — site's bot mitigation rejects even Chrome impersonation (JS challenge or allow-list); do not retry, try a different source URL"
        prefix = "HTTP" if HAS_CURL_CFFI else "HTTP (trafilatura fallback path)"
        return f"{prefix} {status} {blocked}"
    if status == 404:
        return f"HTTP {status} not found"
    if status == 410:
        return f"HTTP {status} gone"
    if status == 429:
        return (
            f"HTTP {status} rate-limited after {attempts} attempts — wait 60s "
            f"before re-fetching this host"
        )
    if status in TRANSIENT_STATUSES:
        return f"HTTP {status} server error after {attempts} attempts"
    return f"HTTP {status} for {url}"


def classify(resp: FetchResponse, max_chars: int, attempts: int) -> tuple[int, str]:
    """Validate the response and build the tool output.

    Returns (exit_code, text); text is Markdown/raw body on success or the
    error sentence (without the 'error: ' prefix) on failure. Pure given a
    FetchResponse — no network here.
    """
    transient_total = MAX_STATUS_RETRIES + 1
    if resp.status != 200:
        return 1, error_for_status(resp.status, transient_total, resp.final_url)

    ctype = resp.content_type
    if "pdf" in ctype:
        return 1, (
            f"content is a PDF ({len(resp.body_text)} bytes) — use the "
            f"pdf-extract tool on this URL"
        )
    if not ctype or ctype in HTML_TYPES:
        html = resp.body_text
        if not re.search(r"<[a-zA-Z]", html):
            return 1, (
                f"no readable content extracted from {resp.final_url} "
                "(JS-rendered page or empty body)"
            )
        import trafilatura

        markdown = trafilatura.extract(
            html,
            url=resp.final_url,
            output_format="markdown",
            favor_recall=True,
            include_comments=False,
            include_tables=True,
        )
        if not markdown or not markdown.strip():
            return 1, (
                f"no readable content extracted from {resp.final_url} "
                "(JS-rendered page or empty body)"
            )
        return 0, cap_chars(markdown, max_chars, kind="page")
    if ctype.startswith("text/") or "json" in ctype or "javascript" in ctype:
        return 0, cap_chars(
            f"# raw {ctype} body\n\n{resp.body_text}", max_chars, kind="body"
        )
    # images, binary streams, ...
    return 1, f"content-type '{ctype or 'unknown'}' is not text content"


def fetch_as_markdown(
    url: str, timeout: int, impersonate: str, max_chars: int
) -> tuple[int, str]:
    "Whole pipeline for one URL; returns (exit_code, stdout_text_or_error)."
    scheme = url.split(":", 1)[0].lower() if ":" in url else ""
    if scheme not in ("http", "https"):
        return 1, f"unsupported URL scheme '{scheme}' — only http(s) is supported"
    try:
        resp = fetch_html(url, timeout, impersonate)
    except FetchError as err:
        return 1, str(err)
    return classify(resp, max_chars, attempts=MAX_STATUS_RETRIES + 1)


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Fetch a URL and print main content as Markdown."
    )
    parser.add_argument("url", help="absolute http(s) URL")
    parser.add_argument("--timeout", default="")
    parser.add_argument("--impersonate", default="")
    parser.add_argument("--max-chars", default="")
    args, _unknown = parser.parse_known_args(argv)  # unknown flags ignored

    def clean(value: str, default: str) -> str:
        # empty strings and unsubstituted mustache tokens mean unset
        if not value.strip() or value.strip().startswith("{{"):
            return default
        return value.strip()

    timeout = int(clean(args.timeout, "30"))
    max_chars = int(clean(args.max_chars, str(DEFAULT_MAX_CHARS)))
    return argparse.Namespace(
        url=args.url.strip().strip('"'),
        timeout=max(1, min(120, timeout)),
        impersonate=clean(args.impersonate, "chrome"),
        max_chars=max(1000, min(500_000, max_chars)),
    )


def main(argv: list[str] | None = None) -> int:
    args = parse_args(sys.argv[1:] if argv is None else argv)
    code, text = fetch_as_markdown(
        args.url, args.timeout, args.impersonate, args.max_chars
    )
    if code == 0:
        print(text)
    else:
        print(f"error: {text}", file=sys.stderr)
    return code


if __name__ == "__main__":
    sys.exit(main())
