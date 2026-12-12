import importlib.util
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from scripts.package_runtime import freezer_args, verify, DISTRIBUTIONS

class RuntimePackageTests(unittest.TestCase):
    def test_modes_use_same_dependency_contract(self):
        root = Path(__file__).resolve().parents[1]
        portable = freezer_args(root, Path("stage"), Path("work"), "onedir")
        installer = freezer_args(root, Path("stage"), Path("work"), "onefile")
        self.assertEqual([x.replace("--onedir","--onefile") for x in portable], installer)
        for name in ("PyFFI","setuptools","numpy","rasterio","pyproj","sounddevice","lz4"):
            self.assertIn(name, DISTRIBUTIONS)
            self.assertIn(("--recursive-copy-metadata",name), list(zip(portable,portable[1:])))
        self.assertIn("--additional-hooks-dir", portable)
        self.assertIn("pyffi", portable)
        self.assertIn("setuptools._distutils.cmd", portable)
        self.assertIn('legacy-nif = ["PyFFI==2.2.3", "setuptools', (root/"pyproject.toml").read_text(encoding="utf-8"))
        with self.assertRaises(ValueError):
            freezer_args(root,Path("stage"),Path("work"),"unknown")

    def test_verify_requires_frozen_report(self):
        with TemporaryDirectory() as d:
            exe = Path(d)/"chimster.exe"
            with patch("scripts.package_runtime.subprocess.check_output",return_value='{"frozen":false}'):
                with self.assertRaises(ValueError): verify(exe)

    @unittest.skipUnless(all(importlib.util.find_spec(m) for m in
        ("pyffi","numpy","rasterio","pyproj","lz4","PIL","fontTools","tkinterdnd2","moderngl","glcontext","panda3d","simplepbr","gltf")),
        "full source runtime extras not installed")
    def test_source_runtime_fixtures(self):
        from chimster.runtime_check import check
        report = check(audio=False,native=False)
        for key in ("png","lz4","legacy_nif","geospatial"):
            self.assertEqual(report[key],"passed")
        self.assertFalse(report["frozen"])
        self.assertEqual(report["audio"],"not tested")
        self.assertEqual(report["native_helper"],"not tested")

    def test_recording_handles_missing_dll(self):
        from chimster.voice_record import backend
        import builtins
        real = builtins.__import__
        def missing(name, *args, **kwargs):
            if name == "sounddevice": raise OSError("missing DLL")
            return real(name,*args,**kwargs)
        with patch("builtins.__import__",side_effect=missing):
            with self.assertRaisesRegex(ValueError,"Recording backend unavailable"):
                backend()
