#!/usr/bin/env bash
# Compare fetch success across stacks on representative URLs.
# Modes tested:
#   T = current trafilatura CLI (trafilatura UA, urllib3)
#   C = curl default UA
#   X = curl sending trafilatura's UA (isolates UA-based blocking)
#   B = urllib3 sending a browser UA+headers (isolates fingerprint vs headers)
set -u
URLS=(
  "https://github.com/adbar/trafilatura"
  "https://news.ycombinator.com/item?id=40000000"
  "https://medium.com/"
  "https://www.docker.com/"
  "https://openai.com/blog"
  "https://www.reddit.com/r/rust/top/"
  "https://arxiv.org/abs/2309.06180"
  "https://www.nytimes.com/"
  "https://forest.watch.impress.co.jp/"
  "https://gihyo.jp/"
  "https://www.bloomberg.co.jp/"
  "https://note.com/"
)
UA_BROWSER="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
for u in "${URLS[@]}"; do
  t=$(timeout 35 python3 -m trafilatura --output-format=markdown -u "$u" 2>&1 >/dev/null | grep -oE "not a 200 response: [0-9]+|download error" | head -1)
  [ -z "$t" ] && t="OK"
  c=$(timeout 20 curl -s -o /dev/null -w "%{http_code}" --max-time 15 "$u" 2>/dev/null) || c="curlfail"
  x=$(timeout 20 curl -s -o /dev/null -w "%{http_code}" --max-time 15 -A "trafilatura/2.3.1 (+https://github.com/adbar/trafilatura)" "$u" 2>/dev/null) || x="curlfail"
  b=$(timeout 25 python3 - "$u" "$UA_BROWSER" <<'PYEOF' 2>/dev/null
import sys, urllib3
url, ua = sys.argv[1], sys.argv[2]
h = {"User-Agent": ua, "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
     "Accept-Language": "en-US,en;q=0.9,ja;q=0.8", "Accept-Encoding": "gzip, deflate, br, zstd",
     "Sec-Fetch-Dest": "document", "Sec-Fetch-Mode": "navigate", "Sec-Fetch-Site": "none", "Sec-Fetch-User": "?1",
     "upgrade-insecure-requests": "1"}
try:
    r = urllib3.PoolManager(cert_reqs="CERT_REQUIRED").request("GET", url, headers=h, timeout=15, redirect=True)
    print(r.status)
except Exception as e:
    print(type(e).__name__)
PYEOF
)
  [ -z "$b" ] && b="ERR"
  printf '%-45s T=%-14s curl=%-6s curl+trafUA=%-6s urllib3+browserUA=%s\n' "$(echo "$u" | cut -c1-45)" "$t" "$c" "$x" "$b"
done
