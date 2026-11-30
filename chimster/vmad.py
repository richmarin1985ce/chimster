"""Compatibility import; implementation lives in the bundled scripts plugin."""
import sys as _sys
from .native_plugins.scripts import vmad as _implementation
_sys.modules[__name__] = _implementation
