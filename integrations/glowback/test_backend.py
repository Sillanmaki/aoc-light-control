"""Legacy preview builder checks; protocol tests live in tests/test_core.py."""
import importlib.util
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parents[1]))
from build import patch


class PreviewBuilderTests(unittest.TestCase):
    def test_adapter_has_no_copied_protocol(self):
        source = (ROOT / "aoc_adapter.py").read_text(encoding="utf-8")
        self.assertIn("from aoc_light_control import LightFXController", source)
        self.assertNotIn("WinUsb_ControlTransfer", source)
        self.assertNotIn("0xE9E0", source)

    def test_unrecognised_upstream_is_rejected(self):
        with self.assertRaises(ValueError):
            patch("not the pinned source", "")

    def test_compatibility_entry_returns_canonical_adapter(self):
        from aoc_backend import adapter_source
        self.assertEqual(adapter_source(), (ROOT / "aoc_adapter.py").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
