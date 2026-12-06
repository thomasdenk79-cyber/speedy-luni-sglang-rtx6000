import subprocess
import tempfile
import unittest
from pathlib import Path

import yaml

from tools import u2_bundle_check


class BundleCheckTests(unittest.TestCase):
    def test_actual_g1_manifest_passes_structural_gate(self):
        self.assertEqual(
            u2_bundle_check.check(Path("docs/u2/test-releases/BLN-0001.yaml")), 0
        )

    def test_unapproved_hp_reviewer_substitution_is_rejected(self):
        bundle = yaml.safe_load(Path("docs/u2/test-releases/BLN-0001.yaml").read_text())
        bundle.pop("review_exception", None)
        with tempfile.NamedTemporaryFile("w", suffix=".yaml") as out:
            yaml.safe_dump(bundle, out)
            out.flush()
            with self.assertRaisesRegex(ValueError, "dual review entries"):
                u2_bundle_check.check(Path(out.name))

    def test_member_reorder_is_rejected(self):
        bundle = yaml.safe_load(Path("docs/u2/test-releases/BLN-0001.yaml").read_text())
        bundle["commits"][0], bundle["commits"][1] = bundle["commits"][1], bundle["commits"][0]
        with tempfile.NamedTemporaryFile("w", suffix=".yaml") as out:
            yaml.safe_dump(bundle, out)
            out.flush()
            with self.assertRaisesRegex(ValueError, "base..head|tip mismatch"):
                u2_bundle_check.check(Path(out.name))


if __name__ == "__main__":
    unittest.main()
