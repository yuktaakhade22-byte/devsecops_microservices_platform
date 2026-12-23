"""Import path setup when running a service from services/<name>/main.py."""

from __future__ import annotations

import sys
from pathlib import Path


def install_repo_root(service_main_file: str) -> Path:
    root = Path(service_main_file).resolve().parents[2]
    root_str = str(root)
    if root_str not in sys.path:
        sys.path.insert(0, root_str)
    return root