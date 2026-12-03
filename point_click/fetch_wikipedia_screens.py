#!/usr/bin/env python3
"""Fetch the Wikipedia infobox/gameplay screenshots of the games in GAMES into screenshots/.

Screenshots on Wikipedia are non-free (fair-use) files: fine for a private study,
NOT for a public article (take our own screenshots for that).
Standard thumbnail width only, 3 s between requests, backoff on 429 (see the Wikimedia download notes).
Writes screenshots/sources.tsv: id, family, file title, page URL, license, local file.
Usage: python3 fetch_wikipedia_screens.py [id ...]   (default: all)
"""
import json, re, sys, time, urllib.parse, urllib.request
from pathlib import Path

UA = "point-click-ux-study/0.1 (private study)"
API = "https://en.wikipedia.org/w/api.php"
OUT = Path(__file__).parent / "screenshots"

# id: (family, Wikipedia title)
GAMES = {
    "kq1": ("typed parser", "King's Quest I: Quest for the Crown"),
    "kq5": ("sierra icon bar (first)", "King's Quest V"),
    "qfg1vga": ("sierra icon bar", "Quest for Glory: So You Want to Be a Hero"),
    "qfg3": ("sierra icon bar", "Quest for Glory III: Wages of War"),
    "qfg4": ("sierra icon bar", "Quest for Glory IV: Shadows of Darkness"),
    "sq4": ("sierra icon bar", "Space Quest IV: Roger Wilco and the Time Rippers"),
    "gk1": ("sierra icon bar", "Gabriel Knight: Sins of the Fathers"),
    "maniac": ("verb list", "Maniac Mansion"),
    "mi1": ("verb list", "The Secret of Monkey Island"),
    "atlantis": ("verb list", "Indiana Jones and the Fate of Atlantis"),
    "dott": ("verb list", "Day of the Tentacle"),
    "fullthrottle": ("body-part cursor", "Full Throttle (1995 video game)"),
    "mi3": ("body-part cursor", "The Curse of Monkey Island"),
    "bs1": ("single context cursor", "Broken Sword: The Shadow of the Templars"),
    "kyrandia": ("single context cursor", "The Legend of Kyrandia"),
    "simon": ("cursor cycling / verb list", "Simon the Sorcerer"),
    "pajamasam": ("children, no verbs", "Pajama Sam: No Need to Hide When It's Dark Outside"),
    "puttputt": ("children, no verbs", "Putt-Putt Saves the Zoo"),
    "machinarium": ("wordless", "Machinarium"),
    "samorost": ("wordless", "Samorost"),
    "botanicula": ("wordless", "Botanicula"),
    "myst": ("no verbs", "Myst"),
}

def get(req, json_=False):
    # 429: the IP is refused for minutes after a burst; back off, then retry
    for wait in (3, 60, 180, 300):
        time.sleep(wait if wait == 3 else wait)
        try:
            data = urllib.request.urlopen(req, timeout=60).read()
            return json.loads(data) if json_ else data
        except urllib.error.HTTPError as e:
            if e.code != 429:
                raise
            print("429, waiting", flush=True)
    raise RuntimeError("still throttled")

def api(**p):
    p["format"] = "json"
    req = urllib.request.Request(API + "?" + urllib.parse.urlencode(p), headers={"User-Agent": UA})
    return get(req, json_=True)

def main(ids):
    OUT.mkdir(exist_ok=True)
    rows = []
    for gid in ids or GAMES:
        family, title = GAMES[gid]
        d = api(action="query", titles=title, prop="images", imlimit=80, redirects=1)
        page = next(iter(d["query"]["pages"].values()))
        files = [i["title"] for i in page.get("images", [])
                 if re.search(r"screen|gameplay|interface|shot", i["title"], re.I)
                 and i["title"].lower().endswith((".png", ".jpg", ".jpeg", ".gif"))]
        if not files:
            print(gid, "no screenshot file on the page"); continue
        for n, f in enumerate(files[:3]):
            d = api(action="query", titles=f, prop="imageinfo", iiprop="url|extmetadata|size",
                    iiurlwidth=960)
            ii = next(iter(d["query"]["pages"].values()))["imageinfo"][0]
            lic = ii.get("extmetadata", {}).get("LicenseShortName", {}).get("value", "?")
            url = ii.get("thumburl") or ii["url"]
            ext = f.rsplit(".", 1)[-1].lower()
            local = OUT / f"{gid}_{n}.{ext}"
            try:
                req = urllib.request.Request(url, headers={"User-Agent": UA})
                local.write_bytes(get(req))
            except Exception as e:
                print(gid, f, "FAILED", e); continue
            print(gid, f, lic, local.name)
            rows.append("\t".join([gid, family, f, "https://en.wikipedia.org/wiki/" +
                                    urllib.parse.quote(title.replace(" ", "_")), lic, local.name]))
        flush(rows)

def flush(rows):
    if rows:
        src = OUT / "sources.tsv"
        old = src.read_text().splitlines() if src.exists() else []
        keep = [l for l in old if l.split("\t")[0] not in {r.split("\t")[0] for r in rows}]
        src.write_text("\n".join(keep + rows) + "\n")

main(sys.argv[1:])
