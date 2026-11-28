"""Validate config.json parses (json5 flavor: // comments + trailing commas)."""
import json
import re

src = open("config.json", encoding="utf-8").read()
out, i, n, in_str, esc = [], 0, len(src), False, False
while i < n:
    c = src[i]
    if in_str:
        out.append(c)
        if esc:
            esc = False
        elif c == "\\":
            esc = True
        elif c == '"':
            in_str = False
        i += 1
        continue
    if c == '"':
        in_str = True
        out.append(c)
        i += 1
        continue
    if src.startswith("//", i):
        while i < n and src[i] != "\n":
            i += 1
        continue
    out.append(c)
    i += 1
cfg = json.loads(re.sub(r",(\s*[}\]])", r"\1", "".join(out)))
ct = cfg["customTools"]
for k in ("web-search", "web-fetch", "web-news"):
    print(k, "->", ct[k]["command"])
print("OK: config.json parses,", len(ct), "custom tools")
