"""Stdlib unittest suite for inventory.py with disposable temp fixtures.

Covers: missing prerequisites, changed-file hashes, traversal/absolute/drive-qualified
escapes, reparse-point rejection at base/intermediate/final (mocked so tests run
without symlink privileges), output-directory containment, missing referenced parts,
malformed rig JSON, unsafe reference names, wrong file/directory types, rejected parts
never reaching sha256/png, known-PNG expected SHA256, and read-only real-project checks.

No media generation and no mutation of real project sources.
"""
import hashlib
import json
import os
import shutil
import stat
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

TASK_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(TASK_DIR))

import inventory  # noqa: E402


def patch_reparse(path_to_flag):
    """Patch inventory.is_reparse_point so only path_to_flag reports True."""
    target = Path(path_to_flag)

    def fake(path):
        try:
            return Path(path).resolve() == target.resolve()
        except Exception:
            return False

    return mock.patch("inventory.is_reparse_point", side_effect=fake)


class TempProject:
    """Disposable project-root stand-in; never touches real project files."""

    def __init__(self):
        self.root = Path(tempfile.mkdtemp(prefix="preflight-test-"))

    def write(self, rel, content=b""):
        path = self.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
        return path

    def cleanup(self):
        shutil.rmtree(self.root, ignore_errors=True)


class TestPathSafety(unittest.TestCase):
    def setUp(self):
        self.tmp = TempProject()
        self.addCleanup(self.tmp.cleanup)

    def test_missing_prerequisites_reported_and_not_created(self):
        report = inventory.build_report(project_root=self.tmp.root, task_dir=TASK_DIR)
        self.assertEqual(report["result"], "incomplete")
        self.assertTrue(report["missing_inputs"], "expected every target missing in empty root")
        for entry in report["inputs"]:
            self.assertFalse(entry["exists"])
            self.assertIn(entry["status"], {"missing", "rejected"})
            self.assertIsNone(entry["sha256"])
            self.assertTrue(any("not generated" in n or "rejected" in n for n in entry["notes"]), entry)
        self.assertEqual([p.name for p in self.tmp.root.iterdir()], [])

    def test_file_hash_changes_with_content(self):
        path = self.tmp.write("approved-v3/assets/rig.json", b'{"a":1}')
        h1 = inventory.sha256_file(path)
        self.assertEqual(h1, inventory.sha256_file(path))
        self.assertEqual(len(h1), 64)
        path.write_bytes(b'{"a":2}')
        self.assertNotEqual(h1, inventory.sha256_file(path))

    def test_traversal_rejected_in_safe_resolve(self):
        resolved, reason = inventory.safe_resolve(self.tmp.root, "../escape.json")
        self.assertIsNone(resolved)
        self.assertEqual(reason, "traversal_rejected")
        resolved, reason = inventory.safe_resolve(self.tmp.root, "approved-v3/../../escape.json")
        self.assertIsNone(resolved)

    def test_absolute_escape_rejected(self):
        resolved, reason = inventory.safe_resolve(self.tmp.root, "C:/Windows/evil.json")
        self.assertIsNone(resolved)

    def test_drive_qualified_unc_rejected(self):
        resolved, reason = inventory.safe_resolve(self.tmp.root, "\\\\?\\C:/Windows/evil.json")
        self.assertIsNone(resolved)

    def test_output_containment_allows_inside_task_dir(self):
        inside = TASK_DIR / "test-out" / "report.json"
        resolved = inventory.validate_output_path(str(inside), task_dir=TASK_DIR)
        self.assertTrue(resolved.is_relative_to(TASK_DIR))
        report = {"ok": True}
        written = inventory.write_report(report, str(inside))
        self.assertEqual(written, resolved)
        self.assertTrue(written.exists())
        written.unlink()
        try:
            written.parent.rmdir()
        except OSError:
            pass

    def test_output_rejects_outside_task_dir(self):
        outside = self.tmp.root / "outside" / "report.json"
        outside.parent.mkdir(parents=True, exist_ok=True)
        with self.assertRaises(ValueError):
            inventory.validate_output_path(str(outside), task_dir=TASK_DIR)

    def test_output_containment_separate_from_external_read_exception(self):
        # Reproduce: a temp "task/" dir with an outside blender.exe relative to it,
        # then pass that exact relative string to validate_output_path. It must be
        # rejected even though the same string is allowlisted for input reads.
        task_dir = self.tmp.root / "out_task"
        task_dir.mkdir()
        outside = self.tmp.root / "clipflow" / ".tools" / "blender-4.5.9-windows-x64" / "blender.exe"
        outside.parent.mkdir(parents=True, exist_ok=True)
        outside.write_bytes(b"SENTINEL-BLADE-BINARY")
        before = outside.read_bytes()
        rel = "../clipflow/.tools/blender-4.5.9-windows-x64/blender.exe"
        with self.assertRaises(ValueError):
            inventory.validate_output_path(rel, task_dir=task_dir)
        # Outside file remains unchanged (write spy / sentinel intact).
        self.assertEqual(outside.read_bytes(), before)
        # The same relative string is still accepted as an input read target.
        resolved, _ = inventory.safe_resolve(task_dir, rel)
        self.assertIsNotNone(resolved)

    def test_reparse_point_at_base_rejected(self):
        with patch_reparse(TASK_DIR):
            resolved, reason = inventory.safe_resolve(TASK_DIR, "test_inventory.py")
            self.assertIsNone(resolved)
            self.assertEqual(reason, "base_reparse_point")
            with mock.patch("inventory.sha256_file", side_effect=AssertionError("hash must not run")):
                with mock.patch("inventory.png_info", side_effect=AssertionError("png must not run")):
                    entry = inventory.inventory_target(
                        {"role": "x", "rel": "test_inventory.py", "hash": True}, TASK_DIR
                    )
        self.assertEqual(entry["status"], "rejected")
        self.assertIsNone(entry["sha256"])
        self.assertIsNone(entry["png"])

    def test_reparse_point_at_final_input_rejected(self):
        target = TASK_DIR / "test_inventory.py"
        with patch_reparse(target):
            resolved, reason = inventory.safe_resolve(TASK_DIR, "test_inventory.py")
            self.assertIsNone(resolved)
            self.assertEqual(reason, "reparse_point")
            with mock.patch("inventory.sha256_file", side_effect=AssertionError("hash must not run")):
                with mock.patch("inventory.png_info", side_effect=AssertionError("png must not run")):
                    entry = inventory.inventory_target(
                        {"role": "x", "rel": "test_inventory.py", "hash": True}, TASK_DIR
                    )
        self.assertEqual(entry["status"], "rejected")
        self.assertIsNone(entry["sha256"])
        self.assertIsNone(entry["png"])

    def test_reparse_point_at_intermediate_directory_rejected(self):
        base = self.tmp.root
        (base / "real").mkdir()
        (base / "real" / "a" / "b.txt").parent.mkdir(parents=True)
        (base / "real" / "a" / "b.txt").write_bytes(b"x")
        target = base / "real"
        with patch_reparse(target):
            resolved, reason = inventory.safe_resolve(base, "real/a/b.txt")
            self.assertIsNone(resolved)
            self.assertEqual(reason, "reparse_point")
            with mock.patch("inventory.sha256_file", side_effect=AssertionError("hash must not run")):
                entry = inventory.inventory_target(
                    {"role": "x", "rel": "real/a/b.txt", "hash": True}, base
                )
        self.assertEqual(entry["status"], "rejected")
        self.assertIsNone(entry["sha256"])

    def test_dangling_link_native_skipped_if_unsupported(self):
        target = self.tmp.write("real.txt", b"data")
        link = self.tmp.root / "link.txt"
        try:
            os.symlink(target, link)
        except (OSError, NotImplementedError):
            self.skipTest("symlink creation not supported in this environment")
        self.assertTrue(inventory.is_reparse_point(link))
        resolved, reason = inventory.safe_resolve(self.tmp.root, "link.txt")
        self.assertIsNone(resolved)
        self.assertEqual(reason, "reparse_point")


class TestInventoryContent(unittest.TestCase):
    def setUp(self):
        self.tmp = TempProject()
        self.addCleanup(self.tmp.cleanup)

    def test_inventory_target_missing_reports_no_hash(self):
        entry = inventory.inventory_target(
            {"role": "x", "rel": "approved-v3/assets/rig.json", "hash": True},
            self.tmp.root,
        )
        self.assertEqual(entry["status"], "missing")
        self.assertFalse(entry["exists"])
        self.assertIsNone(entry["sha256"])

    def test_rejected_part_not_hashed_or_decoded(self):
        target_path = self.tmp.root / "approved-v3/assets/parts/head.png"
        self.tmp.write("approved-v3/assets/parts/head.png", b"PNG")
        with patch_reparse(target_path):
            with mock.patch("inventory.sha256_file", side_effect=AssertionError("hash must not run")) as m_hash:
                with mock.patch("inventory.png_info", side_effect=AssertionError("png must not run")) as m_png:
                    entry = inventory.inventory_target(
                        {"role": "part", "rel": "approved-v3/assets/parts/head.png", "hash": True},
                        self.tmp.root,
                    )
        self.assertEqual(entry["status"], "rejected")
        self.assertIsNone(entry["sha256"])
        self.assertIsNone(entry["png"])
        m_hash.assert_not_called()
        m_png.assert_not_called()

    def test_known_png_has_expected_sha256(self):
        self.tmp.write("approved-v3/assets/parts/known.png", b"PNG-TEST-CONTENT")
        expected = hashlib.sha256(b"PNG-TEST-CONTENT").hexdigest()
        entry = inventory.inventory_target(
            {"role": "part", "rel": "approved-v3/assets/parts/known.png", "hash": True},
            self.tmp.root,
        )
        self.assertEqual(entry["status"], "ok")
        self.assertEqual(entry["sha256"], expected)
        self.assertEqual(entry["size"], len(b"PNG-TEST-CONTENT"))

    def test_parts_dir_that_is_a_file_is_unsafe_type(self):
        self.tmp.write("approved-v3/assets/parts", b"data")
        report = inventory.build_report(project_root=self.tmp.root, task_dir=TASK_DIR)
        self.assertEqual(report["result"], "incomplete")
        parts = report["parts_directory"]
        self.assertEqual(parts["status"], "unsafe_type")


class TestReferencesAndRig(unittest.TestCase):
    def setUp(self):
        self.tmp = TempProject()
        self.addCleanup(self.tmp.cleanup)

    def _write_rig(self, hierarchy):
        self.tmp.write(
            "approved-v3/assets/rig.json",
            json.dumps({"hierarchy": hierarchy}).encode(),
        )

    def test_missing_referenced_part_prevents_ok(self):
        self._write_rig({"head": [], "missing_part": []})
        self.tmp.write("approved-v3/assets/parts/head.png", b"PNG")
        report = inventory.build_report(project_root=self.tmp.root, task_dir=TASK_DIR)
        self.assertEqual(report["result"], "incomplete")
        self.assertIn("missing_part.png", report["parts_directory"]["missing_references"])

    def test_malformed_rig_json_prevents_ok(self):
        self.tmp.write("approved-v3/assets/rig.json", b"{not valid json")
        self.tmp.write("approved-v3/assets/parts/.keep", b"")
        report = inventory.build_report(project_root=self.tmp.root, task_dir=TASK_DIR)
        self.assertEqual(report["result"], "incomplete")
        self.assertFalse(report["parts_directory"]["rig_json_valid"])

    def test_unsafe_reference_name_prevents_ok(self):
        self._write_rig({"..\\..\\evil": []})
        self.tmp.write("approved-v3/assets/parts/head.png", b"PNG")
        report = inventory.build_report(project_root=self.tmp.root, task_dir=TASK_DIR)
        self.assertEqual(report["result"], "incomplete")
        self.assertFalse(report["parts_directory"]["rig_json_valid"])

    def test_references_stay_inside_parts(self):
        self._write_rig({"head": [], "torso": []})
        self.tmp.write("approved-v3/assets/parts/head.png", b"PNG")
        names = inventory.rig_reference_names(self.tmp.root)
        self.assertIn("head.png", names)
        self.assertIn("hand_point.png", names)
        for name in names:
            self.assertEqual(Path(name).name, name)
            self.assertNotIn("..", Path(name).parts)

    def _no_rig_read(self):
        """Read spy: fail if rig.json is opened/read."""
        _orig_read_text = Path.read_text

        def spy(self, *args, **kwargs):
            if str(self).lower().endswith("rig.json"):
                raise AssertionError("rig.json must not be read after rejection")
            return _orig_read_text(self, *args, **kwargs)

        return mock.patch.object(Path, "read_text", spy)

    def test_rig_rejected_ancestor_prevents_ok(self):
        # Ancestor of rig.json (approved-v3/assets) is a reparse point.
        assets_dir = self.tmp.root / "approved-v3" / "assets"
        self._write_rig({"head": []})
        self.tmp.write("approved-v3/assets/parts/head.png", b"PNG")
        with patch_reparse(assets_dir):
            with self._no_rig_read():
                report = inventory.build_report(project_root=self.tmp.root, task_dir=TASK_DIR)
        self.assertEqual(report["result"], "incomplete")
        self.assertFalse(report["parts_directory"]["rig_json_valid"])

    def test_rig_rejected_final_file_prevents_ok(self):
        # The rig.json file itself is a reparse point.
        rig_file = self.tmp.root / "approved-v3" / "assets" / "rig.json"
        self._write_rig({"head": []})
        self.tmp.write("approved-v3/assets/parts/head.png", b"PNG")
        with patch_reparse(rig_file):
            with self._no_rig_read():
                report = inventory.build_report(project_root=self.tmp.root, task_dir=TASK_DIR)
        self.assertEqual(report["result"], "incomplete")
        self.assertFalse(report["parts_directory"]["rig_json_valid"])

    def test_rig_reference_names_rejected_rig_no_json_read(self):
        rig_file = self.tmp.root / "approved-v3" / "assets" / "rig.json"
        self._write_rig({"head": []})
        with patch_reparse(rig_file):
            with self._no_rig_read():
                names = inventory.rig_reference_names(self.tmp.root)
        # Only safe convention names, never JSON-derived names.
        self.assertEqual(names, set(inventory.EYE_AND_POINTER_REFS))


class TestRealProjectReadOnly(unittest.TestCase):
    def test_report_structure_on_real_project_is_read_only(self):
        before = {p.name for p in TASK_DIR.iterdir()}
        report = inventory.build_report(project_root=inventory.PROJECT_ROOT, task_dir=TASK_DIR)
        self.assertEqual(report["result"], "ok")
        expected_top = {
            "schema", "generated_at", "project_root", "task_dir", "inputs",
            "parts_directory", "missing_inputs", "rejected_inputs", "validation",
            "evidence_limits", "result",
        }
        self.assertEqual(set(report), expected_top)
        self.assertTrue(report["validation"]["rig_json_valid"])
        self.assertEqual(report["validation"]["missing_part_references"], [])
        self.assertEqual(len(report["parts_directory"]["files"]), 19)
        self.assertTrue(all(f["sha256"] for f in report["parts_directory"]["files"]))
        self.assertEqual({p.name for p in TASK_DIR.iterdir()}, before)


if __name__ == "__main__":
    unittest.main()
