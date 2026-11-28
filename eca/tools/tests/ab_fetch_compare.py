"""A/B compare fetch stacks on representative URLs.

A = Schannel curl subprocess with a browser User-Agent (no new deps)
B = curl_cffi impersonate="chrome" (Chrome TLS/JA3 + HTTP/2 fingerprints + headers)

Success = HTTP 200 after redirects. Prints a table and a summary.
"""

import subprocess
import tempfile
import os
from curl_cffi import requests as creq

URLS = [
    # previously failing with trafilatura (urllib3)
    "https://medium.com/",
    "https://www.nytimes.com/",
    "https://www.bloomberg.co.jp/",
    # known bot-mitigated / Cloudflare-class
    "https://www.reuters.com/",
    "https://www.imdb.com/",
    "https://developers.notion.com/docs",
    "https://scholar.google.com/scholar?q=rust+async",
    "https://www.guardian.co.uk/technology",
    # controls (should pass on both)
    "https://github.com/adbar/trafilatura",
    "https://arxiv.org/abs/2309.06180",
    "https://news.ycombinator.com/item?id=40000000",
    "https://forest.watch.impress.co.jp/",
    "https://gihyo.jp/",
    "https://note.com/",
]

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")


def fetch_curl(url: str) -> tuple[str, int]:
    tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".html")
    tmp.close()
    try:
        p = subprocess.run(
            ["curl", "-sL", "--compressed", "--max-redirs", "10", "--max-time", "20",
             "--retry", "2", "--retry-delay", "1", "-A", UA, "-o", tmp.name,
             "-w", "%{http_code}", url],
            capture_output=True, text=True, timeout=60)
        code = p.stdout.strip() or "ERR"
        return code, os.path.getsize(tmp.name)
    except Exception:
        return "ERR", 0
    finally:
        try:
            os.unlink(tmp.name)
        except OSError:
            pass


def fetch_cffi(url: str) -> tuple[str, int]:
    try:
        with creq.Session(impersonate="chrome", timeout=20) as s:
            r = s.get(url, allow_redirects=True)
            return str(r.status_code), len(r.content)
    except Exception as e:
        return type(e).__name__[:12], 0


def main() -> None:
    win = {"A": 0, "B": 0}
    for url in URLS:
        a, a_size = fetch_curl(url)
        b, b_size = fetch_cffi(url)
        if a == "200" and b != "200":
            win["A"] += 1
        if b == "200" and a != "200":
            win["B"] += 1
        flag_a = "OK " if a == "200" else "   "
        flag_b = "OK " if b == "200" else "   "
        print(f"{url:55s} curl={flag_a}{a:>4}({a_size:>7}B)  cffi={flag_b}{b:>4}({b_size:>7}B)")
    print(f"\nonly-A passes: {win['A']}   only-B passes: {win['B']}")


if __name__ == "__main__":
    main()
