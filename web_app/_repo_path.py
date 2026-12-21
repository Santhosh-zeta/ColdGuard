"""
Put the repository root on ``sys.path``.

``streamlit run web_app/app.py`` only adds ``web_app/`` itself to the path, so
``core`` and ``web_app.*`` would not be importable. ``app.py`` imports this
module first; keeping the side effect here keeps every import in ``app.py``
at the top of the file.
"""

from __future__ import annotations

import os
import sys

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)
