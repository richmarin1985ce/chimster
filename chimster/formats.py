"""Compatibility import; implementation lives in the bundled audio plugin."""
import sys as _sys
from .native_plugins.audio import formats as _implementation
_sys.modules[__name__] = _implementation
