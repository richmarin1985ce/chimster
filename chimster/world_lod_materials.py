"""Compatibility import; implementation lives in the bundled materials plugin."""
import sys as _sys
from .native_plugins.materials import world_lod_materials as _implementation
_sys.modules[__name__] = _implementation
