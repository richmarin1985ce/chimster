import hashlib
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch, Mock

from chimster.app_releases import build, Installation
from chimster.model_install import default_path, present, verify, install
from chimster.model_payload import Weight, NAME, pack
from chimster.calipy_intelligence import EmbeddedModel


class ModelInstallTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.data = b"GGUF" + bytes(range(32))
        self.spec = Weight(len(self.data), hashlib.sha256(self.data).hexdigest())
        weight = self.root / "source.gguf"
        weight.write_bytes(self.data)
        license = self.root / "notice.txt"
        license.write_text("Synthetic notice")
        self.media = self.root / "media"
        pack(weight, license, self.media, spec=self.spec, part_size=12)

    def app(self, version):
        src = self.root / "src"
        src.mkdir(exist_ok=True)
        (src / "chimster.exe").write_text(version)
        archive = self.root / (version + ".zip")
        return archive, build(src, archive, version, "chimster.exe")["sha256"]

    def test_install_shared_across_updates_and_rollback(self):
        inst = Installation(self.root / "install")
        a, ha = self.app("1.0")
        b, hb = self.app("1.1")
        tiny_install = lambda root, media: install(root, media, spec=self.spec, part_size=12)
        with patch("chimster.model_install.install", side_effect=tiny_install):
            one = inst.install(a, ha, True, self.media)
            two = inst.install(b, hb, True, self.media)
        self.assertFalse(one["model"]["reused"])
        self.assertTrue(two["model"]["reused"])
        for version in ("1.0", "1.1", "1.0"):
            executable = inst.activate(version)["entrypoint"]
            model = default_path(frozen=True, executable=executable)
            self.assertEqual(model, inst.root / "models" / NAME)
            self.assertEqual(model.read_bytes(), self.data)
            self.assertEqual(inst.verify(version)["version"], version)

    def test_corrupt_model_blocks_activation_of_new_app(self):
        inst = Installation(self.root / "install")
        a, ha = self.app("1.0")
        inst.install(a, ha, True)
        model = Path(install(inst.root, self.media, spec=self.spec, part_size=12)["path"])
        model.write_bytes(self.data[:-1] + b"x")
        b, hb = self.app("1.1")
        with patch("chimster.model_install.install", side_effect=lambda root, media:
                   install(root, media, spec=self.spec, part_size=12)):
            with self.assertRaises(ValueError):
                inst.install(b, hb, True, self.media)
        self.assertEqual(inst.status()["current"]["version"], "1.0")
        self.assertFalse((inst.versions / "1.1").exists())

    def test_no_existing_model_overwritten_on_corrupt_media(self):
        inst = Installation(self.root / "install")
        part = self.media / "model-000.ggufpart"
        part.write_bytes(b"x" * part.stat().st_size)
        with self.assertRaises(ValueError):
            install(inst.root, self.media, spec=self.spec, part_size=12)
        self.assertFalse((inst.root / "models").exists())

    def test_portable_and_source_default_paths(self):
        exe = self.root / "portable" / "chimster.exe"
        self.assertEqual(default_path(frozen=True, executable=exe), exe.parent / "models" / NAME)
        self.assertEqual(default_path(frozen=False, source_dir=self.root), self.root / "models" / NAME)
        unmanaged = self.root / "versions" / "1.0" / "chimster.exe"
        self.assertEqual(default_path(frozen=True, executable=unmanaged), unmanaged.parent / "models" / NAME)

    def test_presence_does_not_imply_integrity(self):
        inst = Installation(self.root / "install")
        model = Path(install(inst.root, self.media, spec=self.spec, part_size=12)["path"])
        self.assertTrue(present(model, spec=self.spec))
        self.assertTrue(verify(model, spec=self.spec, part_size=12)["verified"])
        model.write_bytes(self.data[:-1] + b"x")
        self.assertTrue(present(model, spec=self.spec))
        with self.assertRaises(ValueError):
            verify(model, spec=self.spec, part_size=12)

    def test_default_model_checks_integrity_before_loading_runtime(self):
        factory = Mock()
        with patch("chimster.calipy_intelligence.default_path", return_value=self.root / NAME), \
             patch("chimster.calipy_intelligence.present", return_value=True), \
             patch("chimster.calipy_intelligence.verify", side_effect=ValueError("digest mismatch")):
            model = EmbeddedModel(factory=factory)
            with self.assertRaisesRegex(ValueError, "digest mismatch"):
                model.complete({})
        factory.assert_not_called()
