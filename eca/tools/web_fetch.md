# `web_fetch.py` — fetch a URL and print its main content as Markdown (module spec)

File: `tools/web_fetch.py`. Registered in `config.json` as the custom tool
`web-fetch`. Tests: `tools/tests/test_web_fetch.py` (offline; the network seam
`send_once` and the clock seam `sleep` are monkeypatched).

## Why this module exists (measured rationale)

The previous tool called the trafilatura CLI directly
(`trafilatura -u URL -o markdown`). trafilatura 2.3.1 downloads with plain
urllib3 (pycurl is not installed), whose TLS fingerprint (JA3) is a
non-browser fingerprint. Many bot-mitigated sites block on the fingerprint,
not on headers, so no header/UA fix through trafilatura's own config can help:

| stack | medium.com | nytimes.com | bloomberg.co.jp |
|---|---|---|---|
| trafilatura (urllib3, default + browser headers) | 403 | 403 | 403 |
| Schannel curl + browser UA | 200 | 403 | 403 |
| curl_cffi `impersonate="chrome"` | 200 | **200** | **200** |

Probe scripts: `tools/tests/webfetch_probe.sh`, `tools/tests/ab_fetch_compare.py`.
Chrome fingerprint impersonation strictly dominates curl here, so the
downloader is curl_cffi (pinned `curl-cffi==0.17.0`, MIT, bundles
curl-impersonate/curl 8.23.0). trafilatura remains as the **extractor only**
(`trafilatura.extract` is the best-in-class boilerplate removal and already a
dependency). The module also fixes two trafilatura-CLI failure modes: its
`MAX_REDIRECTS=2` (source of opaque `download error:` messages on redirect
chains) and its habit of "extracting" text out of 403 block pages (garbage in
→ garbage out for agents).

## Interface (the ECA tool contract)

```
python3 tools/web_fetch.py "URL" [--timeout "INT"] [--impersonate "STR"] [--max-chars "INT"]
```

`url` is the only required tool parameter; optional parameters may be passed
as empty strings (manual runs can omit them). Unknown `--flags` are ignored.

| Parameter | Meaning | Default / bounds |
|---|---|---|
| `url` | absolute http(s) URL | required; other schemes error |
| `timeout` | seconds for connect+read | 30, clamped to 1..120 |
| `impersonate` | curl_cffi browser target (`chrome`, `firefox`, `safari`, pinned like `chrome124`) | `chrome` (always latest) |
| `max_chars` | max Markdown characters printed | 80000, clamped to 1000..500000; body beyond the cap is truncated with a `[truncated …]` marker line |

## Behavior

1. **Download** (`send_once` seam): `curl_cffi.requests.Session(impersonate=impersonate, timeout=timeout, allow_redirects=CurlFollow.SAFE)` → GET. `CurlFollow.SAFE` refuses redirects to loopback/private/link-local addresses (SSRF protection, equivalent to trafilatura's `SSRF_PROTECTION=on` default).
2. **Transient retry**: statuses `{429, 500, 502, 503, 504, 509, 520-524, 598}` are retried up to 2 more times; the wait is `Retry-After` (seconds form) when present, else exponential `min(30, 4·2^attempt)` seconds, via the `sleep` seam. Redirect chains up to 30 hops are followed (no trafilatura 2-redirect limit).
3. **Body cap**: decompressed body is capped at 20 MB before decoding (same bound trafilatura uses).
4. **Validation before extraction** — never extract from error/block pages:
   - `200` + HTML-ish content-type (`text/html`, `application/xhtml+xml`, `text/xml`, `application/xml`) → `trafilatura.extract(html, url=final_url, output_format="markdown", favor_recall=True, include_comments=False, include_tables=True)`.
   - `200` + `application/pdf` (or `content-type` ends with `pdf`) → error: *"content is a PDF (N bytes) — use the pdf-extract tool on this URL"*.
   - `200` + JSON or plain text → print the raw body (same char cap), because extraction has nothing to remove; note line `# raw <ctype> body` is printed first.
   - `200` + HTML but extraction yields nothing → *"no readable content extracted (JS-rendered page or empty body)"* — the known limitation of a no-JavaScript client.
   - non-200 → error mapped by class (see table).
5. **Output**: Markdown on stdout, exit 0. Errors: exactly one line on stderr, exit 1.

### Error message classes (single-line, actionable for an agent)

| situation | stderr message shape |
|---|---|
| scheme not http/https | `error: unsupported URL scheme '…' — only http(s) is supported` |
| 401 / 403 | `error: HTTP 403 blocked — site's bot mitigation rejects even Chrome impersonation (JS challenge or allow-list); do not retry, try a different source URL` |
| 404 / 410 | `error: HTTP 404 not found` / `410 gone` |
| 429 after retries | `error: HTTP 429 rate-limited after 3 attempts — wait 60s before re-fetching this host` |
| 5xx after retries | `error: HTTP 503 server error after 3 attempts` |
| redirect to private IP | `error: SSRF guard rejected redirect to …` |
| too many redirects | `error: too many redirects for URL …` |
| timeout | `error: timed out after …s — page may be slow or dead` |
| TLS / DNS / connection | `error: network error (TypeName: msg) — check the URL` |
| empty extraction | `error: no readable content extracted from … (JS-rendered page or empty body)` |
| PDF body | `error: content is a PDF (…) — use the pdf-extract tool on this URL` |

## Fallback

If `curl_cffi` cannot be imported (broken environment), the module degrades to
`trafilatura.downloads.fetch_url` (the old urllib3 behavior) so the tool never
hard-fails on the missing library; this path is documented, not tested live.

## Dependencies

`curl-cffi==0.17.0` (new; approved 2026-07 — cp315 win_amd64 wheels exist),
`trafilatura` (already used as extractor; its downloader is bypassed).

## Test seams

- `send_once(url, timeout, impersonate) -> FetchResponse(status, content_type, body_text, final_url, retry_after)` — the only network call; monkeypatched in every test.
- `sleep(seconds)` — retry/backoff waits; captured in tests.
