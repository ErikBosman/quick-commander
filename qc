#!/usr/bin/python3
"""Launcher for QuickCommander."""
import os
import sys

here = os.path.dirname(os.path.realpath(__file__))
for lib in (here, os.path.join(os.path.dirname(here), "share", "qc")):
    if os.path.isdir(os.path.join(lib, "qclib")):
        sys.path[0] = lib
        break
from qclib.app import main  # noqa: E402

sys.exit(main())
