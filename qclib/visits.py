"""Remembers visited folders, so that a few letters are enough to jump back.

Folders are ranked by how often and how recently you were there. A folder you use
daily stays on top, while one you saw once sinks away by itself.
"""

import time

LIMIT = 500


class Visits:
    def __init__(self, data=None):
        self.d = {}  # path -> [number of visits, time of the last one]
        for p, v in (data or {}).items():
            self.d[str(p)] = [float(v[0]), float(v[1])]

    def add(self, path):
        n = self.d.get(path, (0, 0))[0]
        self.d[path] = [n + 1, time.time()]
        if len(self.d) > LIMIT:
            del self.d[min(self.d, key=self.score)]

    def score(self, path):
        n, t = self.d[path]
        age = time.time() - t
        return n * (4 if age < 3600 else 2 if age < 86400 else 0.5 if age < 7 * 86400 else 0.25)

    def ranked(self, skip=None):
        return sorted((p for p in self.d if p != skip), key=self.score, reverse=True)

    def find(self, words, skip=None):
        """Best folder with all words in its path, the last one in its own name; or None."""
        words = [w.lower() for w in words]
        for p in self.ranked(skip):
            low = p.lower()
            if all(w in low for w in words) and words[-1] in low.rpartition("/")[2]:
                return p
        return None
