"""Compatibility import; implementation lives in the bundled vegetation plugin."""
import sys as _sys
from .native_plugins.vegetation import speedtree_mesh as _implementation
_sys.modules[__name__] = _implementation
