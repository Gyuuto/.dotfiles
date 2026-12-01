"""DuckDuckGo search/news with rate-limit backoff.

Spec: tools/web_search.md. ddgs' 'auto' mode fans its engines out once and
never retries; burst-induced rate limiting (CAPTCHA/403/429 pages) surfaces
as the masked DDGSException "No results found.". This wrapper adds a
4-attempt exponential backoff and turns the final failure into an actionable
JSON hint. Success prints the result JSON array to stdout (exit 0); failure
prints one JSON object to stderr (exit 1).

Network seam for tests: search_once(). Clock seam: sleep().
"""

from __future__ import annotations

import argparse
import json
import sys
import time

DEFAULT_RETRIES = 4
DEFAULT_BACKOFF = [2.0, 5.0, 10.0, 20.0]  # waits before attempts 2..N
DEFAULT_TIMEOUT = 15

RATE_LIMIT_HINT = (
    "DuckDuckGo backends rate-limit bursts (CAPTCHA/403 pages surface as "
    "'No results found'); wait 30-60s and retry the same query, or narrow it"
)


def sleep(seconds: float) -> None:  # clock seam
    time.sleep(seconds)


def search_once(
    query: str, mode: str, max_results: int, timeout: int, region: str | None = None
) -> list[dict]:
    "Single ddgs call (network seam)."
    from ddgs import DDGS

    ddgs = DDGS(timeout=timeout)
    fn = ddgs.news if mode == "news" else ddgs.text
    kwargs = {"max_results": max_results}
    if region:
        kwargs["region"] = region
    return list(fn(query, **kwargs))


def run_search(
    query: str,
    mode: str,
    max_results: int,
    timeout: int,
    retries: int,
    backoff: list[float],
    region: str | None = None,
) -> tuple[int, str | None]:
    """Retry loop; returns (exit_code, stdout_json or stderr_json).

    Empty result lists are retried too (ddgs masks some rate-limits as an
    empty list rather than an exception); an empty final result is still
    success ('no results' is a legitimate answer). No sleep after the last
    attempt.
    """
    last_err = "No results found."
    results: list[dict] | None = None
    ok = False
    for attempt in range(retries):
        try:
            results = search_once(query, mode, max_results, timeout, region)
            ok = True
            if results:
                break
            last_err = "empty result list (possibly a masked CAPTCHA page)"
        except Exception as err:  # ddgs raises DDGSException/TimeoutException
            ok = False
            results = None
            last_err = f"{type(err).__name__}: {str(err)[:200]}"
        if attempt < retries - 1:
            sleep(backoff[min(attempt, len(backoff) - 1)])
    if ok:
        return 0, json.dumps(results, ensure_ascii=False)
    return 1, json.dumps(
        {"error": last_err, "hint": RATE_LIMIT_HINT}, ensure_ascii=False
    )


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="DuckDuckGo search/news with rate-limit backoff."
    )
    parser.add_argument("query", help="search query")
    parser.add_argument("--mode", default="text")
    parser.add_argument("--max-results", default="")
    parser.add_argument("--region", default="")
    parser.add_argument("--retries", default="")
    parser.add_argument("--backoff", default="")
    parser.add_argument("--timeout", default="")
    args, _unknown = parser.parse_known_args(argv)  # unknown flags ignored

    def clean(value: str, default: str) -> str:
        # empty strings and unsubstituted mustache tokens mean unset
        if not value.strip() or value.strip().startswith("{{"):
            return default
        return value.strip()

    mode = clean(args.mode, "text").lower()
    if mode not in ("text", "news"):
        mode = "text"
    backoff_raw = clean(args.backoff, ",".join(str(b) for b in DEFAULT_BACKOFF))
    backoff = [float(x) for x in backoff_raw.split(",") if x.strip()] or [1.0]
    return argparse.Namespace(
        query=args.query.strip(),
        mode=mode,
        max_results=max(1, min(20, int(clean(args.max_results, "5")))),
        region=clean(args.region, "") or None,
        retries=max(1, int(clean(args.retries, str(DEFAULT_RETRIES)))),
        backoff=backoff,
        timeout=max(1, int(clean(args.timeout, str(DEFAULT_TIMEOUT)))),
    )


def main(argv: list[str] | None = None) -> int:
    args = parse_args(sys.argv[1:] if argv is None else argv)
    code, payload = run_search(
        args.query,
        args.mode,
        args.max_results,
        args.timeout,
        args.retries,
        args.backoff,
        args.region,
    )
    if code == 0:
        print(payload)
    else:
        print(payload, file=sys.stderr)
    return code


if __name__ == "__main__":
    sys.exit(main())
