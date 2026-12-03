#!/usr/bin/env python3
"""Download the Steam store screenshots of the games in GAMES into screenshots/steam/.
Public store API, no login. Private study use only (images stay untracked).
Writes screenshots/steam/sources.tsv. usage: steam_screens.py [key ...]"""
import json, sys, time, urllib.request
from pathlib import Path
UA = "Mozilla/5.0 (X11; Linux x86_64) point-click-ux-study"
OUT = Path(__file__).parent / "screenshots" / "steam"
# key: (appid, family)
GAMES = {
    "qfg_1-5": (502750, "sierra icon bar (QfG 1-5 collection)"),
    "kq_collection": (10100, "sierra icon bar (KQ1-7)"),
    "sq_collection": (10110, "sierra icon bar (SQ1-6)"),
    "gabriel_knight_1": (495700, "sierra icon bar"),
    "mi1_special": (32360, "verb list"),
    "mi3_curse": (730820, "body-part cursor"),
    "fate_of_atlantis": (6010, "verb list"),
    "dott_remastered": (388210, "verb list"),
    "full_throttle_remastered": (228360, "body-part cursor"),
    "grim_fandango_remastered": (316790, "keyboard, no mouse"),
    "broken_sword_2_original": (580440, "single context cursor"),
    "simon_25th": (674150, "cursor / verbs"),
    "pajama_sam_1": (283960, "children"),
    "putt_putt_zoo": (294660, "children"),
    "machinarium": (40700, "wordless"),
    "samorost_1": (1580970, "wordless"),
    "botanicula": (207690, "wordless"),
    "myst": (1255560, "no verbs"),
}
OUT.mkdir(parents=True, exist_ok=True)
def get(url, binary=False):
    for wait in (1, 60, 180):
        time.sleep(wait)
        try:
            d = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=60).read()
            return d if binary else json.loads(d)
        except urllib.error.HTTPError as e:
            if e.code not in (429, 403): raise
            print("throttled", e.code, flush=True)
    raise RuntimeError("throttled")
rows = []
for key in sys.argv[1:] or GAMES:
    appid, family = GAMES[key]
    d = get(f"https://store.steampowered.com/api/appdetails?appids={appid}&l=en")[str(appid)]
    if not d.get("success"): print(key, "no data"); continue
    name = d["data"]["name"]
    shots = d["data"].get("screenshots", [])
    print(key, name, len(shots), "shots", flush=True)
    for s in shots[:12]:
        f = OUT / f"{key}_{s['id']:02d}.jpg"
        try: f.write_bytes(get(s["path_full"], True))
        except Exception as e: print("  fail", e); continue
        rows.append("\t".join([key, name, family, str(appid), f.name]))
    (OUT / "sources.tsv").write_text("\n".join(rows) + "\n")
