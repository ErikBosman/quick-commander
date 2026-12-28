"""Live overview of the computer (processor, memory, disks, programs) and of the network.

Everything comes straight from /proc and /sys, so no extra packages are needed. The
kernel mostly offers counters that only ever go up; each second they are read again
and the difference with the previous reading is the speed shown on screen.

The module has three layers:

  measuring   functions such as cpu_times() and connections() that read one source and
              return plain dictionaries and lists; Rates turns counters into speeds
  drawing     graph() and meter() draw bars, heat() chooses their colour
  screens     System, Network and Services, which share the class Screen

The main program only calls show(), with the number of the screen to begin with. Tab goes
round the three screens. Measuring is kept apart from drawing, so that it can be tested
without a terminal.

System and Network measure in the same thread that draws, because reading /proc is fast.
Services needs the commands systemctl and journalctl, which can take seconds, and
therefore reads in a thread of its own.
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
from .widgets import ask, busy, command, error, modal

# Index 0 to 8: a character cell filled from the bottom for that many eighths. graph()
# uses them to draw bars with eight steps in every row of the screen.
BLOCKS = " ▁▂▃▄▅▆▇█"
# Clock ticks per second (usually 100): the unit of the processor times in /proc/stat and
# /proc/<pid>/stat.
TICKS = os.sysconf("SC_CLK_TCK")
# Bytes in a memory page (often 4096): the unit of the memory use in /proc/<pid>/stat.
PAGE = os.sysconf("SC_PAGE_SIZE")


def read(path, default=""):
    """Contents of a small text file such as those in /proc and /sys, or default if that fails.

    The files of a process can disappear between listing and opening them, and a file in
    /sys may not exist on this computer. Callers then get an empty text, which most of
    their loops handle without a special case. Bytes that are not UTF-8 are replaced,
    because a program may give itself any name.
    """
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            return f.read()
    except OSError:
        return default


# ---------------------------------------------------------------- measuring


class Rates:
    """Turns counters into speeds per second.

    Give update() a dictionary with the counters of this moment; after that rates[key] is
    the speed of that counter between the last two updates. A key can be anything that
    fits in a dictionary: a pid, or a tuple such as (device, "r").

      old  the counters of the previous update
      t    the time of that update, on the monotonic clock
      now  {key: speed per second}, the outcome of the last update
    """

    def __init__(self):
        """Start without a previous reading, so the first update() gives no speeds yet."""
        self.old, self.t, self.now = {}, 0, {}

    def update(self, counters):
        """Take a new reading; counters is {key: number that only goes up}.

        The real time between two readings is measured, because the screen does not
        refresh after exactly one second. The monotonic clock is used since the normal
        clock can be set back or forward. The dictionary itself is kept until the next
        update, not a copy of it.
        """
        t = time.monotonic()
        dt = t - self.t
        # A key without a previous value (a new process, a disk just connected) gets no
        # speed yet. max(0, ...) is for a counter that starts again, for example when a pid
        # or a device name is used anew: the difference would be negative.
        self.now = {k: max(0, v - self.old[k]) / dt for k, v in counters.items() if k in self.old and dt > 0}
        self.old, self.t = counters, t

    def __getitem__(self, k):
        """Speed of counter k per second; 0 for one that is unknown or has been read only once."""
        return self.now.get(k, 0)


def cpu_times():
    """{"cpu": (busy, total), "cpu0": ...} in clock ticks.

    "cpu" is the sum of all cores, "cpu0" and so on are the separate cores. Both numbers
    count from the start of the computer. The use over a period is the increase of busy
    divided by the increase of total.
    """
    out = {}
    for line in read("/proc/stat").split("\n"):
        w = line.split()
        if w and w[0].startswith("cpu"):
            # Columns after the name: 0 user, 1 nice, 2 system, 3 idle, 4 iowait, 5 irq,
            # 6 softirq, 7 steal, 8 guest, 9 guest_nice. The last two are left out, because
            # the kernel already counts them in user and nice.
            v = list(map(int, w[1:9]))
            out[w[0]] = (sum(v) - v[3] - v[4], sum(v))  # everything but idle and iowait
    return out


def processes():
    """{pid: (name, uid, ticks used, bytes of memory)}

    name        the short name in the kernel, cut off at 15 characters for programs
    uid         number of the user the process runs as
    ticks used  processor time since the process started, a counter for Rates
    memory      what it has in RAM now (the resident set), shared parts included
    """
    out = {}
    # The folders in /proc with a number as name are the processes.
    for pid in filter(str.isdigit, os.listdir("/proc")):
        s = read(f"/proc/{pid}/stat")
        try:
            # The name is in brackets and may hold anything, brackets included.
            name, rest = s[s.index("(") + 1 : s.rindex(")")], s[s.rindex(")") + 2 :].split()
            # rest starts at field 3 of the file, so rest[i] is field i + 3 in the manual
            # page proc(5): 11 and 12 are utime and stime (ticks in user mode and in the
            # kernel), 21 is rss (pages in RAM). The owner of the folder is the user the
            # process runs as.
            out[int(pid)] = (name, os.stat(f"/proc/{pid}").st_uid, int(rest[11]) + int(rest[12]), int(rest[21]) * PAGE)
        except (ValueError, IndexError, OSError):
            pass  # it has just ended
    return out


def temperature():
    """Processor temperature in degrees, or None.

    Every sensor chip has a folder in /sys/class/hwmon with its name in the file "name".
    The numbers of those folders can differ from one start to the next, so the chip is
    recognised by name: coretemp (Intel), k10temp and zenpower (AMD), cpu_thermal (many
    ARM boards). temp1_input is its first sensor, in thousandths of a degree Celsius.
    """
    for h in glob.glob("/sys/class/hwmon/hwmon*"):
        if read(h + "/name").strip() in ("coretemp", "k10temp", "zenpower", "cpu_thermal"):
            t = read(h + "/temp1_input").strip()
            if t.isdigit():
                return int(t) // 1000
    return None


def meminfo():
    """/proc/meminfo as {name: bytes}, for example "MemTotal" and "MemAvailable".

    The file gives amounts in kB, which here means 1024 bytes. A few lines hold a plain
    number instead (HugePages_Total and the like); those are multiplied as well and so are
    not usable, but nothing here needs them.
    """
    m = {}
    for line in read("/proc/meminfo").split("\n"):
        k, _, v = line.partition(":")
        if v:
            m[k] = int(v.split()[0]) * 1024
    return m


def disk_counters():
    """{(device, "r" or "w"): bytes}; a sector is always 512 bytes here.

    Bytes read and written since the start of the computer, for Rates. device is the name
    the kernel uses, such as "sda1" or "dm-0". The 512 bytes are fixed in this file,
    whatever sector size the disk itself has.
    """
    out = {}
    for line in read("/proc/diskstats").split("\n"):
        # Columns: 0 and 1 device numbers, 2 name, 3 reads, 4 merged reads, 5 sectors read,
        # 6 time reading, 7 writes, 8 merged writes, 9 sectors written, then more.
        w = line.split()
        if len(w) > 9:
            out[w[2], "r"], out[w[2], "w"] = int(w[5]) * 512, int(w[9]) * 512
    return out


def net_counters():
    """{(interface, "d" or "u"): bytes}

    Bytes received ("d", down) and sent ("u", up) since the interface exists, for Rates.
    """
    out = {}
    # The first two lines are headings. After the name and a colon come 8 columns about
    # receiving and then 8 about sending; both groups start with the number of bytes.
    for line in read("/proc/net/dev").split("\n")[2:]:
        name, _, v = line.partition(":")
        w = v.split()
        if len(w) > 8:
            out[name.strip(), "d"], out[name.strip(), "u"] = int(w[0]), int(w[8])
    return out


def addresses():
    """{interface: [addresses]}

    Both IPv4 and IPv6, asked from the command "ip" with -j, which makes it print JSON.
    If that command is missing, fails or takes over 2 seconds, the result is empty and the
    screen shows "-" instead. The limit is short because this runs in the thread that
    draws the screen, which stands still in the meantime.
    """
    try:
        r = subprocess.run(["ip", "-j", "addr"], capture_output=True, timeout=2)
        return {i["ifname"]: [a["local"] for a in i.get("addr_info", []) if "local" in a] for i in json.loads(r.stdout)}
    except (OSError, ValueError, KeyError, subprocess.SubprocessError):
        return {}


def gateway():
    """Address of the IPv4 router used for everything outside the own network, or "-"."""
    # Columns of /proc/net/route: 0 interface, 1 destination, 2 gateway, then more. The
    # first line is a heading. Destination 0 is the default route. A gateway of 0 means
    # that there is no router in between, as with some VPNs, so such a line is skipped.
    for line in read("/proc/net/route").split("\n")[1:]:
        w = line.split()
        if len(w) > 2 and w[1] == "00000000" and w[2] != "00000000":
            # The hexadecimal number is the address read as an integer in the byte order of
            # this computer. "=I" (4 bytes, that same order) gives back the original bytes.
            return socket.inet_ntoa(struct.pack("=I", int(w[2], 16)))
    return "-"


# The hexadecimal state numbers in /proc/net/tcp with their usual names. These are
# technical terms that other network tools show too, so they are not translated.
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
    """ "0100007F:0050" from /proc/net/tcp as "127.0.0.1:80".

    Before the colon is the address, 8 hexadecimal digits for IPv4 or 32 for IPv6, and
    after it the port. An IPv6 address is put in brackets, since it holds colons itself.
    Port 0 means that there is no fixed port and is shown as "*".
    """
    a, port = s.split(":")
    # The kernel prints an address as numbers of 32 bits in the byte order of this computer.
    # Packing each group of 8 digits in that order gives the bytes of the address again,
    # on little endian and big endian machines alike.
    raw = b"".join(struct.pack("=I", int(a[i : i + 8], 16)) for i in range(0, len(a), 8))
    port = int(port, 16) or "*"
    if len(raw) == 4:
        return f"{socket.inet_ntop(socket.AF_INET, raw)}:{port}"
    host = socket.inet_ntop(socket.AF_INET6, raw)
    # An IPv6 socket that talks IPv4 has an address such as ::ffff:192.0.2.1; show only the
    # IPv4 part, without the 7 characters in front of it.
    return f"{host[7:]}:{port}" if host.startswith("::ffff:") else f"[{host}]:{port}"


def socket_owners():
    """{inode: "program/pid"}. Without root the kernel only shows this for your own programs.

    The lists in /proc/net give only the inode number of a socket, not the program. An open
    socket is also a link in /proc/<pid>/fd that reads "socket:[inode]", so all those links
    are read to find the owner. If several processes share a socket, only one is kept.
    """
    out = {}
    for d in glob.glob("/proc/[0-9]*/fd"):
        try:
            for fd in os.listdir(d):
                t = os.readlink(f"{d}/{fd}")
                if t.startswith("socket:["):
                    pid = d.split("/")[2]
                    # t[8:-1] is the number between the square brackets; comm holds the
                    # short name of the program.
                    out[t[8:-1]] = f"{read(f'/proc/{pid}/comm').strip()}/{pid}"
        except OSError:
            pass  # a program of another user, or one that has just ended
    return out


def connections():
    """[(protocol, local, remote, state, program)], open connections first and then listening ports.

    protocol is tcp, tcp6, udp or udp6; local and remote come from endpoint(). program is
    "name/pid", or empty if the kernel does not show it (see socket_owners). Between the
    open connections and the listening ports are those that are being set up or closed.
    """
    who, out = socket_owners(), []
    for proto in ("tcp", "tcp6", "udp", "udp6"):
        # The first line is a heading. Columns used: 1 local address, 2 remote address,
        # 3 state, 9 inode.
        for line in read(f"/proc/net/{proto}").split("\n")[1:]:
            w = line.split()
            if len(w) > 9:
                state = STATES.get(w[3], w[3])
                # UDP has no real connections. The kernel gives 01 to a socket with one
                # fixed other side; any other one takes packets from everybody, which is
                # the UDP counterpart of listening.
                if proto.startswith("udp"):
                    state = "ESTABLISHED" if w[3] == "01" else "LISTEN"
                out.append((proto, endpoint(w[1]), endpoint(w[2]), state, who.get(w[9], "")))
    # Inside each group: those with a known program first, by name, then by local address.
    rank = {"ESTABLISHED": 0, "LISTEN": 2}
    return sorted(out, key=lambda c: (rank.get(c[3], 1), c[4] == "", c[4].lower(), c[1]))


# ---------------------------------------------------------------- drawing


def heat(f):
    """Colour of the theme for a fraction of 0 to 1: quiet, busy or nearly full.

    The result is a curses attribute for paint(), not the name of a style. The limits are
    50 % and 80 %.
    """
    return ui.styles["low" if f < 0.5 else "mid" if f < 0.8 else "high"]


def paint(y, x, s, attr):
    """Like ui.put, but with a loose attribute instead of a theme style.

    y and x are the row and column, s is the text and attr the curses attribute, for
    example from heat(). Whatever falls outside the screen is left out.
    """
    if 0 <= y < ui.h and 0 <= x < ui.w:
        try:
            ui.scr.addstr(y, x, cut(s, ui.w - x), attr)
        except curses.error:  # bottom right corner
            # The character is drawn, but the cursor can't move on past the last cell and
            # curses reports that as an error.
            pass


def graph(y, x, h, w, values, top, attr=None):
    """Bars for the last w values; attr None colours them by height.

    The area is h rows by w columns with its top left corner at y, x. Every value gets one
    column, the newest at the right. top is the value that fills the full height; anything
    above it is cut off. A row has eight steps (see BLOCKS), so even a low graph shows
    small differences.
    """
    values = list(values)[-w:]
    for i, v in enumerate(values):
        # full is the height of the bar in eighths of a row.
        full = min(1, v / top if top else 0) * h * 8
        if v > 0:
            full = max(1, full)  # something is never drawn as nothing
        # From the bottom row (r = 0) upwards; n is how many eighths of this row are filled.
        for r in range(h):
            n = int(min(8, max(0, full - r * 8)))
            if n:
                # With fewer values than columns the bars stay against the right side.
                # heat() gets the middle of the row as a fraction of the height, so a high
                # bar changes colour towards its top.
                paint(y + h - 1 - r, x + w - len(values) + i, BLOCKS[n], attr or heat((r + 0.5) / h))


def meter(y, x, w, f):
    """A horizontal bar of w squares at y, x, filled for a fraction f of 0 to 1.

    Every filled square has the colour of its own position, so a long bar runs from the
    quiet colour to that of nearly full. The remaining squares get the "track" colour and
    show how long a full bar would be.
    """
    n = round(min(1, max(0, f)) * w)
    for i in range(w):
        paint(y, x + i, "■", heat(i / w) if i < n else ui.styles["track"])


class Screen:
    """What all screens share: sampling every second, the frame, scrolling and switching.

    A subclass sets title and keys, and has sample() to measure and body() to draw what is
    between the top and bottom bar. It can replace move() and key() for its own keys.
    show() runs a screen with modal(), which uses draw() and loop().

      last  when sample() last ran, on the monotonic clock; 0 means never
      top   index of the first row of the list that is on screen
      rows  how many rows of the list fit; set while drawing, and the step of PgUp and PgDn
    """

    # Texts of the top and the bottom bar, in English; draw() translates them.
    title = keys = ""

    def __init__(self):
        """Begin at the top of the list; last = 0 makes the first draw() measure at once."""
        self.last, self.top, self.rows = 0, 0, 1

    def draw(self):
        """Draw the whole screen, after measuring again if the last time was a second ago.

        The time is checked here because the screen can be drawn more often than once a
        second, for example after a key. Measuring each time would give speeds over very
        short periods and extra bars in the graphs. As sample() runs before the first
        body(), body() can use everything that sample() sets.
        """
        now = time.monotonic()
        if now - self.last >= 1:
            self.last = now
            self.sample()
        ui.fill(0, 0, ui.h, ui.w, "panel")
        ui.put(0, 0, f" {T(self.title)} — {os.uname().nodename}", "bar", ui.w)
        t = time.strftime(" %H:%M:%S ")
        ui.put(0, ui.w - len(t), t, "bar")
        ui.put(ui.h - 1, 0, " " + T(self.keys), "bar", ui.w)
        # In a smaller window the parts of body() have no room below and beside each other.
        if ui.h < 20 or ui.w < 70:
            ui.put(2, 1, T("Window too small for QC"), "bad")
        else:
            self.body()

    def box(self, y, x, h, w, title):
        """A frame of h rows by w columns at y, x, with a title in its top line, cut if needed."""
        ui.frame(y, x, h, w, "frame")
        ui.put(y, x + 2, f" {cut(title, w - 6)} ", "head")

    def loop(self, k):
        """Handle one key; the function that modal() calls for each of them.

        Returns "quit" to close, "next" to go to the next screen, or None to stay. k can be
        a Mouse, of which only the wheel is used, as if it were an arrow key. Without a key
        (k is None or empty) nothing changes.
        """
        if isinstance(k, Mouse):
            k = {"wheelup": "up", "wheeldown": "down"}.get(k.kind)
        if k in ("esc", "f10", "q"):
            return "quit"
        if k == "tab":
            return "next"
        # Home and End are simply very large steps; move() and the drawing keep the result
        # inside the list. Any other key is a step of 0.
        self.move(
            {"up": -1, "down": 1, "pgup": -self.rows, "pgdn": self.rows, "home": -(10**6), "end": 10**6}.get(k, 0)
        )
        if k:
            self.key(k)
        return None

    def move(self, d):
        """Scroll the list d rows down (negative: up).

        Only the start of the list is guarded here. The end depends on the length and the
        height, so body() corrects that while drawing.
        """
        self.top = max(0, self.top + d)

    def key(self, k):
        """Any key that does not close or switch the screen; subclasses put their own keys here."""
        pass


class System(Screen):
    """Processor, memory, disks and programs.

    model        name of the processor, the title of the upper box
    cpu          the last cpu_times()
    load         use since the sample before: {"cpu": fraction of 0 to 1, "cpu0": ...}
    hist         use of the whole processor, one value for each sample, for the graph
    ticks, disk  Rates of the processor time per pid and of the bytes per disk
    mem, temp    the last meminfo() and temperature()
    mounts       [(mount point, device, (free, total) or None)], every disk once
    procs        [(pid, name, uid, processor use in %, bytes of memory)], sorted
    sort         order of procs: "c" processor, "m" memory, "n" name, "p" pid
    pid          the program the cursor is on, or None if none has been chosen yet
    """

    title = "System information"
    keys = "Tab network   Del stop program   F10 close"

    def __init__(self):
        """Read the name of the processor, which never changes, and start without measurements."""
        super().__init__()
        # The first "model name" line will do, as there is one for each core. Many ARM
        # processors have no such line; then show the architecture, such as aarch64.
        self.model = next(
            (x.split(":", 1)[1].strip() for x in read("/proc/cpuinfo").split("\n") if x.startswith("model name")),
            os.uname().machine,
        )
        # A deque with maxlen drops its oldest value by itself. 500 samples is more than
        # the number of columns in most windows.
        self.cpu, self.load, self.hist = {}, {}, deque(maxlen=500)
        self.ticks, self.disk = Rates(), Rates()
        self.sort, self.pid = "c", None  # the cursor follows a program, not a row
        self.procs = []

    def sample(self):
        """Measure everything again and work out the speeds since the previous sample."""
        old, self.cpu = self.cpu, cpu_times()
        # b and t are busy and total of now, old[k] holds those of the previous sample. The
        # first time there is no previous one and load stays empty. max(1, ...) prevents a
        # division by zero if no tick has passed.
        self.load = {k: (b - old[k][0]) / max(1, t - old[k][1]) for k, (b, t) in self.cpu.items() if k in old}
        self.hist.append(self.load.get("cpu", 0))
        self.mem, self.temp = meminfo(), temperature()
        self.disk.update(disk_counters())
        devices = {}  # a btrfs disk is mounted in several places: show it once
        for mp, dev, _ in mounts():
            # Without a device file the mount point tells them apart: a tmpfs has only a general
            # word as device, and a network disk or zfs a name that is not a path. setdefault
            # keeps the first place where a disk was found.
            devices.setdefault(dev if dev.startswith("/") else mp, (mp, dev, LOCAL.free(mp)))
        self.mounts = list(devices.values())
        p = processes()
        self.ticks.update({k: v[2] for k, v in p.items()})
        # Ticks per second divided by TICKS is the part of one core that a program uses, so
        # 100 % is one full core and a program with several threads can go above that.
        self.procs = [(pid, n, uid, self.ticks[pid] * 100 / TICKS, mem) for pid, (n, uid, _, mem) in p.items()]
        self.order()

    def order(self):
        """Sort the programs: processor (then memory) and memory from high to low, name and pid upwards."""
        key = {"c": lambda p: (-p[3], -p[4]), "m": lambda p: -p[4], "n": lambda p: p[1].lower(), "p": lambda p: p[0]}
        self.procs.sort(key=key[self.sort])

    def body(self):
        """Divide the screen: the processor above, memory and disks below it on the left, programs on the right."""
        # h is the height without the top and bottom bar, ch that of the upper box and lw
        # the width of the box at the bottom left; both get two fifths, with a minimum.
        h, w = ui.h - 2, ui.w
        ch = max(7, h * 2 // 5)
        self.draw_cpu(1, 0, ch, w)
        lw = max(34, w * 2 // 5)
        self.draw_memory(1 + ch, 0, h - ch, lw)
        self.draw_programs(1 + ch, lw, h - ch, w - lw)

    def draw_cpu(self, y, x, h, w):
        """The upper box: a graph of the whole processor on the left, a small meter per core on the right.

        The bottom line of the frame shows the temperature (if known), the load and how long
        the computer has been on.
        """
        # The first number in /proc/uptime is the time since the start in seconds. The first
        # three in /proc/loadavg are the average load over 1, 5 and 15 minutes.
        up = int(float(read("/proc/uptime", "0").split()[0]))
        self.box(y, x, h, w, self.model)
        t = f"{self.temp} °C  " if self.temp is not None else ""
        t += T("Load {0}").format(" ".join(read("/proc/loadavg").split()[:3])) + "  "
        t += T("Uptime {0}d {1}").format(up // 86400, f"{up // 3600 % 24}:{up // 60 % 60:02}")
        ui.put(y + h - 1, x + w - swidth(t) - 4, f" {t} ", "frame")
        # The meters stand in columns of `rows` high; -(-a // b) is a division rounded up.
        # They get no more than about half the width, which leaves room for the graph. Cores
        # that don't fit are not shown.
        cores = [k for k in self.cpu if k != "cpu"]
        rows = h - 2
        cols = min(-(-len(cores) // rows), max(1, w // 2 // 18))
        # Width for one core: number (2), space, meter (8), space, percentage (4), and 2
        # columns before the next one. gw is what remains for the graph.
        cw = 18
        gw = w - 3 - cols * cw
        graph(y + 1, x + 1, rows, gw, self.hist, 1)
        ui.put(y + 1, x + 2, f"{self.load.get('cpu', 0) * 100:3.0f}%", "head")
        for i, c in enumerate(cores[: rows * cols]):
            # First down the column, then on to the next one.
            yy, xx = y + 1 + i % rows, x + gw + 2 + i // rows * cw
            f = self.load.get(c, 0)
            ui.put(yy, xx, f"{c[3:]:>2}", "panel")  # "cpu12" is shown as 12
            meter(yy, xx + 3, 8, f)
            paint(yy, xx + 12, f"{f * 100:3.0f}%", heat(f))

    def draw_memory(self, y, x, h, w):
        """The box at the bottom left: memory, swap and every disk, with how full they are.

        If there is enough height, each disk also shows how fast it is being read and written.
        """
        self.box(y, x, h, w, T("Memory") + " / " + T("Disks"))
        # A row is (name, bytes in use, bytes in total, text with the disk speed or "").
        m, rows = self.mem, []
        total = m.get("MemTotal", 0)
        # MemAvailable is what programs can still get, including cache that the kernel gives
        # back when needed. With MemFree the memory would nearly always look full.
        rows.append((T("Memory"), total - m.get("MemAvailable", 0), total, ""))
        if m.get("SwapTotal"):
            rows.append((T("Swap"), m["SwapTotal"] - m.get("SwapFree", 0), m["SwapTotal"], ""))
        for mp, dev, f in self.mounts:
            # f is (free, total) in bytes, or None if that is unknown.
            if f and f[1]:
                # /dev/mapper/name is a link to a file such as /dev/dm-0, and the counters
                # are kept under the name dm-0.
                d = os.path.basename(os.path.realpath(dev))
                rows.append((mp, f[1] - f[0], f[1], f"R {human(self.disk[d, 'r'])}/s  W {human(self.disk[d, 'w'])}/s"))
        yy = y + 1
        # An item takes two lines, the name with the numbers and the meter; stop when the
        # next one would run into the bottom of the frame.
        for name, used, size, io in rows:
            if yy + 1 >= y + h - 1:
                break
            f, t = used / size if size else 0, f"{human(used)} / {human(size)}"
            ui.put(yy, x + 2, fit_mid(name, w - 5 - len(t)), "head")
            ui.put(yy, x + w - 2 - len(t), t, "panel")
            meter(yy + 1, x + 2, w - 10, f)
            paint(yy + 1, x + w - 7, f"{f * 100:4.0f}%", heat(f))
            yy += 2
            # The third line, with the speed, only if all items could have three lines.
            if io and yy < y + h - 1 and len(rows) * 3 <= h:
                ui.put(yy, x + 2, io, "dim", w - 4)
                yy += 1

    def draw_programs(self, y, x, h, w):
        """The box at the bottom right: the list of programs with the cursor on the chosen one."""
        self.box(y, x, h, w, f"{T('Programs')} ({len(self.procs)})")
        self.rows = h - 3  # without the frame and the headings
        # Keep the cursor in view: scroll up if it is above the first row or if there would
        # be empty rows at the end, and down if it is below the last row.
        i = self.index()
        self.top = max(0, min(self.top, i, len(self.procs) - self.rows))
        if i >= self.top + self.rows:
            self.top = i - self.rows + 1
        # The name gets what the rest leaves: frame 2, pid 8, user 11, processor 8, memory 8
        # and one space at the end.
        nw = w - 2 - 8 - 11 - 8 - 8 - 1
        # Number of the column the list is sorted by; its heading is lit. Column 2, the
        # user, is not something to sort by.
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
            # For a program that does something, draw the percentage once more in the colour
            # of its use, exactly over the first one. The cursor row keeps its own colour.
            if st == "panel" and cpu >= 1:
                paint(y + 2 + r, x + 1 + 8 + nw + 11, f"{cpu:>8.1f}", heat(cpu / 100))

    def index(self):
        """Position of the chosen program in the list; 0 if none is chosen or it has ended."""
        return next((i for i, p in enumerate(self.procs) if p[0] == self.pid), 0)

    def move(self, d):
        """Move the cursor d rows and remember the pid that is there.

        The list is sorted again every second. If a row were remembered, the cursor would
        keep landing on other programs, which is dangerous with Del. Before the first
        choice i is -1, so that Down goes to the first row.
        """
        if d and self.procs:
            i = -1 if self.pid is None else self.index()
            self.pid = self.procs[max(0, min(len(self.procs) - 1, i + d))][0]

    def key(self, k):
        """c, m, n and p choose the order; Del or F8 stops the chosen program after a question.

        The program gets SIGTERM, a request to stop, so it still has the chance to save and
        clean up. If it is not allowed, for example with a program of another user, the
        error is shown.
        """
        if k in ("c", "m", "n", "p"):
            self.sort, self.top = k, 0
            self.order()
        elif k in ("del", "f8") and self.pid:
            # No name means that the program has ended since it was chosen: nothing to do.
            name = next((p[1] for p in self.procs if p[0] == self.pid), None)
            pid = self.pid  # it stays the one asked about, whatever happens meanwhile
            # ask() returns the number of the chosen button; 0 is the first one, yes.
            if name and ask(T("Stop program"), T("Stop {0} (pid {1})?").format(clean(name), pid), danger=True) == 0:
                try:
                    os.kill(pid, signal.SIGTERM)
                except OSError as e:
                    error(e.strerror)


class Network(Screen):
    """Connections of this computer: speed, addresses and who uses them.

    rate   Rates of the bytes, with (interface, "d" or "u") as key
    hist   {the same keys: speeds of the past samples}, for the graphs
    total  the last net_counters()
    names  the interfaces in the order of the list
    sel    the interface under the cursor, whose graphs are shown; None if there is none
    addr   the last addresses()
    gate   the last gateway()
    dns    [addresses of the name servers]
    slow   when addr, gate and dns were last read
    conns  the last connections(), the list at the bottom
    """

    title = "Network overview"
    keys = "Tab services   ←/→ connection   F10 close"

    def __init__(self):
        """Start empty; names, gate and dns get their first value in sample()."""
        super().__init__()
        self.rate, self.hist, self.total = Rates(), {}, {}
        self.sel, self.addr, self.conns, self.slow = None, {}, [], 0

    def sample(self):
        """Measure the traffic and the connections, and every 5 seconds the settings too."""
        self.total = net_counters()
        self.rate.update(self.total)
        for k in self.total:
            self.hist.setdefault(k, deque(maxlen=500)).append(self.rate[k])
        if self.last - self.slow >= 5:  # addresses rarely change
            self.slow, self.addr, self.gate = self.last, addresses(), gateway()
            # Lines such as "nameserver 192.0.2.1". If a service on this computer passes the
            # questions on, as systemd-resolved does, this is a local address.
            self.dns = [x.split()[1] for x in read("/etc/resolv.conf").split("\n") if x.startswith("nameserver ")]
        self.conns = connections()
        # Real hardware first, busiest first; the loopback last.
        # Hardware has a link "device" in /sys/class/net/<name>, a bridge or VPN does not;
        # False sorts before True. Busiest means most bytes received in total, not the speed
        # of this moment.
        self.names = sorted(
            {n for n, _ in self.total},
            key=lambda n: (n == "lo", not os.path.exists(f"/sys/class/net/{n}/device"), -self.total[n, "d"]),
        )
        # The chosen interface can disappear, for example a USB adapter or a VPN.
        if self.sel not in self.names:
            self.sel = self.names[0] if self.names else None

    @staticmethod
    def kind(n):
        """What interface n is: wifi, cable or virtual (no hardware), as a text for the list."""
        p = f"/sys/class/net/{n}/"
        return (
            "wifi" if os.path.exists(p + "wireless") else T("cable") if os.path.exists(p + "device") else T("virtual")
        )

    def body(self):
        """Three parts below each other: the interfaces, the two graphs and the connections."""
        h, w = ui.h - 2, ui.w
        # n is the number of interfaces shown: a quarter of the height, but at least 3 if
        # there are that many. first scrolls just far enough to show the chosen one.
        n = min(len(self.names), max(3, h // 4))
        self.box(1, 0, n + 3, w, T("Network connections"))
        first = max(0, self.names.index(self.sel) - n + 1) if self.sel else 0
        # Width for the addresses: without the frame (2), name (14), type (9), four numbers
        # of 11 columns, and 2 spare columns, one of which is the space at the start.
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
            # Only "down" is shown as off: the loopback, among others, always says "unknown".
            up = read(f"/sys/class/net/{name}/operstate").strip() != "down"
            st = "cur" if name == self.sel else "panel" if up else "dim"
            # The speeds down and up, and then the totals down and up.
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
        # In the bottom line of the frame.
        info = f" {T('Gateway')}: {self.gate}   DNS: {', '.join(self.dns) or '-'} "
        ui.put(n + 3, 2, cut(info, w - 4), "frame")
        # y is the first line below the list and gh the height of the graphs; the
        # connections get everything that remains.
        y, gh = n + 4, max(5, h // 4)
        if self.sel:
            half = w // 2
            self.draw_speed(y, 0, gh, half, "d", "↓", "exec")
            self.draw_speed(y, half, gh, w - half, "u", "↑", "arch")
        self.draw_connections(y + gh, 0, h + 1 - y - gh, w)

    def draw_speed(self, y, x, h, w, way, arrow, name):
        """A graph of the chosen interface in one direction, in an area of h by w at y, x.

        way is "d" (down) or "u" (up), arrow the sign for it in the title, and name the
        theme style that gives the bars their colour. The two graphs each have one colour,
        since a high speed is not a warning the way a full disk is.
        """
        v = self.hist[self.sel, way]
        # At least 10 000 bytes a second, so that a trickle does not fill the graph.
        top = max(10_000, max(list(v)[-(w - 2) :]))  # a scale that fits what is on screen
        self.box(y, x, h, w, f"{self.sel} {arrow} {human(v[-1])}/s")
        t = f" max {human(top)}/s "
        ui.put(y, x + w - len(t) - 2, t, "frame")
        graph(y + 1, x + 1, h - 2, w - 2, v, top, ui.styles[name])

    def draw_connections(self, y, x, h, w):
        """The list of connections and listening ports, in an area of h by w at y, x.

        There is no cursor in it: the arrow keys scroll the list itself.
        """
        self.box(y, x, h, w, f"{T('Open connections and listening ports')} ({len(self.conns)})")
        self.rows = h - 3
        # Correct what move() could not check: no empty rows below the end of the list.
        self.top = max(0, min(self.top, len(self.conns) - self.rows))
        # Fixed are the frame (2), a space with the type (7) and the state (13); the two
        # addresses and the program share the rest equally.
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
            # Addresses are cut one column short, which keeps a space between the columns.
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
        """Left and Right choose another interface; after the last one comes the first again."""
        if k in ("left", "right") and self.sel:
            i = self.names.index(self.sel) + (1 if k == "right" else -1)
            self.sel = self.names[i % len(self.names)]


def parse_units(text, own):
    """systemctl's JSON as [(rank, name, state, description, own)]; failed ones have rank 0.

    text is what "systemctl list-units --output=json" prints. own is True for services of
    the user and False for those of the system, and is only passed on. rank decides the
    order and the colour on screen: 0 failed, 1 being started, reloaded or stopped, 2
    running, 3 the others, such as a service that did its work once and has "exited".

    Raises ValueError, KeyError or TypeError if the text is something else, such as an
    error message instead of JSON.
    """
    out = []
    for u in json.loads(text or "[]"):
        # active is the general state (active, failed, activating ...) and sub the detailed
        # one (running, exited, failed ...). The second line goes over the first: a service
        # that is changing state gets rank 1, whatever its detailed state is.
        rank = 0 if "failed" in (u["active"], u["sub"]) else 2 if u["sub"] == "running" else 3
        rank = 1 if u["active"] in ("activating", "reloading", "deactivating") else rank
        out.append((rank, u["unit"].removesuffix(".service"), u["sub"], u.get("description") or "", own))
    return out


class Services(Screen):
    """Services of systemd, the failed ones first, with the log of the chosen one below.

    systemctl and journalctl can be slow, so a thread reads them and the screen shows the
    latest answer. This screen only looks; starting and stopping is done with systemctl.

      units    the services as in parse_units(), sorted; None before the first answer and
               empty if there is no systemd
      sel      id() of the chosen service, or None for the first one of the list
      log      (id() of the service that the log belongs to, [lines])
      reading  True while the thread is at work, so that there is only one at a time
      read_at  when the thread last finished, on the monotonic clock

    The thread never draws. It gives units and log a complete new value in one assignment,
    so the screen never sees a list that is half filled.
    """

    title = "Services and log"
    keys = "Tab system   Enter whole log   E errors   F10 close"

    def __init__(self):
        """Nothing has been read yet; the first sample() starts the thread."""
        super().__init__()
        self.units, self.sel, self.log = None, None, ("", [])
        self.reading, self.read_at = False, 0

    def sample(self):
        """Read again if the last answer is over 5 seconds old and the thread is not at work."""
        if not self.reading and time.monotonic() - self.read_at > 5:
            self.start()

    def start(self):
        """Read the list and the log in a thread of its own; returns at once.

        reading is set here and not by the thread, so that a second call can't start
        another one before the first is under way. A daemon thread does not keep the
        program from ending.
        """
        self.reading = True
        threading.Thread(target=self.fetch, daemon=True).start()

    @staticmethod
    def output(*cmd, task=None):
        """What a command prints; its error message if that is all there is.

        If the command does not exist or takes over 20 seconds, the text of that error is
        returned, so there is always something to show. The command gets no input, so it
        can't wait for an answer or take away keys meant for this program. With the task of
        busy(), Esc stops the command.
        """
        try:
            if task:
                r = command(task, cmd, 20)
            else:
                r = subprocess.run(cmd, capture_output=True, stdin=subprocess.DEVNULL, timeout=20)
            return (r.stdout.strip() or r.stderr.strip()).decode("utf-8", "replace")
        except (OSError, subprocess.SubprocessError) as e:
            return str(e)

    def journal(self, unit, lines, task=None):
        """The last lines of the log of a service as one text; unit is a tuple of parse_units().

        The options of journalctl: --user for the log of the user's own services, -u for
        this service only (".service" is added by journalctl), -b since the computer
        started, -n the number of lines, --no-pager to print without opening a pager, and
        -o short for the usual layout with time and program. task: see output().
        """
        scope = ["--user"] if unit[4] else []
        cmd = ["journalctl", *scope, "-u", unit[1], "-b", "-n", str(lines), "--no-pager", "-o", "short"]
        return self.output(*cmd, task=task)

    def fetch(self):
        """Read the services of the system and of the user, then the log of the chosen one.

        This is what the thread runs.
        """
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
                # The user may choose another service while the log is being read. That is
                # why the log is kept together with the service it belongs to: body() sees
                # the difference and has it read again.
                unit = self.unit(self.units)
                self.log = (self.id(unit), clean_lines(self.journal(unit, 200)))
        finally:
            # Also after an unexpected error: if reading stayed True, nothing would ever be
            # read again. read_at is set first, so sample() never sees an old time.
            self.read_at, self.reading = time.monotonic(), False

    @staticmethod
    def id(unit):
        """(name, own) of a service: the system and the user can both have one with the same name."""
        return unit[1], unit[4]

    def unit(self, units):
        """The chosen service; it stays the same one when the list changes.

        units is the list to look in. The thread can replace self.units at any moment, so whoever
        needs the place in the list as well takes the list once and passes it on. If nothing is
        chosen or the chosen one has gone, it is the first of the list. The list must not be empty.
        """
        return next((u for u in units if self.id(u) == self.sel), units[0])

    def move(self, d):
        """Choose the service d rows further, and remember which service that is."""
        units = self.units
        if units and d:
            i = units.index(self.unit(units))
            self.sel = self.id(units[max(0, min(len(units) - 1, i + d))])

    def body(self):
        """The list of services in the upper half, the log of the chosen one in the lower half."""
        h, w = ui.h - 2, ui.w
        top = h // 2
        units = self.units
        bad = sum(u[0] == 0 for u in units or [])
        self.box(1, 0, top, w, f"{T('Services')} ({len(units or [])})   {T('Failed: {0}').format(bad)}")
        self.rows = top - 3  # without the frame and the headings
        if not units:
            text = T("Reading…") if units is None else T("There is no systemd here.")
            return ui.put(3, 2, text, "dim", w - 4)
        # Keep the chosen service in view: the first line scrolls up if it is above the
        # first row or if there would be empty rows at the end, the second scrolls down if
        # it is below the last row.
        unit = self.unit(units)
        i = units.index(unit)
        self.top = max(0, min(self.top, i, len(units) - self.rows))
        self.top = max(self.top, i - self.rows + 1)
        nw = min(36, w // 3)  # width of the name
        ui.put(2, 1, " " + fit(T("Name"), nw) + fit(T("State"), 12) + T("Description"), "head", w - 2)
        for r, u in enumerate(units[self.top : self.top + self.rows]):
            # The four styles belong to rank 0 to 3.
            st = "cur" if u is unit else ("bad", "sel", "panel", "dim")[u[0]]
            mark = "!" if u[0] == 0 else " "  # not by colour alone
            text = mark + fit(cut(clean(u[1]), nw - 1), nw) + fit(u[2], 12) + clean(u[3])
            ui.put(3 + r, 1, text + (f" ({T('yours')})" if u[4] else ""), st, w - 2)
        self.box(1 + top, 0, h - top, w, T("Log of {0}").format(unit[1]))
        # After choosing another service the log is still that of the previous one. Then
        # don't wait for the next 5 seconds. If the thread is at work, a later redraw gets
        # here again and starts it then.
        ready = self.log[0] == self.id(unit)
        if not ready and not self.reading:
            self.start()
        # The newest lines are at the end, so show as many of those as fit.
        rows = h - top - 2
        for r, line in enumerate(self.log[1][-rows:] if ready else [T("Reading…")]):
            ui.put(2 + top + r, 1, " " + line, "text", w - 2)

    def key(self, k):
        """Enter opens a longer log of the chosen service, E the errors of the whole computer.

        Both show at most 5000 lines, in the viewer. busy() gives None after Esc, or after an
        unexpected error, which it has then shown itself; then nothing is opened.
        """
        if k == "enter" and self.units:
            unit = self.unit(self.units)
            text = busy(T("Log"), lambda task: self.journal(unit, 5000, task))
            if text is not None:
                view_text(T("Log of {0}").format(unit[1]), text)
        elif k in ("e", "E"):
            # -p err: messages with the priority "error" and everything more serious.
            cmd = ["journalctl", "-b", "-p", "err", "-n", "5000", "--no-pager", "-o", "short"]
            text = busy(T("Log"), lambda task: self.output(*cmd, task=task))
            if text is not None:
                view_text(T("Errors since this computer started"), text)


def clean_lines(text):
    """The lines of a text, made safe to draw: a log can hold control characters."""
    return [clean(line) for line in text.split("\n")]


def user(uid):
    """Login name for a user number, or the number itself if this computer has no such user.

    The latter happens for example with programs in a container, which can have user
    numbers of their own.
    """
    try:
        return pwd.getpwuid(uid)[0]
    except KeyError:
        return str(uid)


def show(i=0):
    """Run the screens; Tab goes from one to the next. They keep their history until Esc.

    i is the screen to begin with: 0 system, 1 network, 2 services. The 0.5 makes modal()
    come back twice a second even without a key, which keeps the clock and the
    measurements going. A screen that is not visible does not measure; its first speeds
    after returning are averages over the time it was away.
    """
    screens = [System(), Network(), Services()]
    while modal(screens[i], screens[i].loop, 0.5) == "next":
        i = (i + 1) % len(screens)
