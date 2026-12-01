# Custom Tools Documentation

## Overview

ECA custom tools for web search and content fetching, configured in
`config.json` under the `customTools` key. The web tools are local scripts
under `tools/` (specs: `tools/web_fetch.md`, `tools/web_search.md`), written
in July 2026 after measuring the failure modes of the previous
CLI-one-liner setup; see "Why the rewrite" below.

## Tools

### web-search

Searches the web using DuckDuckGo and returns results as JSON.

- **Command:** `python3 tools/web_search.py "{{query}}"`
- **Script:** `tools/web_search.py` (spec `tools/web_search.md`, tests `tools/tests/test_web_search.py`)
- **Package:** `ddgs` (PyPI)
- **Behavior:** `DDGS().text()` wrapped in a 4-attempt backoff (waits
  2/5/10/20s) because ddgs itself never retries rate-limited backends.
- **Output:** JSON array of `{title, href, body}` objects; on persistent
  failure one JSON `{error, hint}` line on stderr, exit 1.

### web-news

Searches recent news using DuckDuckGo and returns results as JSON.

- **Command:** `python3 tools/web_search.py "{{query}}" --mode "news"`
- Same script/retry behavior as web-search, routed to `DDGS().news()`.

### web-fetch

Fetches a URL and returns its main content as Markdown.

- **Command:** `python3 tools/web_fetch.py "{{url}}"`
- **Script:** `tools/web_fetch.py` (spec `tools/web_fetch.md`, tests `tools/tests/test_web_fetch.py`)
- **Packages:** `curl-cffi` (download, Chrome TLS/JA3 impersonation) +
  `trafilatura` (extraction only)
- **Behavior:** validates status + content-type before extracting (never
  "extracts" text out of a 403 block page), retries transient statuses
  (429/5xx) honoring Retry-After, follows up to 30 redirects, refuses
  redirects into private IPs (`CurlFollow.SAFE`), caps body at 20 MB and
  output at 80k chars (visible truncation marker).
- **Output:** Markdown on stdout; one actionable `error:` line on stderr +
  exit 1 on failure (blocked / rate-limited / not found / timeout /
  no readable content / PDF→pdf-extract pointer).

## Why the rewrite (measured, 2026-07)

Old setup: `python3 -m trafilatura --output-format=markdown -u URL` and bare
`DDGS().text(...)` one-liners. Measured problems (probe scripts
`tools/tests/webfetch_probe.sh`, `tools/tests/ab_fetch_compare.py`):

1. **trafilatura 2.3.1 downloads with plain urllib3** (pycurl not installed).
   Its TLS fingerprint (JA3) is itself a block signal: medium.com returned 403
   to trafilatura with full browser headers but 200 to curl *with
   trafilatura's own UA* — header/UA fixes cannot help; only the fingerprint
   matters. trafilatura's own 403 is also not retried, and its
   `MAX_REDIRECTS=2` produced the opaque `download error:` messages.
2. **curl (Schannel) fingerprint fixed medium but not Cloudflare-class
   sites**: nytimes.com and bloomberg.co.jp stayed 403. `curl_cffi`
   `impersonate="chrome"` got 200 on both (A/B table in
   `tools/web_fetch.md`), with zero URLs where curl passed and curl_cffi
   failed.
3. **ddgs 9.16.1 never retries**: engines rate-limit bursty callers with
   HTTP 200 + CAPTCHA pages (verified: mojeek served `<title>Captcha</title>`)
   or 403/429, all masked as `DDGSException: No results found.`. Measured 2/6
   failures bare vs 3/3 successes with the wrapper's backoff.
4. The old fetch tool happily extracted "content" from 403 block pages
   (e.g. 43 chars from NYT's 771-byte denial page), poisoning agent runs.

## Installation

```bash
pip install ddgs trafilatura "curl-cffi==0.17.0"
```

`curl-cffi` is pinned: it is actively released and cp315 win_amd64 wheels
exist (verified on this machine, Python 3.15.2). If the wheel ever breaks,
`web_fetch.py` degrades to trafilatura's urllib3 downloader automatically —
the tool still works, just with the old block rate.

After installation, verify:

```bash
python3 tools/web_fetch.py "https://example.com/"            # markdown
python3 tools/web_search.py "example domain"                 # JSON array
python -m unittest tools.tests.test_web_fetch tools.tests.test_web_search
```

## Usage Workflow

```
Unknown concept / latest info needed
  → web-search("topic name")
    → Get list of relevant URLs
      → web-fetch("https://...") to read content
        → "error: HTTP 403 blocked"  → take another URL from the search list
        → "content is a PDF"         → pdf-extract with the same URL
        → "no readable content"      → JS-only site; look for a text source

Latest news needed
  → web-news("topic name")
    → Get recent news articles
```

## Security Considerations

### Execution Mechanism (Investigated from ECA v0.145.0 binary)

ECA executes custom tool commands via `java.lang.ProcessBuilder` (babashka.process), **not via shell** (`sh -c`). This means:

- **Shell injection is NOT possible.** Metacharacters like `;`, `|`, `&&`, `$()`, `` ` ``, `>`, `<` are treated as literal characters, not shell operators.
- **HTML escaping is disabled** for command rendering (Selmer `without-escaping`), so URLs with `&` are passed correctly.

### Argument Handling

1. Selmer substitutes `{{arg}}` with the LLM-provided value (no escaping)
2. The result is tokenized (space-split, quote-aware) into an argument array
3. The argument array is passed to ProcessBuilder directly

### Quoting Strategy

Arguments are wrapped in double quotes (`"{{arg}}"`) in the command string to prevent space-splitting of multi-word values (e.g., search queries with spaces). The tokenizer recognizes `"` as a quote delimiter, so `"rust async traits"` becomes a single argument `rust async traits`.

### Fetch-side SSRF

`web_fetch.py` uses `CurlFollow.SAFE`: redirects to loopback/private/link-local
addresses are refused (equivalent to trafilatura's `SSRF_PROTECTION=on`
default that the old command had).

### Known Limitations

- **Argument injection via quotes:** If the LLM-provided value contains `"`, it can break the quoting and affect tokenization. This is a low-risk scenario for LLM-generated queries, which rarely contain raw double quotes.
- **No argument escaping:** ECA does not apply shell or tokenizer-level escaping to LLM-provided values. This is by design — the command author is responsible for safe quoting.
- **No JavaScript:** web-fetch cannot pass JS challenges (Cloudflare "checking your browser", JS-only SPAs). It reports them as `blocked` / `no readable content` errors instead of pretending.
- **DuckDuckGo censorship/bias:** DuckDuckGo may filter or down-rank certain results (e.g., Russian state media). Japanese search quality is lower than Google. Cross-check with multiple sources for sensitive topics. Rate limits from bursts are now absorbed by the wrapper's backoff, but sustained heavy use still needs spacing.

## Dependencies

| Package | Purpose | Notes |
|---------|---------|-------|
| `ddgs` | DuckDuckGo search | API key not required |
| `trafilatura` | HTML → Markdown extraction | its own downloader bypassed by web_fetch.py |
| `curl-cffi==0.17.0` | Chrome TLS/JA3 impersonated download | added 2026-07 (user-approved); MIT; bundles curl-impersonate (curl 8.23.0); cp315 wheels exist |
