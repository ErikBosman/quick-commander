"""Remembers visited folders, so that a few letters are enough to jump back.

Folders are ranked by how often and how recently you were there. A folder you use
daily stays on top, while one you saw once sinks away by itself. This is used by the list
of visited folders (Alt+F8) and by `cd word` on the command line.
"""

import time

# How many folders are remembered at most.
LIMIT = 500


class Visits:
    """The visited folders, with for each one how often and when it was last used."""

    def __init__(self, data=None):
        """data: the contents of an earlier `d`, as read from state.json, or None.

        Everything is converted, because the file may have been edited by hand. A wrong type
        raises an exception here, at the start, instead of somewhere later in the program; app.py
        catches that and begins with an empty list.
        """
        self.d = {}  # path -> [number of visits, time of the last one]
        for p, v in (data or {}).items():
            self.d[str(p)] = [float(v[0]), float(v[1])]

    def add(self, path):
        """Count one more visit to this folder.

        Above LIMIT the folder with the lowest score is dropped, so the file with settings
        cannot keep growing.
        """
        n = self.d.get(path, (0, 0))[0]
        self.d[path] = [n + 1, time.time()]
        if len(self.d) > LIMIT:
            del self.d[min(self.d, key=self.score)]

    def score(self, path):
        """How useful this folder is likely to be; higher is better.

        The number of visits is multiplied by a factor for how long ago the last one was: 4 within
        an hour, 2 within a day, a half within a week, and a quarter after that. So a folder used
        often in the past still beats one that was seen once today, but not one in steady use.
        """
        n, t = self.d[path]
        age = time.time() - t
        return n * (4 if age < 3600 else 2 if age < 86400 else 0.5 if age < 7 * 86400 else 0.25)

    def ranked(self, skip=None):
        """All folders, the best first. skip: leave this one out, normally the folder you are already in."""
        return sorted((p for p in self.d if p != skip), key=self.score, reverse=True)

    def find(self, words, skip=None):
        """Best folder with all words in its path, the last one in its own name; or None.

        The rule about the last word is what makes `cd proj` go to /work/project, and not to
        /work/project/docs, which also has "proj" in its path. Capitals make no difference.
        Without words there is nothing to find.
        """
        if not words:
            return None
        words = [w.lower() for w in words]
        for p in self.ranked(skip):
            low = p.lower()
            if all(w in low for w in words) and words[-1] in low.rpartition("/")[2]:
                return p
        return None
