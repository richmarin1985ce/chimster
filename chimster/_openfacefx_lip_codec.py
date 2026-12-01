"""Compatibility import for the bundled native OpenFaceFX codec."""
import sys as _sys
from chimster.native_plugins.audio import _openfacefx_lip_codec as _implementation

if __name__ == "__main__":
    if len(_sys.argv) < 2:
        _sys.exit(_implementation.__doc__)
    for _path in _sys.argv[1:]:
        _implementation.report(_path)
else:
    _sys.modules[__name__] = _implementation
