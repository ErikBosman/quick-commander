"""Live overview of the computer (processor, memory, disks, programs) and of the network.

Everything comes straight from /proc and /sys, so no extra packages are needed. The
kernel mostly offers counters that only ever go up; each second they are read again
and the difference with the previous reading is the speed shown on screen.
"""

import curses
import glob
import json
import os
import pwd
import signal
import socket
import struct
import subprocess
import threading
import time
from collections import deque

from .i18n import T
from .term import Mouse, clean, cut, fit, fit_mid, human, swidth, ui
from .tools import mounts, view_text
from .vfs import LOCAL
from .widgets import ask, busy, error, modal

BLOCKS = " ▁▂▃▄▅▆▇█"
TICKS = os.sysconf("SC_CLK_TCK")
PAGE = os.sysconf("SC_PAGE_SIZE")


def read(path, default=""):
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            return f.read()
    except OSError:
        return default


# ---------------------------------------------------------------- measuring


class Rates:
    """Turns counters into speeds per second."""

    def __init__(self):
        self.old, self.t, self.now = {}, 0, {}

    def update(self, counters):
        t = time.monotonic()
        dt = t - self.t
        self.now = {k: max(0, v - self.old[k]) / dt for k, v in counters.items() if k in self.old and dt > 0}
        self.old, self.t = counters, t

    def __getitem__(self, k):
        return self.now.get(k, 0)


def cpu_times():
    """{"cpu": (busy, total), "cpu0": ...} in clock ticks."""
    out = {}
    for line in read("/proc/stat").split("\n"):
        w = line.split()
        if w and w[0].startswith("cpu"):
            v = list(map(int, w[1:9]))
            out[w[0]] = (sum(v) - v[3] - v[4], sum(v))  # everything but idle and iowait
    return out


def processes():
    """{pid: (name, uid, ticks used, bytes of memory)}"""
    out = {}
    for pid in filter(str.isdigit, os.listdir("/proc")):
        s = read(f"/proc/{pid}/stat")
        try:
            # The name is in brackets and may hold anything, brackets included.
            name, rest = s[s.index("(") + 1 : s.rindex(")")], s[s.rindex(")") + 2 :].split()
            out[int(pid)] = (name, os.stat(f"/proc/{pid}").st_uid, int(rest[11]) + int(rest[12]), int(rest[21]) * PAGE)
        except (ValueError, IndexError, OSError):
            pass  # it has just ended
    return out


def temperature():
    """Processor temperature in degrees, or None."""
    for h in glob.glob("/sys/class/hwmon/hwmon*"):
        if read(h + "/name").strip() in ("coretemp", "k10temp", "zenpower", "cpu_thermal"):
            t = read(h + "/temp1_input").strip()
            if t.isdigit():
                return int(t) // 1000
    return None


def meminfo():
    m = {}
    for line in read("/proc/meminfo").split("\n"):
        k, _, v = line.partition(":")
        if v:
            m[k] = int(v.split()[0]) * 1024
    return m


def disk_counters():
    """{(device, "r" or "w"): bytes}; a sector is always 512 bytes here."""
    out = {}
    for line in read("/proc/diskstats").split("\n"):
        w = line.split()
        if len(w) > 9:
            out[w[2], "r"], out[w[2], "w"] = int(w[5]) * 512, int(w[9]) * 512
    return out


def net_counters():
    """{(interface, "d" or "u"): bytes}"""
    out = {}
    for line in read("/proc/net/dev").split("\n")[2:]:
        name, _, v = line.partition(":")
        w = v.split()
        if len(w) > 8:
            out[name.strip(), "d"], out[name.strip(), "u"] = int(w[0]), int(w[8])
    return out


def addresses():
    """{interface: [addresses]}"""
    try:
        r = subprocess.run(["ip", "-j", "addr"], capture_output=True, timeout=2)
        return {i["ifname"]: [a["local"] for a in i.get("addr_info", []) if "local" in a] for i in json.loads(r.stdout)}
    except (OSError, ValueError, KeyError, subprocess.SubprocessError):
        return {}


def gateway():
    for line in read("/proc/net/route").split("\n")[1:]:
        w = line.split()
        if len(w) > 2 and w[1] == "00000000" and w[2] != "00000000":
            return socket.inet_ntoa(struct.pack("=I", int(w[2], 16)))
    return "-"


STATES = {
    "01": "ESTABLISHED",
    "02": "SYN_SENT",
    "03": "SYN_RECV",
    "04": "FIN_WAIT1",
    "05": "FIN_WAIT2",
    "06": "TIME_WAIT",
    "07": "CLOSE",
    "08": "CLOSE_WAIT",
    "09": "LAST_ACK",
    "0A": "LISTEN",
    "0B": "CLOSING",
}


def endpoint(s):
    """ "0100007F:0050" from /proc/net/tcp as "127.0.0.1:80"."""
    a, port = s.split(":")
    raw = b"".join(struct.pack("=I", int(a[i : i + 8], 16)) for i in range(0, len(a), 8))
    port = int(port, 16) or "*"
    if len(raw) == 4:
        return f"{socket.inet_ntop(socket.AF_INET, raw)}:{port}"
    host = socket.inet_ntop(socket.AF_INET6, raw)
    return f"{host[7:]}:{port}" if host.startswith("::ffff:") else f"[{host}]:{port}"


def socket_owners():
    """{inode: "program/pid"}. Without root the kernel only shows this for your own programs."""
    out = {}
    for d in glob.glob("/proc/[0-9]*/fd"):
        try:
            for fd in os.listdir(d):
                t = os.readlink(f"{d}/{fd}")
                if t.startswith("socket:["):
                    pid = d.split("/")[2]
                    out[t[8:-1]] = f"{read(f'/proc/{pid}/comm').strip()}/{pid}"
        except OSError:
            pass
    return out


def connections():
    """[(protocol, local, remote, state, program)], open connections first and then listening ports."""
    who, out = socket_owners(), []
    for proto in ("tcp", "tcp6", "udp", "udp6"):
        for line in read(f"/proc/net/{proto}").split("\n")[1:]:
            w = line.split()
            if len(w) > 9:
                state = STATES.get(w[3], w[3])
                if proto.startswith("udp"):
                    state = "ESTABLISHED" if w[3] == "01" else "LISTEN"
                out.append((proto, endpoint(w[1]), endpoint(w[2]), state, who.get(w[9], "")))
    rank = {"ESTABLISHED": 0, "LISTEN": 2}
    return sorted(out, key=lambda c: (rank.get(c[3], 1), c[4] == "", c[4].lower(), c[1]))


# ---------------------------------------------------------------- drawing


def heat(f):
    """Colour of the theme for a fraction of 0 to 1: quiet, busy or nearly full."""
    return ui.styles["low" if f < 0.5 else "mid" if f < 0.8 else "high"]


def paint(y, x, s, attr):
    """Like ui.put, but with a loose attribute instead of a theme style."""
    if 0 <= y < ui.h and 0 <= x < ui.w:
        try:
            ui.scr.addstr(y, x, cut(s, ui.w - x), attr)
        except curses.error:  # bottom right corner
            pass


def graph(y, x, h, w, values, top, attr=None):
    """Bars for the last w values; attr None colours them by height."""
    values = list(values)[-w:]
    for i, v in enumerate(values):
        full = min(1, v / top if top else 0) * h * 8
        if v > 0:
            full = max(1, full)  # something is never drawn as nothing
        for r in range(h):
            n = int(min(8, max(0, full - r * 8)))
            if n:
                paint(y + h - 1 - r, x + w - len(values) + i, BLOCKS[n], attr or heat((r + 0.5) / h))


def meter(y, x, w, f):
    n = round(min(1, max(0, f)) * w)
    for i in range(w):
        paint(y, x + i, "■", heat(i / w) if i < n else ui.styles["track"])


class Screen:
    """What both screens share: sampling every second, the frame, scrolling and switching."""

    title = keys = ""

    def __init__(self):
        self.last, self.top, self.rows = 0, 0, 1

    def draw(self):
        now = time.monotonic()
        if now - self.last >= 1:
            self.last = now
            self.sample()
        ui.fill(0, 0, ui.h, ui.w, "panel")
        ui.put(0, 0, f" {T(self.title)} — {os.uname().nodename}", "bar", ui.w)
        t = time.strftime(" %H:%M:%S ")
        ui.put(0, ui.w - len(t), t, "bar")
        ui.put(ui.h - 1, 0, " " + T(self.keys), "bar", ui.w)
        if ui.h < 20 or ui.w < 70:
            ui.put(2, 1, T("Window too small for QC"), "bad")
        else:
            self.body()

    def box(self, y, x, h, w, title):
        ui.frame(y, x, h, w, "frame")
        ui.put(y, x + 2, f" {cut(title, w - 6)} ", "head")

    def loop(self, k):
        if isinstance(k, Mouse):
            k = {"wheelup": "up", "wheeldown": "down"}.get(k.kind)
        if k in ("esc", "f10", "q"):
            return "quit"
        if k == "tab":
            return "next"
        self.move(
            {"up": -1, "down": 1, "pgup": -self.rows, "pgdn": self.rows, "home": -(10**6), "end": 10**6}.get(k, 0)
        )
        if k:
            self.key(k)
        return None

    def move(self, d):
        self.top = max(0, self.top + d)

    def key(self, k):
        pass


class System(Screen):
    """Processor, memory, disks and programs."""

    title = "System information"
    keys = "Tab network   Del stop program   F10 close"

    def __init__(self):
        super().__init__()
        self.model = next(
            (x.split(":", 1)[1].strip() for x in read("/proc/cpuinfo").split("\n") if x.startswith("model name")),
            os.uname().machine,
        )
        self.cpu, self.load, self.hist = {}, {}, deque(maxlen=500)
        self.ticks, self.disk = Rates(), Rates()
        self.sort, self.pid = "c", None  # the cursor follows a program, not a row
        self.procs = []

    def sample(self):
        old, self.cpu = self.cpu, cpu_times()
        self.load = {k: (b - old[k][0]) / max(1, t - old[k][1]) for k, (b, t) in self.cpu.items() if k in old}
        self.hist.append(self.load.get("cpu", 0))
        self.mem, self.temp = meminfo(), temperature()
        self.disk.update(disk_counters())
        devices = {}  # a btrfs disk is mounted in several places: show it once
        for mp, dev, _ in mounts():
            devices.setdefault(dev if dev.startswith("/") else mp, (mp, dev, LOCAL.free(mp)))
        self.mounts = list(devices.values())
        p = processes()
        self.ticks.update({k: v[2] for k, v in p.items()})
        self.procs = [(pid, n, uid, self.ticks[pid] * 100 / TICKS, mem) for pid, (n, uid, _, mem) in p.items()]
        self.order()

    def order(self):
        key = {"c": lambda p: (-p[3], -p[4]), "m": lambda p: -p[4], "n": lambda p: p[1].lower(), "p": lambda p: p[0]}
        self.procs.sort(key=key[self.sort])

    def body(self):
        h, w = ui.h - 2, ui.w
        ch = max(7, h * 2 // 5)
        self.draw_cpu(1, 0, ch, w)
        lw = max(34, w * 2 // 5)
        self.draw_memory(1 + ch, 0, h - ch, lw)
        self.draw_programs(1 + ch, lw, h - ch, w - lw)

    def draw_cpu(self, y, x, h, w):
        up = int(float(read("/proc/uptime", "0").split()[0]))
        self.box(y, x, h, w, self.model)
        t = f"{self.temp} °C  " if self.temp is not None else ""
        t += T("Load {0}").format(" ".join(read("/proc/loadavg").split()[:3])) + "  "
        t += T("Uptime {0}d {1}").format(up // 86400, f"{up // 3600 % 24}:{up // 60 % 60:02}")
        ui.put(y + h - 1, x + w - swidth(t) - 4, f" {t} ", "frame")
        cores = [k for k in self.cpu if k != "cpu"]
        rows = h - 2
        cols = min(-(-len(cores) // rows), max(1, w // 2 // 18))
        cw = 18
        gw = w - 3 - cols * cw
        graph(y + 1, x + 1, rows, gw, self.hist, 1)
        ui.put(y + 1, x + 2, f"{self.load.get('cpu', 0) * 100:3.0f}%", "head")
        for i, c in enumerate(cores[: rows * cols]):
            yy, xx = y + 1 + i % rows, x + gw + 2 + i // rows * cw
            f = self.load.get(c, 0)
            ui.put(yy, xx, f"{c[3:]:>2}", "panel")
            meter(yy, xx + 3, 8, f)
            paint(yy, xx + 12, f"{f * 100:3.0f}%", heat(f))

    def draw_memory(self, y, x, h, w):
        self.box(y, x, h, w, T("Memory") + " / " + T("Disks"))
        m, rows = self.mem, []
        total = m.get("MemTotal", 0)
        rows.append((T("Memory"), total - m.get("MemAvailable", 0), total, ""))
        if m.get("SwapTotal"):
            rows.append((T("Swap"), m["SwapTotal"] - m.get("SwapFree", 0), m["SwapTotal"], ""))
        for mp, dev, f in self.mounts:
            if f and f[1]:
                d = os.path.basename(os.path.realpath(dev))
                rows.append((mp, f[1] - f[0], f[1], f"R {human(self.disk[d, 'r'])}/s  W {human(self.disk[d, 'w'])}/s"))
        yy = y + 1
        for name, used, size, io in rows:
            if yy + 1 >= y + h - 1:
                break
            f, t = used / size if size else 0, f"{human(used)} / {human(size)}"
            ui.put(yy, x + 2, fit_mid(name, w - 5 - len(t)), "head")
            ui.put(yy, x + w - 2 - len(t), t, "panel")
            meter(yy + 1, x + 2, w - 10, f)
            paint(yy + 1, x + w - 7, f"{f * 100:4.0f}%", heat(f))
            yy += 2
            if io and yy < y + h - 1 and len(rows) * 3 <= h:
                ui.put(yy, x + 2, io, "dim", w - 4)
                yy += 1

    def draw_programs(self, y, x, h, w):
        self.box(y, x, h, w, f"{T('Programs')} ({len(self.procs)})")
        self.rows = h - 3
        i = self.index()
        self.top = max(0, min(self.top, i, len(self.procs) - self.rows))
        if i >= self.top + self.rows:
            self.top = i - self.rows + 1
        nw = w - 2 - 8 - 11 - 8 - 8 - 1
        on = {"p": 0, "n": 1, "c": 3, "m": 4}[self.sort]
        heads = [
            (f"{'PID':>7} ", 8),
            (fit(T("Program"), nw), nw),
            (fit(" " + T("User"), 11), 11),
            (f"{'CPU%':>8}", 8),
            (f"{'MEM':>8}", 8),
        ]
        xx = x + 1
        for n, (t, cw) in enumerate(heads):
            ui.put(y + 1, xx, t, "head" if n == on else "dim", cw)
            xx += cw
        for r, (pid, name, uid, cpu, mem) in enumerate(self.procs[self.top : self.top + self.rows]):
            st = "cur" if self.pid == pid else "panel"
            ui.put(
                y + 2 + r,
                x + 1,
                f"{pid:>7} {fit(clean(name), nw)} {fit(user(uid), 10)}{cpu:>8.1f}{human(mem):>8} ",
                st,
                w - 2,
            )
            if st == "panel" and cpu >= 1:
                paint(y + 2 + r, x + 1 + 8 + nw + 11, f"{cpu:>8.1f}", heat(cpu / 100))

    def index(self):
        return next((i for i, p in enumerate(self.procs) if p[0] == self.pid), 0)

    def move(self, d):
        if d and self.procs:
            i = -1 if self.pid is None else self.index()
            self.pid = self.procs[max(0, min(len(self.procs) - 1, i + d))][0]

    def key(self, k):
        if k in ("c", "m", "n", "p"):
            self.sort, self.top = k, 0
            self.order()
        elif k in ("del", "f8") and self.pid:
            name = next((p[1] for p in self.procs if p[0] == self.pid), None)
            pid = self.pid  # it stays the one asked about, whatever happens meanwhile
            if name and ask(T("Stop program"), T("Stop {0} (pid {1})?").format(clean(name), pid), danger=True) == 0:
                try:
                    os.kill(pid, signal.SIGTERM)
                except OSError as e:
                    error(e.strerror)


class Network(Screen):
    """Connections of this computer: speed, addresses and who uses them."""

    title = "Network overview"
    keys = "Tab services   ←/→ connection   F10 close"

    def __init__(self):
        super().__init__()
        self.rate, self.hist, self.total = Rates(), {}, {}
        self.sel, self.addr, self.conns, self.slow = None, {}, [], 0

    def sample(self):
        self.total = net_counters()
        self.rate.update(self.total)
        for k in self.total:
            self.hist.setdefault(k, deque(maxlen=500)).append(self.rate[k])
        if self.last - self.slow >= 5:  # addresses rarely change
            self.slow, self.addr, self.gate = self.last, addresses(), gateway()
            self.dns = [x.split()[1] for x in read("/etc/resolv.conf").split("\n") if x.startswith("nameserver ")]
        self.conns = connections()
        # Real hardware first, busiest first; the loopback last.
        self.names = sorted(
            {n for n, _ in self.total},
            key=lambda n: (n == "lo", not os.path.exists(f"/sys/class/net/{n}/device"), -self.total[n, "d"]),
        )
        if self.sel not in self.names:
            self.sel = self.names[0] if self.names else None

    @staticmethod
    def kind(n):
        p = f"/sys/class/net/{n}/"
        return (
            "wifi" if os.path.exists(p + "wireless") else T("cable") if os.path.exists(p + "device") else T("virtual")
        )

    def body(self):
        h, w = ui.h - 2, ui.w
        n = min(len(self.names), max(3, h // 4))
        self.box(1, 0, n + 3, w, T("Network connections"))
        first = max(0, self.names.index(self.sel) - n + 1) if self.sel else 0
        aw = w - 2 - 14 - 9 - 4 * 11 - 2
        ui.put(
            2,
            1,
            " "
            + fit(T("Name"), 14)
            + fit(T("Type"), 9)
            + fit(T("Address"), aw)
            + "".join(f"{t:>11}" for t in ("↓/s", "↑/s", "↓", "↑")),
            "head",
            w - 2,
        )
        for i, name in enumerate(self.names[first : first + n]):
            up = read(f"/sys/class/net/{name}/operstate").strip() != "down"
            st = "cur" if name == self.sel else "panel" if up else "dim"
            v = [
                human(self.rate[name, "d"]),
                human(self.rate[name, "u"]),
                human(self.total[name, "d"]),
                human(self.total[name, "u"]),
            ]
            ui.put(
                3 + i,
                1,
                " "
                + fit(name, 14)
                + fit(self.kind(name), 9)
                + fit(cut("  ".join(self.addr.get(name, [])) or "-", aw - 1), aw)
                + "".join(f"{t:>11}" for t in v),
                st,
                w - 2,
            )
        info = f" {T('Gateway')}: {self.gate}   DNS: {', '.join(self.dns) or '-'} "
        ui.put(n + 3, 2, cut(info, w - 4), "frame")
        y, gh = n + 4, max(5, h // 4)
        if self.sel:
            half = w // 2
            self.draw_speed(y, 0, gh, half, "d", "↓", "exec")
            self.draw_speed(y, half, gh, w - half, "u", "↑", "arch")
        self.draw_connections(y + gh, 0, h + 1 - y - gh, w)

    def draw_speed(self, y, x, h, w, way, arrow, name):
        v = self.hist[self.sel, way]
        top = max(10_000, max(list(v)[-(w - 2) :]))  # a scale that fits what is on screen
        self.box(y, x, h, w, f"{self.sel} {arrow} {human(v[-1])}/s")
        t = f" max {human(top)}/s "
        ui.put(y, x + w - len(t) - 2, t, "frame")
        graph(y + 1, x + 1, h - 2, w - 2, v, top, ui.styles[name])

    def draw_connections(self, y, x, h, w):
        self.box(y, x, h, w, f"{T('Open connections and listening ports')} ({len(self.conns)})")
        self.rows = h - 3
        self.top = max(0, min(self.top, len(self.conns) - self.rows))
        aw = (w - 2 - 7 - 13) // 3
        ui.put(
            y + 1,
            1,
            " "
            + fit(T("Type"), 6)
            + fit(T("Local"), aw)
            + fit(T("Remote"), aw)
            + fit(T("State"), 13)
            + fit(T("Program"), aw),
            "head",
            w - 2,
        )
        for r, (proto, a, b, state, who) in enumerate(self.conns[self.top : self.top + self.rows]):
            st = "exec" if state == "ESTABLISHED" else "panel" if state == "LISTEN" else "dim"
            ui.put(
                y + 2 + r,
                1,
                " "
                + fit(proto, 6)
                + fit(cut(a, aw - 1), aw)
                + fit(cut(b, aw - 1), aw)
                + fit(state, 13)
                + fit(clean(who) or "-", aw),
                st,
                w - 2,
            )

    def key(self, k):
        if k in ("left", "right") and self.sel:
            i = self.names.index(self.sel) + (1 if k == "right" else -1)
            self.sel = self.names[i % len(self.names)]


def parse_units(text, own):
    """systemctl's JSON as [(rank, name, state, description, own)]; failed ones have rank 0."""
    out = []
    for u in json.loads(text or "[]"):
        rank = 0 if "failed" in (u["active"], u["sub"]) else 2 if u["sub"] == "running" else 3
        rank = 1 if u["active"] in ("activating", "reloading", "deactivating") else rank
        out.append((rank, u["unit"].removesuffix(".service"), u["sub"], u.get("description") or "", own))
    return out


class Services(Screen):
    """Services of systemd, the failed ones first, with the log of the chosen one below.

    systemctl and journalctl can be slow, so a thread reads them and the screen shows the
    latest answer. This screen only looks; starting and stopping is done with systemctl.
    """

    title = "Services and log"
    keys = "Tab system   Enter whole log   E errors   F10 close"

    def __init__(self):
        super().__init__()
        self.units, self.sel, self.log = None, None, ("", [])
        self.reading, self.read_at = False, 0

    def sample(self):
        if not self.reading and time.monotonic() - self.read_at > 5:
            self.start()

    def start(self):
        self.reading = True
        threading.Thread(target=self.fetch, daemon=True).start()

    @staticmethod
    def output(*cmd):
        """What a command prints; its error message if that is all there is."""
        try:
            r = subprocess.run(cmd, capture_output=True, stdin=subprocess.DEVNULL, timeout=20)
            return (r.stdout.strip() or r.stderr.strip()).decode("utf-8", "replace")
        except (OSError, subprocess.SubprocessError) as e:
            return str(e)

    def journal(self, unit, lines):
        scope = ["--user"] if unit[4] else []
        return self.output("journalctl", *scope, "-u", unit[1], "-b", "-n", str(lines), "--no-pager", "-o", "short")

    def fetch(self):
        try:
            units = []
            for own in (False, True):
                scope = ["--user"] if own else []
                cmd = ["systemctl", *scope, "list-units", "--type=service", "--output=json", "--no-pager"]
                try:
                    units += parse_units(self.output(*cmd), own)
                except (ValueError, KeyError, TypeError):
                    pass  # no systemd, or not for this user
            self.units = sorted(units, key=lambda u: (u[0], u[1].lower()))
            if self.units:
                unit = self.unit()
                self.log = (self.id(unit), clean_lines(self.journal(unit, 200)))
        finally:
            self.read_at, self.reading = time.monotonic(), False

    @staticmethod
    def id(unit):
        return unit[1], unit[4]

    def unit(self):
        """The chosen service; it stays the same one when the list changes."""
        return next((u for u in self.units if self.id(u) == self.sel), self.units[0])

    def move(self, d):
        if self.units and d:
            i = self.units.index(self.unit())
            self.sel = self.id(self.units[max(0, min(len(self.units) - 1, i + d))])

    def body(self):
        h, w = ui.h - 2, ui.w
        top = h // 2
        bad = sum(u[0] == 0 for u in self.units or [])
        self.box(1, 0, top, w, f"{T('Services')} ({len(self.units or [])})   {T('Failed: {0}').format(bad)}")
        self.rows = top - 3
        if not self.units:
            text = T("Reading…") if self.units is None else T("There is no systemd here.")
            return ui.put(3, 2, text, "dim", w - 4)
        unit = self.unit()
        i = self.units.index(unit)
        self.top = max(0, min(self.top, i, len(self.units) - self.rows))
        self.top = max(self.top, i - self.rows + 1)
        nw = min(36, w // 3)
        ui.put(2, 1, " " + fit(T("Name"), nw) + fit(T("State"), 12) + T("Description"), "head", w - 2)
        for r, u in enumerate(self.units[self.top : self.top + self.rows]):
            st = "cur" if u is unit else ("bad", "sel", "panel", "dim")[u[0]]
            mark = "!" if u[0] == 0 else " "  # not by colour alone
            text = mark + fit(cut(clean(u[1]), nw - 1), nw) + fit(u[2], 12) + clean(u[3])
            ui.put(3 + r, 1, text + (f" ({T('yours')})" if u[4] else ""), st, w - 2)
        self.box(1 + top, 0, h - top, w, T("Log of {0}").format(unit[1]))
        ready = self.log[0] == self.id(unit)
        if not ready and not self.reading:
            self.start()
        rows = h - top - 2
        for r, line in enumerate(self.log[1][-rows:] if ready else [T("Reading…")]):
            ui.put(2 + top + r, 1, " " + line, "text", w - 2)

    def key(self, k):
        if k == "enter" and self.units:
            unit = self.unit()
            text = busy(T("Log"), lambda task: self.journal(unit, 5000))
            if text is not None:
                view_text(T("Log of {0}").format(unit[1]), text)
        elif k in ("e", "E"):
            cmd = ["journalctl", "-b", "-p", "err", "-n", "5000", "--no-pager", "-o", "short"]
            text = busy(T("Log"), lambda task: self.output(*cmd))
            if text is not None:
                view_text(T("Errors since this computer started"), text)


def clean_lines(text):
    return [clean(line) for line in text.split("\n")]


def user(uid):
    try:
        return pwd.getpwuid(uid)[0]
    except KeyError:
        return str(uid)


def show(i=0):
    """Run the screens; Tab goes from one to the next. They keep their history until Esc."""
    screens = [System(), Network(), Services()]
    while modal(screens[i], screens[i].loop, 0.5) == "next":
        i = (i + 1) % len(screens)
