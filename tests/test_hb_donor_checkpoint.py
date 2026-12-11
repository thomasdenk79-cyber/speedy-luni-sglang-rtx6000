import hashlib
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MODULE_PATH = ROOT / "tools/hb-donor-checkpoint.py"
SPEC = importlib.util.spec_from_file_location("hb_donor_checkpoint", MODULE_PATH)
assert SPEC and SPEC.loader
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)

REVISION = "7b719225242aacd3dbd3f9407468c2ee9a9d2594"


class HbDonorCheckpointTests(unittest.TestCase):
    def make_model(self, root: Path) -> tuple[int, str]:
        model = root / "model"
        cache = model / ".cache/huggingface/download"
        cache.mkdir(parents=True)
        rows = []
        for name, content in (("a.bin", b"alpha"), ("b.json", b"{}")):
            path = model / name
            path.write_bytes(content)
            sha256 = hashlib.sha256(content).hexdigest()
            if name.endswith(".json"):
                git_blob = hashlib.sha1(f"blob {len(content)}\0".encode() + content).hexdigest()
                etag = git_blob
            else:
                etag = sha256
            (cache / f"{name}.metadata").write_text(
                f"{REVISION}\n{etag}\n1796970000.0\n", encoding="utf-8"
            )
            rows.append({"path": name, "sha256": sha256, "size": len(content)})
        _encoded, manifest_sha256 = MODULE.canonical_manifest(REVISION, rows)
        return len(rows), manifest_sha256

    def verify(self, root: Path, count: int, manifest_sha256: str):
        return MODULE.verify(
            root / "model",
            REVISION,
            count,
            7,
            manifest_sha256,
            root / "checkpoint-manifest.json",
        )

    def test_complete_snapshot_ignores_stale_xet_chunks(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            count, digest = self.make_model(root)
            cache = root / "model/.cache/huggingface/download"
            (cache / "old.xet.incomplete").write_bytes(b"partial")
            result = self.verify(root, count, digest)
            self.assertEqual(result["manifest_sha256"], digest)
            output = json.loads((root / "checkpoint-manifest.json").read_text())
            self.assertEqual(output["file_count"], 2)
            self.assertEqual(output["bytes"], 7)

    def test_missing_final_file_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            count, digest = self.make_model(root)
            (root / "model/a.bin").unlink()
            with self.assertRaisesRegex(ValueError, "missing or not regular"):
                self.verify(root, count, digest)

    def test_corrupt_final_file_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            count, digest = self.make_model(root)
            (root / "model/a.bin").write_bytes(b"ALPHA")
            with self.assertRaisesRegex(ValueError, "etag mismatch"):
                self.verify(root, count, digest)

    def test_revision_mismatch_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            count, digest = self.make_model(root)
            metadata = root / "model/.cache/huggingface/download/a.bin.metadata"
            lines = metadata.read_text().splitlines()
            lines[0] = "0" * 40
            metadata.write_text("\n".join(lines) + "\n")
            with self.assertRaisesRegex(ValueError, "revision mismatch"):
                self.verify(root, count, digest)

    def test_broken_symlink_and_extra_file_are_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            count, digest = self.make_model(root)
            (root / "model/broken").symlink_to("missing")
            with self.assertRaisesRegex(ValueError, "broken symlinks"):
                self.verify(root, count, digest)

            (root / "model/broken").unlink()
            (root / "model/extra").write_bytes(b"")
            with self.assertRaisesRegex(ValueError, "top-level file set mismatch"):
                self.verify(root, count, digest)

    def test_pinned_manifest_must_match_complete_snapshot(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            count, _digest = self.make_model(root)
            with self.assertRaisesRegex(ValueError, "manifest SHA-256 mismatch"):
                self.verify(root, count, "0" * 64)


if __name__ == "__main__":
    unittest.main()
