#!/usr/bin/python3
"""Launcher for QuickCommander.

This small file is what `qc` starts. It finds the folder with the modules (qclib), tells
Python to look there, and hands over to main() in qclib/app.py. When installing, install.sh
copies it and changes the first line to the Python that was chosen.
"""

import os
import sys

# Follow links, so that a link to this file from another folder works as well. Then look in the
# two places where qclib can be: next to this file (the downloaded folder), or in ../share/qc
# (installed: ~/.local/bin/qc and ~/.local/share/qc/qclib).
here = os.path.dirname(os.path.realpath(__file__))
for lib in (here, os.path.join(os.path.dirname(here), "share", "qc")):
    if os.path.isdir(os.path.join(lib, "qclib")):
        # The first place where Python looks is the folder of this file. Replacing it, instead of
        # adding one, keeps other scripts in ~/.local/bin from being imported by accident.
        sys.path[0] = lib
        break
from qclib.app import main  # noqa: E402

sys.exit(main())
