"""Steam metadata and bounded signature search tests."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from chimster.install_discovery import discover_game, steam_candidates


class InstallDiscoveryTests(unittest.TestCase):
    def test_nondefault_steam_library_and_verified_signature(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            steam = root/"Steam"
            library = root/"Games"/"Custom Library"
            apps = library/"steamapps"
            target = apps/"common"/"Fallout New Vegas"
            (steam/"steamapps").mkdir(parents=True)
            (target/"Data").mkdir(parents=True)
            (target/"FalloutNV.exe").touch()
            (target/"Data"/"FalloutNV.esm").touch()
            escaped = str(library).replace("\\", "\\\\")
            (steam/"steamapps"/"libraryfolders.vdf").write_text(
                '"libraryfolders" { "0" { "path" "'+escaped+'" } }',
                encoding="utf-8")
            (apps/"appmanifest_22380.acf").write_text(
                '"AppState" { "installdir" "Fallout New Vegas" }', encoding="utf-8")
            with patch("chimster.install_discovery.steam_roots", return_value=[steam]):
                self.assertEqual(list(discover_game("fnv")), [target.resolve()])
                self.assertEqual(list(discover_game("fnv", saved=[target], search_roots=[root])),
                                 [target.resolve()])
                (target/"Data"/"FalloutNV.esm").unlink()
                self.assertEqual(list(discover_game("fnv", search_roots=[root])), [])

    def test_reject_manifest_traversal_and_cancel_scan(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); (root/"steamapps").mkdir()
            (root/"steamapps"/"appmanifest_22380.acf").write_text(
                '"installdir" "../outside"', encoding="utf-8")
            self.assertEqual(list(steam_candidates(22380, [root])), [])
            with patch("chimster.install_discovery.steam_roots", return_value=[]):
                self.assertEqual(list(discover_game("fnv", search_roots=[root], cancelled=lambda: True)), [])
