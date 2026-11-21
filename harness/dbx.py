"""DOSBox-X debugger driver as a library: one emulator process, one persistent control connection (M3.4).
Private Xvfb display + private control port per instance, dummy audio, no core dumps, hard deadlines everywhere, kill -9 at the end.
    with Dbx(rundir, workdir, cycles=20000, deadline=600) as d:
        d.cmd("BPM 0000:0022"); d.run(); ... d.regs() ; d.read(seg, off, n); d.write(seg, off, value)
Generic: nothing here knows a game. Output files of MEMDUMPBIN etc. land in `workdir` (the emulator's cwd).
"""
import os, pty, random, re, signal, socket, subprocess, sys, threading, time

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
DBX = os.path.join(ROOT, "vendor", "dosbox-x-dbg")


class DbxError(Exception):
    pass


class Dbx:
    start_nobreak = True     # LESSONS (determinism): a BREAK halts at a wall-clock-chosen instruction and shifts the emulation (585 vs 25 differing bytes at tick 300); BPs set while running are armed by the next RUN
    park_pointer = True      # the X pointer starts outside the DOSBox-X window (no enter/motion events at wall-clock times)
    fast_launch = True       # -fastlaunch: no BIOS logo pause and no welcome banner: both wait a host-time-dependent while, so the game started at a different timer phase in every run (V: they were the first divergence)
    no_window = False        # SDL_VIDEODRIVER=dummy: no X window at all (no host window events; X input and X screenshots do not work then)
    break_start = False      # -break-start: halted at the emulator's first instruction, so no request ever reaches the boot while it runs
    extra_conf = "[dos]\nhard drive data rate limit=0\nfloppy drive data rate limit=0\nsynchronize time=false\n"   # DOSBox-X's disk-speed emulation re-runs the INT 21h callback while it waits: a variable number of loops per read (V: the game sat in it at its first ticks)
    def __init__(self, rundir, workdir, cycles=20000, deadline=900, autoexec=None, size="1024x768x24"):
        """rundir is mounted as C:. autoexec = DOS line run at start (None = stay at the prompt). deadline = hard wall limit in s."""
        self.rundir, self.workdir = os.path.abspath(rundir), os.path.abspath(workdir)
        os.makedirs(self.workdir, exist_ok=True)
        self.port = random.randint(20000, 40000)
        self.display = None; self.xvfb = None; self.proc = None; self.conn = None; self.rid = 0
        self.deadline = time.time() + deadline; self.cycles = cycles; self.autoexec = autoexec; self.size = size
        self.pgids = []

    # ---- lifecycle
    def __enter__(self):
        try:
            self.start()
        except BaseException:
            self.stop(); raise
        return self

    def __exit__(self, *a):
        self.stop()

    def _watchdog(self):
        while time.time() < self.deadline:
            time.sleep(1)
            if self.proc is None: return
        sys.stderr.write("dbx: hard deadline reached, killing emulator\n"); self.stop()

    def start(self):
        for n in random.sample(range(100, 900), 50):             # private X display; Xvfb refuses a taken number
            if os.path.exists(f"/tmp/.X11-unix/X{n}") or os.path.exists(f"/tmp/.X{n}-lock"): continue
            p = subprocess.Popen(["Xvfb", f":{n}", "-screen", "0", self.size], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
            for _ in range(30):
                if os.path.exists(f"/tmp/.X11-unix/X{n}"): break
                time.sleep(0.1)
            if p.poll() is None: self.display, self.xvfb = f":{n}", p; break
        if not self.display: raise DbxError("no Xvfb")
        if self.park_pointer: subprocess.run(["xdotool", "mousemove", "1020", "764"], env=dict(os.environ, DISPLAY=self.display), timeout=10)   # outside the DOSBox-X window: no enter/motion events reach the game's mouse handler at wall-clock times
        cyc = f"cycles={self.cycles}\ncore=normal" if str(self.cycles) != "max" else "cycles=max"
        ae = self.autoexec or ""
        conf = f"[dosbox]\nmcp_server={self.port}\n[sdl]\noutput=surface\n[mixer]\nnosound=true\n[midi]\nmididevice=none\n[sblaster]\nsbtype=none\n[cpu]\n{cyc}\n{self.extra_conf}[autoexec]\nmount c \"{self.rundir}\"\nc:\n{ae}\n"
        self.conf = os.path.join(self.workdir, "dbx.conf"); open(self.conf, "w").write(conf)
        srv = socket.socket(); srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        srv.bind(("127.0.0.1", self.port)); srv.listen(1); srv.settimeout(40)
        env = dict(os.environ, DISPLAY=self.display, SDL_AUDIODRIVER="dummy", **({"SDL_VIDEODRIVER": "dummy"} if self.no_window else {}))
        master, slave = pty.openpty()                            # debugger refuses to work without a tty on stdio (LESSONS)
        self.proc = subprocess.Popen(["bash", "-c", f'ulimit -c 0 -f 100000; cd "{self.workdir}"; exec "{DBX}" -conf "{self.conf}"{" -break-start" if self.break_start else ""}{" -fastlaunch" if self.fast_launch else ""}'],
                                     env=env, stdin=slave, stdout=slave, stderr=slave, close_fds=True, start_new_session=True)
        threading.Thread(target=lambda: [os.read(master, 65536) for _ in iter(int, 1)], daemon=True).start()
        threading.Thread(target=self._watchdog, daemon=True).start()
        try: self.conn, _ = srv.accept()
        except socket.timeout: raise DbxError("emulator did not connect")
        finally: srv.close()
        self.conn.settimeout(30); self.f = self.conn.makefile("rw", newline="\n")
        self.req("PING")
        if not self.start_nobreak: time.sleep(0.5); self.req("BREAK")   # halted; first thing the caller sets are breakpoints (start_nobreak: the BREAK lands at a wall-clock-chosen instruction of the boot)

    def stop(self):
        p, self.proc = self.proc, None
        for pr in (p, self.xvfb):
            if pr is not None:
                try: os.killpg(pr.pid, signal.SIGKILL); pr.wait(timeout=3)
                except Exception: pass
        if self.xvfb is not None and self.display:                     # SIGKILLed Xvfb leaves its lock and socket: 800 of them exhausted the display numbers once (no Xvfb)
            for f in (f"/tmp/.X{self.display[1:]}-lock", f"/tmp/.X11-unix/X{self.display[1:]}"):
                try: os.remove(f)
                except OSError: pass
        self.xvfb = None
        try: self.conn.close()
        except Exception: pass

    # ---- protocol
    def req(self, body, timeout=30):
        if self.proc is None: raise DbxError("emulator gone")
        self.rid += 1; rid = self.rid
        self.conn.settimeout(min(timeout, max(1, self.deadline - time.time())))
        try:
            self.f.write(f"REQ {rid} {body}\n"); self.f.flush(); out = []
            while True:
                line = self.f.readline()
                if not line: raise DbxError(f"connection closed during {body!r}")
                line = line.rstrip("\n")
                if line.startswith(f"END {rid}"): return out
                if not line.startswith("BEGIN"): out.append(line)
        except (socket.timeout, OSError) as e:
            raise DbxError(f"timeout/IO on {body!r}: {e}")

    def cmd(self, c, timeout=30):
        return self.req("EXEC " + c, timeout)

    def run(self):
        return self.cmd("RUN")

    def step(self, regs=False, known=None):
        """Resume and return once the emulator is halted again at the next breakpoint hit. RUN replies at once and the debugger answers
        the first request after it in a race window, possibly still at the OLD halt (stale state); the throw-away EV closes that window,
        so every request after step() is executed at the new halt. (M3.4 finding; run()+read() directly gave stale/duplicate frames.)
        regs=True (M6.2a, capture.py has more breakpoints than the frame hook): one more request, returns {"CS","IP"} of the new halt; the
        first EV can be the stale one, so it is never used for the answer (+50 ms).
        known = set of physical addresses (cs*16+ip) of all breakpoints: then step() polls EV CS IP until it reads one of them. Reason (M6.2a): with
        more than one breakpoint a request sent right after RUN can be answered while the CPU is still RUNNING (value = random spot in the
        game's wait loop), and the real halt then goes unnoticed (a missed hit, run-dependent). A running CPU is never exactly on a breakpoint."""
        self.run(); self.cmd("EV CS")
        if known is None:
            if regs: return self.regs("CS", "IP")
            return
        end = time.time() + 60
        while time.time() < end:
            r = self.regs("CS", "IP")
            if r and ((r["CS"] * 16 + r["IP"]) & 0xFFFFF) in known: return r
            time.sleep(0.01)
        raise DbxError("step: no breakpoint hit within 60 s")

    def regs(self, *names):
        """EV <regs> -> dict of ints. Returns after the emulation stopped (call it right after run() to wait for a breakpoint hit)."""
        names = names or ("CS", "IP")
        out = self.cmd("EV " + " ".join(names))
        vals = out[-1].split() if out else []
        return {n: int(v, 16) for n, v in zip(names, vals)} if len(vals) == len(names) else None

    # ---- breakpoints
    def bp_delete_at(self, phys_addrs):
        """Delete every breakpoint whose physical address (seg*16+off) is in phys_addrs; returns how many. BPLIST numbers are HEX (`DD.` = entry 221,
        `0A.` = 10) and BPDEL takes that same token verbatim. Parsing it as decimal skips every entry with a letter and deletes the WRONG breakpoint for
        indices >= 10 (found in the another_world run; the old capture.py worked only because it has fewer than 10). Deleting from the end keeps the numbers valid."""
        n = 0
        for line in reversed(self.cmd("BPLIST")):
            p = line.split()
            if len(p) >= 3 and p[1] == "BP" and p[0].endswith(".") and re.fullmatch(r"[0-9A-Fa-f]+", p[0][:-1]):
                seg, off = (int(x, 16) for x in p[2].split(":"))
                if (seg * 16 + off) & 0xFFFFF in phys_addrs: self.cmd("BPDEL " + p[0][:-1]); n += 1
        return n

    # ---- memory
    def read(self, seg, off, n, name="rd.bin"):
        self.cmd(f"MEMDUMPBIN {seg:04X}:{off:04X} {n:X} {name.upper()}")
        return open(os.path.join(self.workdir, name.upper()), "rb").read()

    def write(self, seg, off, value):
        self.cmd(f"SM {seg:04X}:{off:04X} 0{value:02X}")   # "0AF": a bare AF / CF / DF is a flag name to the debugger (Dune II LESSONS 2026-11-21)

    # ---- host input (start-up only)
    def run_steps(self, steps, mouse=None):
        """Start-up recipe (wall clock, NOT part of a recorded run): ["wait", s] | ["key", xdotool key] | ["move", x, y] | ["click"] | ["click", x, y]. x, y are GAME pixels (320x200 modes);
        mouse = game.json "mouse" {"x0", "y0", "scale"}: the game area's origin in the X root window and the scale (measure once with a screenshot: scripts/sess.sh). A move goes in two steps
        (DOSBox-X needs a motion event before a click lands where the pointer is)."""
        m = mouse or {"x0": 192, "y0": 200, "scale": 2}
        pos = lambda x, y: (str(int(m["x0"] + x * m["scale"])), str(int(m["y0"] + y * m["scale"])))
        for st in steps:
            if st[0] == "wait": time.sleep(st[1])
            elif st[0] == "key": self.xdo("key", "--delay", "150", st[1])
            elif st[0] in ("move", "click") and len(st) >= 3:
                x, y = pos(st[1], st[2]); self.xdo("mousemove", str(int(x) - 6), str(int(y) - 6)); time.sleep(0.3); self.xdo("mousemove", x, y); time.sleep(0.3)
                if st[0] == "click": self.click()
            elif st[0] == "click": self.click()
            else: raise DbxError(f"unknown start-up step {st!r}")

    def run_ticked(self, steps, clock, hook, mouse=None, log=None, shots=None, dumps=None):
        """The start-up recipe on the GAME's clock instead of wall clock (determinism: the same input lands at the same emulated instant in every run).
        clock = {"seg", "off", "hz"}: a u32 tick counter the game's timer ISR increments from 0 (a fixed point in emulated time); hook = (cs, ip) of an instruction that runs
        every tick (the timer ISR entry). Steps as run_steps(); a wait of s seconds = s*hz ticks. Every X event is sent while the emulator is HALTED at the first hook stop
        whose counter equals the event's tick, then the host waits for the X server and resumes: the event is processed at the next emulated millisecond, the same one in
        every run. key = press + release in the same halt. The POINTER cannot be moved that way (DOSBox-X drops X motion events that arrive while it is halted; buttons and
        keys are kept): move/click move the X pointer WHILE RUNNING 0.5 s before (wall-clock timed: the driver's position must be there, the game copies it into its own state at
        every mouse event, and a button acts on release where the pointer is then), and at the click tick write the game's own position (mouse["state"] = [[seg, x_off, y_off], ...],
        every copy the game keeps) so the state is exact again; button down, then 0.3 s later the position again and button up (X events while halted). Returns the final tick (frame 0 starts there). Cost per event: the counter is polled WHILE RUNNING (MEMDUMPBIN is served without a halt, ~50 ms), a BREAK a few ticks
        early, then hook stops (~0.2 s each) up to the tick. A sleep computed from the tick rate overshoots: after every halt the emulator runs faster than real time to catch up."""
        m = mouse or {"x0": 192, "y0": 200, "scale": 2}; hz = clock["hz"]; cseg, coff = int(clock["seg"], 16), int(clock["off"], 16)
        pos = lambda x, y: (str(int(m["x0"] + x * m["scale"])), str(int(m["y0"] + y * m["scale"])))
        ev, t = [], 0                                                       # (tick, ("xdo", args...) | ("mouse", x, y))
        for st in steps:
            if st[0] == "wait": t += round(st[1] * hz)
            elif st[0] == "key": ev.append((t, ("xdo", "key", st[1])))
            elif st[0] in ("move", "click"):
                if len(st) >= 3:
                    if not m.get("state"): raise DbxError('run_ticked: a move/click needs game.json mouse "state" (the game\'s mouse x/y words)')
                    x, y = st[1], st[2]; ev += [(max(0, t - round(.5 * hz)), ("pointer", *pos(x, y))), (t, ("mouse", x, y))]
                if st[0] == "click": ev += [(t, ("xdo", "mousedown", "1")), (t + round(.3 * hz), ("mouse", x, y)), (t + round(.3 * hz), ("xdo", "mouseup", "1"))]; t += round(.6 * hz)
            else: raise DbxError(f"start-up step {st!r} has no ticked form")
        def do(e):
            if e[0] == "xdo": self.xdo(*e[1:]); return
            if e[0] == "pointer":                                           # the X pointer, moved WHILE RUNNING (halted motion is dropped): wall-clock timed, so the exact position is written again at the click
                self.run(); self.xdo("mousemove", str(int(e[1]) - 6), str(int(e[2]) - 6)); time.sleep(0.1); self.xdo("mousemove", e[1], e[2]); return
            for seg, xo, yo in m["state"]:
                for off, v in ((xo, e[1]), (yo, e[2])): self.cmd("SM %04X:%04X 0%02X 0%02X" % (int(seg, 16), int(off, 16), v & 255, v >> 8))
        hphys = (hook[0] * 16 + hook[1]) & 0xFFFFF
        tick = lambda: int.from_bytes(self.read(cseg, coff, 4, "tick.bin"), "little")
        def run_to(T):                                                      # emulator halted on entry; returns halted at the first hook stop whose counter is T
            self.run(); now, tn, rate = tick(), time.time(), 6 * hz          # rate: ticks per wall second; after a halt the emulator runs a catch-up burst, so assume one until measured
            while T - now > max(10, 0.4 * rate):                             # 0.4 s of ticks: arming (BP + RUN) and the halt take ~0.15 s; landing ON T is ambiguous (several ISR stops share a tick)
                time.sleep(min(0.3, max(0.02, (T - now - 0.4 * rate) / rate / 2)))
                prev, tp = now, tn; now, tn = tick(), time.time(); rate = max(hz, (now - prev) / max(1e-3, tn - tp))
            self.cmd(f"BP {hook[0]:04X}:{hook[1]:04X}"); self.run()           # NO BREAK: a halt at a wall-clock-chosen instruction is a perturbation; a BP is armed by the next RUN, even while running
            for _ in range(500):
                r = self.regs("CS", "IP")
                if r and ((r["CS"] * 16 + r["IP"]) & 0xFFFFF) == hphys: break
                time.sleep(0.01)
            else: raise DbxError("run_ticked: the hook did not fire after BP + RUN")
            now = tick()
            if now > T: raise DbxError(f"run_ticked: overshot tick {T} (at {now})")
            if now == T and log: log(f"run_ticked: the first halt was already at tick {T}: not necessarily its first ISR stop (a transient difference between runs)")
            while now < T: self.step(known={hphys}); now = tick()
            self.bp_delete_at({hphys})
            if now != T: raise DbxError(f"run_ticked: hook stop at tick {now}, wanted {T} (the counter skipped)")
        for T in sorted({e[0] for e in ev}):
            run_to(T)
            if dumps: import gzip; os.makedirs(dumps, exist_ok=True); gzip.GzipFile(os.path.join(dumps, f"t{T:05d}.bin.gz"), "wb", mtime=0).write(self.read(0, 0, 0x100000, "tdump.bin"))   # dumps = a directory: 1 MB at each event's halt, BEFORE the event (memdiff --at-events)
            for e in (e for e in ev if e[0] == T): do(e[1])
            if log: log(f"ticked start-up: tick {T} {[e[1] for e in ev if e[0] == T]}")
            time.sleep(0.15)
            if shots: os.makedirs(shots, exist_ok=True); self.shot_x(os.path.join(shots, f"t{T:05d}.png"), "640x400+192+200")   # shots = a directory: the screen at each event (debugging a recipe)
        run_to(t)                                                          # stays halted at the hook stop of the last tick: the caller's next hook stop is frame 0
        return t

    def click(self, hold=0.3):
        """Button 1 down, wait, up: a program that polls the mouse once per frame (INT 33h) misses an instantaneous xdotool click when the emulation is slow (fixed cycles)."""
        self.xdo("mousedown", "1"); time.sleep(hold); self.xdo("mouseup", "1"); time.sleep(0.3)

    def xdo(self, *args):
        subprocess.run(["xdotool", *args], env=dict(os.environ, DISPLAY=self.display), timeout=10)

    def shot_x(self, path, crop=None):
        a = ["import", "-window", "root"] + (["-crop", crop, "+repage"] if crop else []) + [path]
        subprocess.run(a, env=dict(os.environ, DISPLAY=self.display), timeout=20)
