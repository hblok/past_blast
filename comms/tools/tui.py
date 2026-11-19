#!/usr/bin/env python3
"""Minimal TUI over the comms task queue (comms/README.md conventions).

Views (Tab / 1-5): Open | Unclaimed | Done | Rejected | History
Keys: j/k or arrows move, Enter opens a task brief, d marks done,
r marks rejected, u un-marks (removes a done/rejected marker), q quits.

d and r close a task WITHOUT doing it: they write comms/done/<task> or
comms/rejected/<task> (handle, UTC, note), remove any claim, then commit
(named paths only) and push, exactly like comms.sh done.

A rejected task is closed for scripts/comms.sh too (next/claim skip it). Use u to undo.
Handle: $COMMS_HANDLE (default $USER). Needs a terminal with curses; python3 comms/tools/tui.py
"""
import curses, datetime, os, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # repo root
COMMS = os.path.join(ROOT, "comms")
HANDLE = os.environ.get("COMMS_HANDLE") or os.environ.get("USER", "me")


def run(*args, **kw):
    return subprocess.run(args, cwd=ROOT, capture_output=True, text=True, **kw)


def now():
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%MZ")


def sync():
    run("git", "pull", "--ff-only")


def ls(dirpath):
    try:
        return sorted(os.listdir(dirpath))
    except FileNotFoundError:
        return []


def read(path, lines=None):
    try:
        with open(path) as f:
            body = f.read()
        return body if lines is None else "\n".join(body.splitlines()[:lines])
    except FileNotFoundError:
        return ""


def commit_and_push(paths, msg):
    run("git", "add", "--", *paths)
    r = run("git", "commit", "-m", msg)
    if r.returncode:
        return "commit failed: " + r.stderr.strip()
    for i in range(4):
        r = run("git", "push", "-q", "origin", "HEAD:main")
        if r.returncode == 0:
            return None
        run("git", "pull", "--rebase", "-q")
    return "push failed (committed locally)"


def state_of(task):
    if os.path.exists(f"{COMMS}/done/{task}"):
        return "done"
    if os.path.exists(f"{COMMS}/rejected/{task}"):
        return "rejected"
    if os.path.exists(f"{COMMS}/claims/{task}"):
        return "claimed"
    return "open"


def rows_open():
    sync()
    out = []
    for t in ls(f"{COMMS}/tasks"):
        s = state_of(t)
        if s in ("open", "claimed"):
            who = read(f"{COMMS}/claims/{t}", 1) if s == "claimed" else ""
            out.append((t, f"[{s}] {who}"))
    return out


def rows_unclaimed():
    sync()
    return [(t, f"[needs: {read(f'{COMMS}/tasks/{t}', 1)}]") for t in ls(f"{COMMS}/tasks") if state_of(t) == "open"]


def rows_closed(kind):
    out = []
    for t in ls(f"{COMMS}/{kind}"):
        first = read(f"{COMMS}/{kind}/{t}", 1)
        out.append((t, first))
    out.sort(key=lambda r: r[1], reverse=True)  # newest first (marker starts with UTC)
    return out


def rows_history():
    """Chronological feed: done/rejected close events + messages."""
    events = []
    for kind in ("done", "rejected"):
        for t in ls(f"{COMMS}/{kind}"):
            events.append((read(f"{COMMS}/{kind}/{t}", 1), f"{kind:8} {t}"))
    for m in ls(f"{COMMS}/msg"):
        events.append((m.split("_")[0], f"msg      {m}"))
    events.sort(reverse=True)
    return [(body, when) for when, body in events]


VIEWS = [("Open", rows_open), ("Unclaimed", rows_unclaimed),
         ("Done", lambda: rows_closed("done")), ("Rejected", lambda: rows_closed("rejected")),
         ("History", rows_history)]


def mark(task, kind):
    """kind: 'done' or 'rejected'. Writes the marker, drops any claim, commits, pushes."""
    note = f"{HANDLE} {now()}\nclosed as {kind} from the queue TUI, not executed\n"
    os.makedirs(os.path.join(COMMS, kind), exist_ok=True)
    path = f"comms/{kind}/{task}"
    with open(os.path.join(ROOT, path), "w") as f:
        f.write(note)
    paths = [path]
    claim = f"comms/claims/{task}"
    if os.path.exists(os.path.join(ROOT, claim)):
        run("git", "rm", "-q", "--", claim)
    err = commit_and_push(paths, f"comms: {kind} {task} (via tui)")
    return err or f"{kind} {task}"


def unmark(task):
    for kind in ("done", "rejected"):
        p = f"comms/{kind}/{task}"
        if os.path.exists(os.path.join(ROOT, p)):
            run("git", "rm", "-q", "--", p)
            err = commit_and_push([], f"comms: reopen {task} (via tui)")
            return err or f"reopened {task}"
    return "nothing to undo"


def show_text(stdscr, title, body):
    stdscr.clear()
    lines = body.splitlines()
    off = 0
    while True:
        stdscr.addstr(0, 0, title[: stdscr.getmaxyx()[1] - 1], curses.A_BOLD | curses.A_REVERSE)
        stdscr.clrtoeol()
        for i, ln in enumerate(lines[off : off + curses.LINES - 3], start=2):
            stdscr.addstr(i, 0, ln[: curses.COLS - 1])
            stdscr.clrtoeol()
        stdscr.addstr(curses.LINES - 1, 0, "j/k scroll, any other key closes")
        stdscr.refresh()
        c = stdscr.getch()
        if c in (ord("j"), curses.KEY_DOWN):
            off += 1
        elif c in (ord("k"), curses.KEY_UP):
            off = max(0, off - 1)
        else:
            return


def main(stdscr):
    curses.curs_set(0)
    view, sel, top = 0, 0, 0
    msg = ""
    while True:
        rows = VIEWS[view][1]() or []
        sel = max(0, min(sel, len(rows) - 1))
        page = max(1, curses.LINES - 5)
        top = max(0, min(top, len(rows) - 1))
        if sel < top:
            top = sel
        elif sel >= top + page:
            top = sel - page + 1
        stdscr.clear()
        stdscr.addstr(0, 0, f" comms queue — {HANDLE} ", curses.A_REVERSE)
        stdscr.clrtoeol()
        tabs = " | ".join(n.upper() if i == view else n for i, (n, _) in enumerate(VIEWS))
        stdscr.addstr(1, 0, tabs[: curses.COLS - 1])
        if not rows:
            stdscr.addstr(3, 0, "(empty)")
        for i, (a, b) in enumerate(rows[top : top + curses.LINES - 5]):
            attr = curses.A_REVERSE if top + i == sel else 0
            stdscr.addstr(3 + i, 0, f" {a}  {b}"[: curses.COLS - 1], attr)
            stdscr.clrtoeol()
        stdscr.addstr(curses.LINES - 2, 0, (msg or "Tab views · j/k move · PgDn/PgUp page · g/G ends · Enter brief · d done · r reject · u undo · q quit")[: curses.COLS - 1])
        stdscr.refresh()
        c = stdscr.getch()
        msg = ""
        if c == ord("q"):
            return
        elif c in (ord("\t"), curses.KEY_RIGHT, curses.KEY_LEFT):
            view = (view + (1 if c != curses.KEY_LEFT else -1)) % len(VIEWS)
            sel = top = 0
        elif c == ord("j") or c == curses.KEY_DOWN:
            sel = min(sel + 1, len(rows) - 1)
        elif c == ord("k") or c == curses.KEY_UP:
            sel = max(0, sel - 1)
        elif c in (curses.KEY_NPAGE, ord("f")):  # Page Down
            sel = min(sel + max(1, curses.LINES - 5), len(rows) - 1)
        elif c in (curses.KEY_PPAGE, ord("b")):  # Page Up
            sel = max(0, sel - max(1, curses.LINES - 5))
        elif c == ord("g"):
            sel = 0
        elif c == ord("G"):
            sel = len(rows) - 1
        elif c in (ord("1"), ord("2"), ord("3"), ord("4"), ord("5")):
            view = min(int(chr(c)), len(VIEWS)) - 1
            sel = top = 0
        elif not rows:
            continue
        task = rows[sel][0]
        if c == ord("\n") or c == curses.KEY_ENTER:
            body = read(f"{COMMS}/tasks/{task}") or read(f"{COMMS}/done/{task}") or read(f"{COMMS}/rejected/{task}")
            show_text(stdscr, task, body)
        elif c == ord("d"):
            msg = mark(task, "done") if input_ok(stdscr, f"mark {task} DONE (not executed)? y/n") else "skipped"
        elif c == ord("r"):
            msg = mark(task, "rejected") if input_ok(stdscr, f"mark {task} REJECTED? y/n") else "skipped"
        elif c == ord("u"):
            msg = unmark(task)


def input_ok(stdscr, question):
    stdscr.addstr(curses.LINES - 3, 0, question[: curses.COLS - 1], curses.A_BOLD)
    stdscr.refresh()
    return stdscr.getch() in (ord("y"), ord("Y"))


if __name__ == "__main__":
    os.makedirs(f"{COMMS}/rejected", exist_ok=True)
    if not os.path.isdir(f"{COMMS}/tasks"):
        sys.exit("not a comms repo: " + COMMS)
    curses.wrapper(main)
