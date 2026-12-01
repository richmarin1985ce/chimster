"""Native codec ownership and compatibility regression."""
import struct

from chimster import _openfacefx_lip_codec as legacy
from chimster.native_plugins.audio import _openfacefx_lip_codec as native


def test_legacy_import_is_native_module():
    assert legacy is native
    assert native.__name__.startswith('chimster.native_plugins.audio.')


def test_synthetic_payload_roundtrip():
    header = struct.pack('<IIIHHiHH', 1, 160, 1, 1, 3, 0, 16, 0)
    data = header + struct.pack('<f', 0.5)
    tokens, end = native.parse_payload(data)
    assert end == len(data)
    assert native.serialize(header, tokens) == data
    assert native.serialize_from_fields(header, tokens) == data
