#!/usr/bin/env python3
"""Offline regression tests with temporary byte fixtures for local manifests."""
import hashlib
import tempfile
import unittest
from pathlib import Path

from build_record_manifest import build


def keyed(**fields):
    return build({"records": [{"name": "sample", **fields}]})["records"][0]


def preview(**fields):
    return build({"records": [{"name": "sample", **fields}]}, preflight=True)["records"][0]


class ArchiveTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name)
        self.a, self.b = (str(self.path / name) for name in ("a.png", "b.png"))
        Path(self.a).write_bytes(b"sample")
        Path(self.b).write_bytes(b"person")
        self.prompts = {"adapted_prompt": "draft", "actual_prompt": "actual\n"}

    def test_legacy_keys_same_before_and_after_call(self):
        fields = {"reference_path": self.a, "ip_path": self.b}
        digest = lambda blob: hashlib.sha256(blob).hexdigest()
        payload = '{"ip":["%s"],"reference":["%s"]}' % (digest(b"person"), digest(b"sample"))
        group = digest(payload.encode())
        actual = digest(b"actual\n")
        pre = preview(**fields)
        self.assertEqual(pre["input_group_key"], group)
        self.assertIsNone(pre["dedupe_key"])
        self.assertIsNone(pre["prompt_sha256"])
        final = keyed(**fields, **self.prompts, reverse_prompt="analysis")
        self.assertEqual(final["input_group_key"], group)
        self.assertEqual(final["dedupe_key"], digest(f"{group}:1:{actual}".encode()))

    def test_design_without_ip_or_reference(self):
        a = preview(brief="sunrise")
        b = keyed(brief="sunrise", **self.prompts, generated_path=self.a)
        self.assertEqual(a["input_group_key"], b["input_group_key"])
        self.assertNotEqual(a["input_group_key"], preview(brief="sunset")["input_group_key"])
        self.assertEqual(b["ip_sha256"], [])
        self.assertEqual(b["reference_sha256"], [])
        self.assertIn("result_sha256", b)
        with self.assertRaises(ValueError):
            preview()
        with self.assertRaises(ValueError):
            keyed(brief="sunrise", adapted_prompt="no call")

    def test_multiple_roles_and_edit_base(self):
        refs = {"mode": "fusion", "reference_paths": [self.a, self.b]}
        roles = ["layout", "paper"]
        for wrong in [None, [], [""], ["one"]]:
            with self.assertRaises(ValueError):
                preview(**refs, reference_roles=wrong)
        final = keyed(**refs, reference_roles=roles, **self.prompts, reverse_prompt="both")
        self.assertEqual(final["reference_roles"], roles)
        self.assertEqual(final["ip_sha256"], [])
        self.assertNotEqual(preview(mode="edit", base_path=self.a)["input_group_key"],
                            preview(mode="edit", base_path=self.b)["input_group_key"])

    def test_deduplication_and_versions(self):
        entry = {"name": "image", "reference_path": self.a, **self.prompts, "reverse_prompt": "r"}
        with self.assertRaises(ValueError):
            build({"records": [entry, entry]})
        with self.assertRaises(ValueError):
            preview(brief="photo", version=True)
        self.assertNotEqual(keyed(**entry)["dedupe_key"], keyed(**entry, version=2)["dedupe_key"])


if __name__ == "__main__":
    unittest.main()
