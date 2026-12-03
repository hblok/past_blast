#!/usr/bin/env python3
"""Search a Fandom wiki's File: namespace.  usage: fandom_files.py <wiki> <query> [limit]
Prints: title, size, url (original). Private study use only."""
import json, sys, urllib.parse, urllib.request
UA = "Mozilla/5.0 (X11; Linux x86_64) point-click-ux-study"
def api(wiki, **p):
    p["format"] = "json"
    r = urllib.request.Request(f"https://{wiki}.fandom.com/api.php?" + urllib.parse.urlencode(p), headers={"User-Agent": UA})
    return json.load(urllib.request.urlopen(r, timeout=30))
wiki, q = sys.argv[1], sys.argv[2]
n = sys.argv[3] if len(sys.argv) > 3 else "30"
d = api(wiki, action="query", generator="search", gsrsearch=q, gsrnamespace=6, gsrlimit=n,
        prop="imageinfo", iiprop="url|size")
for p in sorted(d.get("query", {}).get("pages", {}).values(), key=lambda p: p["title"]):
    ii = p.get("imageinfo", [{}])[0]
    print(p["title"], ii.get("width"), ii.get("height"), ii.get("url"), sep="\t")
