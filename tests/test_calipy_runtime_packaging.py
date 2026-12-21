import tempfile
import unittest
from pathlib import Path
from scripts.package_runtime import freezer_args


class RuntimeFreezeArgsTests(unittest.TestCase):
    def test_inference_runtime_collection_is_explicit(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            basic=freezer_args(root, root/"dist", root/"work", "onefile")
            ai=freezer_args(root, root/"dist", root/"work", "onefile", True)
            self.assertNotIn("llama_cpp",basic)
            self.assertNotIn("llama-cpp-python",basic)
            self.assertIn("llama_cpp",ai)
            self.assertIn("llama-cpp-python",ai)
            self.assertEqual(ai[ai.index("llama_cpp")-1],"--collect-all")
            self.assertEqual(ai[ai.index("llama-cpp-python")-1],"--recursive-copy-metadata")
