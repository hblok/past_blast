"""Shared helpers of capture_block.py and regs_replay.py (generic, no game names).

* Forced inputs (`--entry-set`): a comma list of TARGET=HEX written at each captured entry BEFORE the dump, so inputs the game never produces by itself
  become capturable. A verdict from such a capture is valid for that input only: label it (`provenance: forced`).
      OFF=HEX               DS:OFF (hex offset)                         51be=01
      ES:DI+N=HEX           bytes at a register pair + N (any SEG:IDX)  es:di+2=01   ds:si+0=1234   (esdi+N is the old spelling of es:di+N)
      OFF@+N=HEX            segment held in the word DS:OFF, offset N   5ad4@+10=ff writes at [DS:5AD4]:000A (a buffer segment kept in a variable)
      reg:AX=HEX            a register (debugger SR), e.g. force a boundary value the callers never pass
* The game's async mask (game.json replay.async_mask: BIOS tick, timer counters ...) as physical ranges for one capture."""
import re

_PTR = re.compile(r"^(?:esdi|([a-z]{2}):([a-z]{2}))\+(\w+)$", re.I)
_SEGW = re.compile(r"^([0-9a-f]+)@\+(\w+)$", re.I)


def parse_entry_set(text):
    """'a=01,es:di+2=0102' -> [(target, bytes)], target = ('ds', off) | ('ptr', SEG, IDX, n) | ('segword', off, n) | ('reg', NAME)."""
    out = []
    for item in filter(None, (text or "").split(",")):
        key, _, val = item.partition("=")
        if not val: raise SystemExit(f"--entry-set {item!r}: need TARGET=HEX")
        data = bytes.fromhex(val)
        if key.lower().startswith("reg:"): out.append((("reg", key[4:].upper()), data)); continue
        m = _PTR.match(key)
        if m: out.append((("ptr", (m[1] or "es").upper(), (m[2] or "di").upper(), int(m[3], 0)), data)); continue
        m = _SEGW.match(key)
        if m: out.append((("segword", int(m[1], 16), int(m[2], 0)), data)); continue
        out.append((("ds", int(key, 16)), data))
    return out


def apply_entry_set(d, ds, entry_set):
    """Write the forced inputs through the debugger `d` (a Dbx at the halted entry); ds = the game's data segment."""
    for tgt, data in entry_set:
        hx = " ".join("%X" % b for b in data)
        if tgt[0] == "reg": d.cmd("SR %s %s" % (tgt[1], data.hex()))
        elif tgt[0] == "ptr": q = d.regs(tgt[1], tgt[2]); d.cmd("SM %04X:%04X %s" % (q[tgt[1]], (q[tgt[2]] + tgt[3]) & 0xFFFF, hx))
        elif tgt[0] == "segword": sg = int.from_bytes(d.read(ds, tgt[1], 2, "kit_seg.bin"), "little"); d.cmd("SM %04X:%04X %s" % (sg, tgt[2] & 0xFFFF, hx))
        else: d.cmd("SM %04X:%04X %s" % (ds, tgt[1], hx))


def async_ranges(replay_cfg, ds):
    """game.json replay.async_mask -> [(lo, hi, name)] physical ranges. Entries: ["abs", lo, hi, name] (physical) or ["DS", lo, hi, name] (offsets in the data segment ds)."""
    out = []
    for x in replay_cfg.get("async_mask", []):
        if x[0] == "abs": out.append((int(x[1], 0), int(x[2], 0), x[3]))
        else: out.append((ds * 16 + int(x[1], 0), ds * 16 + int(x[2], 0), x[3]))
    return out


def dead_stack(regs, below=0x200):
    """Bytes under the entry SP are scratch (callee frames, interrupts): never compared. Returns (lo, hi, name)."""
    a = regs["SS"] * 16 + regs["SP"]
    return ((a - below) & 0xFFFFF, (a + 4) & 0xFFFFF, "dead stack")
