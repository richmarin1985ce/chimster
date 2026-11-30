"""Compatibility import; implementation lives in the bundled worldspace plugin."""
import sys as _sys
from .native_plugins.worldspace import fnv_portal_fields as _implementation
_sys.modules[__name__] = _implementation
