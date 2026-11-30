"""Compatibility import; implementation lives in the bundled nif plugin."""
import sys as _sys
from .native_plugins.nif import fo4_collision as _implementation
_sys.modules[__name__] = _implementation
