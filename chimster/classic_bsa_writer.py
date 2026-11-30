"""Compatibility import; implementation lives in the bundled archive plugin."""
import sys as _sys
from .native_plugins.archives import classic_bsa_writer as _implementation
_sys.modules[__name__] = _implementation
