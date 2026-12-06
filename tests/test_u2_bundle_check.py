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

    def test_actual_g2_manifest_hash_is_verified(self):
        self.assertEqual(
            u2_bundle_check.check(Path("docs/u2/test-releases/BLN-0002.yaml")), 0
        )

    def test_pre_measurement_content_hash_mismatch_is_rejected(self):
        bundle = yaml.safe_load(Path("docs/u2/test-releases/BLN-0002.yaml").read_text())
        bundle["content_hash"] = "0" * 64
        with tempfile.NamedTemporaryFile("w", suffix=".yaml") as out:
            yaml.safe_dump(bundle, out)
            out.flush()
            with self.assertRaisesRegex(ValueError, "content hash mismatch"):
                u2_bundle_check.check(Path(out.name))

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
