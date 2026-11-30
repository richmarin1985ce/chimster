"""Compatibility import; implementation lives in the bundled records plugin."""
import sys as _sys
from .native_plugins.records import native_items as _implementation
_sys.modules[__name__] = _implementation
