"""Baseline contract & governance tests for subvocal."""
import unittest
from pathlib import Path

from src.core import get_manifest, verify_governance_files


class TestCoreContract(unittest.TestCase):
    def test_manifest(self):
        m = get_manifest()
        self.assertEqual(m.slug, 'subvocal')
        self.assertGreaterEqual(len(m.primary_moats), 2)

    def test_governance(self):
        self.assertTrue(verify_governance_files(Path(__file__).resolve().parent.parent))


if __name__ == "__main__":
    unittest.main()
