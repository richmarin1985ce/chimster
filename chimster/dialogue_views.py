"""Compatibility import; implementation lives in the bundled interface plugin."""
import sys as _sys
from .native_plugins.interface import dialogue_views as _implementation
_sys.modules[__name__] = _implementation
