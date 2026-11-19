"""Shared config helpers of the analysis scripts (generic). Per-game values live in harness/games/<game>/game.json; the scripts take --game (default $HARNESS_GAME or mygame).
game.json keys used here (all optional unless a script says so):
  "image": {"file": "analysis/image_f0.bin",   the raw program image dumped from the RUNNING game (scripts/dump_image.py): code segment at offset 0, data segment after it
            "segment": "0x0822",               runtime segment the image offset 0 sits at (= load_segment for a game that is not relocated)
            "code_end": "0x5460",              image offset where the code ends (scans for call/jump opcodes stop there)
            "data_base": "0x5460"}             image offset of DS:0000 (DS = segment + data_base/16); default code_end
  "replay": {"functions_csv": "analysis/functions.csv"   columns image_offset,size,name[,evidence]  (see build_functions.py)
             "classes": [{"evidence": "regex", "class": "name"}, {"range": ["0x2f00", "0x3fff"], "class": "name"}]   used by classify_unreached.py}
Never name a module here after a stdlib module (a `dis.py` once shadowed the stdlib one and crashed the harness)."""
import csv, json, os, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "harness"))                       # dbx, run, capture ...
sys.dont_write_bytecode = True


def game_name(argv=None):
    """--game NAME from argv (removed in place when argv is a list the caller passes on), else $HARNESS_GAME, else mygame."""
    argv = sys.argv if argv is None else argv
    if "--game" in argv:
        i = argv.index("--game"); name = argv[i + 1]; del argv[i:i + 2]; return name
    return os.environ.get("HARNESS_GAME", "mygame")


def load_game(name):
    """name = a game under harness/games/ or a directory holding a game.json (the self-test uses one)."""
    d = Path(name) if (Path(name) / "game.json").is_file() else ROOT / "harness" / "games" / name
    return json.load(open(d / "game.json")), d


def image_cfg(G):
    I = G.get("image")
    if not I: raise SystemExit('game.json has no "image" section (see scripts/kitcfg.py); dump the image first: scripts/dump_image.py')
    ce = int(I["code_end"], 0)
    return dict(file=ROOT / I["file"], segment=int(I.get("segment", G["load_segment"]), 0), code_end=ce, data_base=int(I["data_base"], 0) if "data_base" in I else ce)


def function_rows(G):
    """-> list of dict rows of replay.functions_csv with image_offset as int (and size as int, evidence defaulting to '')."""
    rows = []
    for r in csv.DictReader(open(ROOT / G["replay"]["functions_csv"])):
        r["off"] = int(r["image_offset"], 16); r["size"] = int(r.get("size") or 0); r.setdefault("evidence", ""); rows.append(r)
    return rows


def hook_phys(G, exe="ref"):
    H = G["exes"][exe]["frame_hook"]; return (int(H["cs"], 16) * 16 + int(H["ip"], 16)) & 0xFFFFF
