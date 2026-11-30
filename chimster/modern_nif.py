"""Compatibility import; implementation lives in the bundled NIF plugin."""
import sys as _sys
from .native_plugins.nif import modern_nif as _implementation
_sys.modules[__name__] = _implementation
