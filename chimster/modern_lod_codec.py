"""Compatibility import; implementation lives in the bundled nif plugin."""
import sys as _sys
from .native_plugins.nif import modern_lod_codec as _implementation
_sys.modules[__name__] = _implementation
