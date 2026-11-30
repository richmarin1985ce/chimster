"""Compatibility import; implementation lives in the bundled localization plugin."""
import sys as _sys
from .native_plugins.localization import compatibility_localization as _implementation
_sys.modules[__name__] = _implementation
