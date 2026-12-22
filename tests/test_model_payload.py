import hashlib
import json
import tempfile
from pathlib import Path
import unittest
from chimster.model_payload import Weight, NAME, MANIFEST, DEFAULT, PART, _parts, pack, assemble


class ModelPayloadTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.data = b"GGUF" + bytes(range(32))
        self.spec = Weight(len(self.data), hashlib.sha256(self.data).hexdigest())
        self.weights = self.root / "original.gguf"
        self.weights.write_bytes(self.data)
        self.notice = self.root / "license.txt"
        self.notice.write_text("Synthetic fixture, not an upstream notice")
        self.payload = self.root / "payload"
        self.target = self.root / "models"

    def pack(self):
        return pack(self.weights, self.notice, self.payload, spec=self.spec, part_size=12)

    def install(self):
        return assemble(self.payload, self.target, spec=self.spec, part_size=12)

    def test_roundtrip_and_no_overwrite(self):
        data = self.pack()
        self.assertEqual(len(data["parts"]), 3)
        result = self.install()
        self.assertEqual(result, self.target / NAME)
        self.assertEqual(result.read_bytes(), self.data)
        with self.assertRaises(ValueError): self.install()
        self.assertEqual(result.read_bytes(), self.data)

    def test_invalid_original_no_output(self):
        self.weights.write_bytes(self.data[:-1] + b"x")
        with self.assertRaises(ValueError): self.pack()
        self.assertFalse(self.payload.exists())

    def test_tampered_part_no_install(self):
        self.pack()
        path = self.payload / "model-001.ggufpart"
        raw = path.read_bytes()
        path.write_bytes(b"x" + raw[1:])
        with self.assertRaises(ValueError): self.install()
        self.assertFalse(self.target.exists())

    def test_forged_manifest_cannot_change_model_digest(self):
        self.pack()
        model = self.payload / "model-001.ggufpart"
        bad = b"x" * 12
        model.write_bytes(bad)
        path = self.payload / MANIFEST
        manifest = json.loads(path.read_text())
        manifest["parts"][1]["sha256"] = hashlib.sha256(bad).hexdigest()
        path.write_text(json.dumps(manifest))
        with self.assertRaises(ValueError): self.install()
        self.assertFalse(self.target.exists())

    def test_path_traversal_is_not_followed(self):
        self.pack()
        path = self.payload / MANIFEST
        manifest = json.loads(path.read_text())
        manifest["parts"][0]["name"] = "../original.gguf"
        path.write_text(json.dumps(manifest))
        with self.assertRaises(ValueError): self.install()
        self.assertFalse(self.target.exists())

    def test_actual_pinned_model_part_layout(self):
        parts = _parts(DEFAULT, PART)
        self.assertEqual(parts, [("model-000.ggufpart", 491400032)])
        self.assertEqual(DEFAULT.sha256, "74a4da8c9fdbcd15bd1f6d01d621410d31c6fc00986f5eb687824e7b93d7a9db")
        self.assertEqual(NAME, "qwen2.5-0.5b-instruct-q4_k_m.gguf")
        self.assertEqual(sum(size for _, size in parts), DEFAULT.size)
        self.assertTrue(all(size <= PART for _, size in parts))

    def test_missing_notice_or_part_fails_closed(self):
        self.pack()
        (self.payload / "MODEL-LICENSE.txt").unlink()
        with self.assertRaises(ValueError): self.install()
        self.assertFalse(self.target.exists())
