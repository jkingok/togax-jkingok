"""Run every test on Toga's dummy backend.

Selected before any test imports Toga, so widgets are made without a real
platform.
"""

from __future__ import annotations

import os

os.environ["TOGA_BACKEND"] = "toga_dummy"
