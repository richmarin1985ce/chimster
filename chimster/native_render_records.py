"""Compatibility import; implementation lives in the bundled worldspace plugin."""
import sys as _sys
from .native_plugins.worldspace import native_render_records as _implementation
_sys.modules[__name__] = _implementation
