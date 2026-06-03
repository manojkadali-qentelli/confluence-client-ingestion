from __future__ import annotations

from pathlib import Path
import sys
from pkgutil import extend_path


_repo_root = Path(__file__).resolve().parents[1]
_src_root = _repo_root / "src"
_package_root = _src_root / "confluence_batch_ingestion"

if _src_root.exists() and str(_src_root) not in sys.path:
    sys.path.insert(0, str(_src_root))

__path__ = extend_path(__path__, __name__)
if _package_root.exists():
    package_root_str = str(_package_root)
    if package_root_str not in __path__:
        __path__.append(package_root_str)
