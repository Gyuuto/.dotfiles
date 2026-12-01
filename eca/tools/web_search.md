# `web_search.py` — DuckDuckGo search/news with rate-limit backoff (module spec)

File: `tools/web_search.py`. Registered in `config.json` as the custom tools
`web-search` (text) and `web-news` (`--mode news`). Tests:
`tools/tests/test_web_search.py` (offline; the network seam `search_once` and
the clock seam `sleep` are monkeypatched).

## Why this module exists (measured rationale)

The previous tools were inline `python3 -c "… DDGS().text(query)"` one-liners.
ddgs fans its `auto` backend list out across engines in parallel once and
does **no retry**; when a burst of calls gets the IP rate-limited, engines
return HTTP 200 with a CAPTCHA page (verified: `mojeek` served
`<title>Captcha</title>`) or 403/429, ddgs masks every variant as
`DDGSException: No results found.` and the agent gets a hard tool error.
Measured: 2 of 6 back-to-back searches failed; with a 4-attempt exponential
backoff, 3 of 3 searches eventually succeeded (worst case 3rd attempt). The
wrapper exists to add that retry loop and to turn the masked failure into a
hint an agent can act on.

## Interface (the ECA tool contract)

```
python3 tools/web_search.py "QUERY" [--mode "text|news"] [--max-results "INT"] [--region "STR"]
```

| Parameter | Meaning | Default |
|---|---|---|
| `query` | search query | required |
| `mode` | `text` (web-search) or `news` (web-news) | `text` |
| `max_results` | max results | 5, clamped to 1..20 |
| `region` | ddgs region (e.g. `ja-jp`) | unset (ddgs default `wt-wt`) |

Manual-only flags (not passed by ECA): `--retries "N"` (number of attempts,
default 4), `--backoff "s1,s2,..."` (waits between attempts, default
`2,5,10,20`), `--timeout "INT"` (per-attempt ddgs timeout, default 15).
Unknown `--flags` are ignored.

## Behavior

1. `search_once(query, mode, max_results, timeout)` (seam) calls
   `DDGS(timeout=timeout).text(...)` or `.news(...)`.
2. On exception: sleep `backoff[attempt]` seconds (via the `sleep` seam) and
   retry, up to `retries` attempts total. No sleep after the final failure.
3. **Success**: JSON array of result dicts (`{title, href, body}` / news
   fields) printed to stdout with `ensure_ascii=False`, exit 0. Empty result
   list counts as success (`[]`).
4. **Failure after all attempts**: exactly one JSON object on stderr and exit 1:
   `{"error": "<last exception type: msg>", "hint": "DuckDuckGo backends
   rate-limit bursts (CAPTCHA/403 pages surface as 'No results found'); wait
   30-60s and retry the same query, or narrow it"}`.

## Dependencies

`ddgs` (already installed; 9.16.1). No new dependencies in this module.

## Test seams

- `search_once(query, mode, max_results, timeout) -> list[dict]` — the only network call.
- `sleep(seconds)` — backoff waits; captured in tests.
