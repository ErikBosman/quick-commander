"""Screensaver: the starry sky from the Norton Commander, and warp speed.

Each kind is a class with a method frame(t), which draws one picture for the time t, in
seconds. run() clears the screen, calls frame() about twenty times a second and stops at
the first key or click. All movement is calculated from the time and not from the number of
pictures, so the speed is the same on a slow connection. Only the chance that a new star or meteor
appears is per picture.
"""

import curses
import math
import random
import time

from .term import ui

# (name in the settings, text in the menu). "mix" and "off" have no class of their own.
KINDS = [("stars", "Starry sky (Norton)"), ("warp", "Warp speed"), ("mix", "Alternating"), ("off", "Off")]


def _attrs(codes, fallback):
    """Turn colour names into the attributes that curses wants, on a black background.

    codes is for terminals with 256 colours, fallback for those with fewer. The two are the
    same at present, but keep the choice open.
    """
    return [ui._attr(c, "black") if c else 0 for c in (codes if curses.COLORS >= 256 else fallback)]


def _put(y, x, s, a):
    """Write s at row y, column x, cut off at the right edge.

    Unlike ui.put() it takes an attribute instead of a style name, as these colours are not
    part of the theme. Positions outside the screen are normal here, because a meteor flies off it.
    curses also raises an error after writing the very last cell of the screen, since the
    cursor cannot move on from there; the character is on the screen by then, so that is ignored.
    """
    if 0 <= y < ui.h and 0 <= x < ui.w:
        try:
            ui.scr.addstr(y, x, s[: ui.w - x], a)
        except curses.error:
            pass


class Stars:
    """A still, faint sky in which some stars light up, shine and fade again, with now and then a meteor."""

    # The life of a star: (character, brightness 0-3) for each step, from faint to bright and back.
    LIFE = [("·", 0), ("∙", 1), ("•", 2), ("*", 3), ("*", 3), ("•", 2), ("∙", 1), ("·", 0)]

    def __init__(self):
        """sky: {(y, x): phase} of the faint background stars; the phase makes them twinkle apart.
        live: stars that are lighting up, each a list [y, x, start time, seconds per step, colour
        or None]. meteor: [y, x, start time] or None.
        """
        self.a = _attrs(["dgrey", "grey", "lcyan", "white"], ["dgrey", "grey", "lcyan", "white"])
        self.warm = _attrs(["yellow", "lred", "lblue"], ["yellow", "lred", "lblue"])
        self.sky, self.live = {}, []
        self.meteor = None

    def frame(self, t):
        """Draw the sky at time t.

        The number of stars follows the size of the window: one for each 90 cells.
        """
        want = ui.h * ui.w // 90
        while len(self.sky) < want:  # fixed, faint background
            self.sky[random.randrange(ui.h), random.randrange(ui.w)] = random.random() * 6
        for (y, x), ph in self.sky.items():
            # Every star follows its own sine wave and is a little brighter only near the top of it.
            _put(y, x, "·", self.a[1 if math.sin(t * 1.3 + ph) > 0.75 else 0])
        # At most a third as many bright stars; the chance of 0.7 per picture lets them appear one by one.
        # One in four gets a warm or blue tint.
        if len(self.live) < want // 3 and random.random() < 0.7:
            self.live.append(
                [
                    random.randrange(ui.h),
                    random.randrange(ui.w),
                    t,
                    random.uniform(0.12, 0.35),
                    random.choice(self.warm) if random.random() < 0.25 else None,
                ]
            )
        for s in self.live[:]:
            i = int((t - s[2]) / s[3])
            if i >= len(self.LIFE):
                self.live.remove(s)
                continue
            ch, b = self.LIFE[i]
            _put(s[0], s[1], ch, s[4] if s[4] and b >= 2 else self.a[b])
        # At 20 pictures a second this is a meteor about every eight seconds, starting at the upper left.
        if self.meteor is None and random.random() < 0.006:
            self.meteor = [random.uniform(0, ui.h / 3), random.uniform(0, ui.w * 0.7), t]
        if self.meteor:
            y, x, t0 = self.meteor
            # The head has flown d columns by now. It is the first of nine pieces; each next one is 1.6 columns
            # further back, and towards the end they get fainter. It drops 0.28 row per column, as cells are
            # about twice as high as they are wide.
            d = (t - t0) * 45
            for i in range(9):
                p = d - i * 1.6
                if p > 0:
                    _put(
                        int(y + p * 0.28),
                        int(x + p),
                        "*" if i == 0 else "=" if i < 3 else "-",
                        self.a[3 if i < 2 else 2 if i < 4 else 1 if i < 6 else 0],
                    )
            if d > ui.w:
                self.meteor = None


class Warp:
    """Flying through the stars.

    Every star has a place in space: [x, y, z] with x and y from -1 to 1, and z the distance,
    from 1 (far) to 0 (at the eye). Dividing x and y by z gives the perspective: stars that come
    closer move outwards, faster and faster.
    """

    def __init__(self):
        """s: the stars. t: time of the previous picture, or None before the first one."""
        self.a = _attrs(["dgrey", "grey", "lcyan", "white"], ["dgrey", "grey", "lcyan", "white"])
        self.s, self.t = [], None

    def frame(self, t):
        """Move all stars closer and draw them.

        A star that passes the eye or leaves the screen starts again far away, at a random place.
        """
        # Seconds since the last picture. The maximum prevents a jump after the program stood still.
        dt = min(0.2, t - self.t) if self.t else 0.04
        self.t = t
        # One star for each 22 cells.
        while len(self.s) < ui.h * ui.w // 22:
            self.s.append([random.uniform(-1, 1), random.uniform(-1, 1), random.uniform(0.15, 1)])
        cx, cy = ui.w / 2, ui.h / 2
        for s in self.s:
            z0 = s[2]
            s[2] -= dt * 0.35
            if s[2] <= 0.04:
                s[:] = [random.uniform(-1, 1), random.uniform(-1, 1), 1]
                continue
            x, y = cx + s[0] / s[2] * cx * 0.6, cy + s[1] / s[2] * cy * 0.6
            if not (0 <= x < ui.w and 0 <= y < ui.h):
                s[:] = [random.uniform(-1, 1), random.uniform(-1, 1), 1]
                continue
            # Brightness 0-3: closer is brighter. The brightest leave a faint dot where they just were, which
            # looks like a streak.
            b = min(3, int((1 - s[2]) * 4.4))
            if b == 3:
                _put(int(cy + s[1] / (z0 + 0.05) * cy * 0.6), int(cx + s[0] / (z0 + 0.05) * cx * 0.6), "·", self.a[1])
            _put(int(y), int(x), "··•*"[b], self.a[b])


CLASSES = {"stars": Stars, "warp": Warp}


def run(kind="stars"):
    """Show the screensaver until a key is pressed, or a mouse button or the wheel is used.

    kind: "stars" or "warp". Anything else, such as "mix", takes turns, changing every minute.
    Afterwards the whole screen is redrawn by the caller; clearok() makes sure that nothing of
    the stars stays behind.
    """
    # show: the screensaver now running. since: when it started, for taking turns.
    pick = list(CLASSES.values())
    mix = kind not in CLASSES
    show, since = random.choice(pick)() if mix else CLASSES[kind](), time.monotonic()
    black = ui._attr("white", "black")
    try:
        curses.curs_set(0)
    except curses.error:
        pass
    # erase() fills the screen with this background; otherwise it would be the terminal's own, which can be
    # any colour. (The themes don't need this, because every layer fills its own part of the screen.)
    ui.scr.bkgdset(" ", black)
    try:
        while True:
            t = time.monotonic()
            if mix and t - since > 60:
                show, since = random.choice([c for c in pick if type(show) is not c])(), t
            ui.scr.erase()
            show.frame(t)
            # A clock that drifts slowly, so nothing burns in. The two periods do not fit together, so it
            # takes a different path each time.
            clock = time.strftime("%H:%M")
            _put(
                int((math.sin(t / 47) + 1) / 2 * (ui.h - 1)),
                int((math.sin(t / 31) + 1) / 2 * (ui.w - 6)),
                clock,
                ui._attr("dgrey", "black"),
            )
            ui.scr.refresh()
            # Wait at most 0.05 second for a key, which also sets the pace. After resizing, the class starts
            # again for the new size. Releasing a button or moving the mouse does not wake it up: the
            # release may belong to the click that started it.
            k = ui.getkey(0.05)
            if k == "resize":
                show = type(show)()
            elif k is not None and getattr(k, "kind", "down") not in ("up", "drag"):
                return
    finally:
        ui.scr.bkgdset(" ", 0)
        ui.scr.clearok(True)
