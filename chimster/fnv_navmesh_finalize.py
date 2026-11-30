"""Compatibility import; implementation lives in the bundled navigation plugin."""
import sys as _sys
from .native_plugins.navigation import fnv_navmesh_finalize as _implementation
_sys.modules[__name__] = _implementation
