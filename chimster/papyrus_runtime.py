"""Compatibility import; implementation lives in the bundled scripts plugin."""
import sys as _sys
from .native_plugins.scripts import papyrus_runtime as _implementation
_sys.modules[__name__] = _implementation
