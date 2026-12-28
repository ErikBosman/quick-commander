"""Screensaver: the starry sky from the Norton Commander, and warp speed."""

import curses
import math
import random
import time

from .term import ui

KINDS = [("stars", "Starry sky (Norton)"), ("warp", "Warp speed"), ("mix", "Alternating"), ("off", "Off")]


def _attrs(codes, fallback):
    return [ui._attr(c, "black") if c else 0 for c in (codes if curses.COLORS >= 256 else fallback)]


def _put(y, x, s, a):
    if 0 <= y < ui.h and 0 <= x < ui.w:
        try:
            ui.scr.addstr(y, x, s[: ui.w - x], a)
        except curses.error:
            pass


class Stars:
    """Stars that light up, shine and fade again."""

    LIFE = [("·", 0), ("∙", 1), ("•", 2), ("*", 3), ("*", 3), ("•", 2), ("∙", 1), ("·", 0)]

    def __init__(self):
        self.a = _attrs(["dgrey", "grey", "lcyan", "white"], ["dgrey", "grey", "lcyan", "white"])
        self.warm = _attrs(["yellow", "lred", "lblue"], ["yellow", "lred", "lblue"])
        self.sky, self.live = {}, []
        self.meteor = None

    def frame(self, t):
        want = ui.h * ui.w // 90
        while len(self.sky) < want:  # fixed, faint background
            self.sky[random.randrange(ui.h), random.randrange(ui.w)] = random.random() * 6
        for (y, x), ph in self.sky.items():
            _put(y, x, "·", self.a[1 if math.sin(t * 1.3 + ph) > 0.75 else 0])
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
        if self.meteor is None and random.random() < 0.006:
            self.meteor = [random.uniform(0, ui.h / 3), random.uniform(0, ui.w * 0.7), t]
        if self.meteor:
            y, x, t0 = self.meteor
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
    """Flying through the stars."""

    def __init__(self):
        self.a = _attrs(["dgrey", "grey", "lcyan", "white"], ["dgrey", "grey", "lcyan", "white"])
        self.s, self.t = [], None

    def frame(self, t):
        dt = min(0.2, t - self.t) if self.t else 0.04
        self.t = t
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
            b = min(3, int((1 - s[2]) * 4.4))
            if b == 3:
                _put(int(cy + s[1] / (z0 + 0.05) * cy * 0.6), int(cx + s[0] / (z0 + 0.05) * cx * 0.6), "·", self.a[1])
            _put(int(y), int(x), "··•*"[b], self.a[b])


CLASSES = {"stars": Stars, "warp": Warp}


def run(kind="stars"):
    """Runs until a key or mouse click."""
    pick = list(CLASSES.values())
    mix = kind not in CLASSES
    show, since = random.choice(pick)() if mix else CLASSES[kind](), time.monotonic()
    black = ui._attr("white", "black")
    try:
        curses.curs_set(0)
    except curses.error:
        pass
    ui.scr.bkgdset(" ", black)
    try:
        while True:
            t = time.monotonic()
            if mix and t - since > 60:
                show, since = random.choice([c for c in pick if type(show) is not c])(), t
            ui.scr.erase()
            show.frame(t)
            # a clock that drifts slowly, so nothing burns in
            clock = time.strftime("%H:%M")
            _put(
                int((math.sin(t / 47) + 1) / 2 * (ui.h - 1)),
                int((math.sin(t / 31) + 1) / 2 * (ui.w - 6)),
                clock,
                ui._attr("dgrey", "black"),
            )
            ui.scr.refresh()
            k = ui.getkey(0.05)
            if k == "resize":
                show = type(show)()
            elif k is not None and getattr(k, "kind", "down") not in ("up", "drag"):
                return
    finally:
        ui.scr.bkgdset(" ", 0)
        ui.scr.clearok(True)
