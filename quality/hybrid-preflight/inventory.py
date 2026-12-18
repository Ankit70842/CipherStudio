"""Isolated hybrid-scene asset preflight inventory.

Stdlib plus Pillow only. Default prints a JSON prerequisite report to stdout
and writes nothing. ``--out`` writes JSON only inside this task directory.
No assets are generated, repaired, or downloaded; no Blender is launched.
"""
import argparse
import ctypes
import hashlib
import json
import os
import stat
import sys
from datetime import datetime, timezone
from pathlib import Path

try:
    from PIL import Image
    HAS_PILLOW = True
except Exception:  # Pillow optional; PNG info is reported as unavailable if absent
    HAS_PILLOW = False

TASK_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = TASK_DIR.parent.parent

# The single explicitly permitted external read target: existence/path only.
# Not permission to inspect, modify, or run anything in ClipFlow.
ALLOWLISTED_EXTERNAL = {
    "../clipflow/.tools/blender-4.5.9-windows-x64/blender.exe",
}

TARGETS = [
    {
        "role": "approved Blender cutout rig scene (editable source)",
        "rel": "approved-v3/assets/cipher-rig.blend",
        "hash": True,
    },
    {
        "role": "rig hierarchy, pivots and draw order (JSON)",
        "rel": "approved-v3/assets/rig.json",
        "hash": True,
    },
    {
        "role": "OpenRaster layered artwork source",
        "rel": "approved-v3/assets/cipher-layered.ora",
        "hash": True,
    },
    {
        "role": "Blender rig builder script - inspect only, do not run",
        "rel": "approved-v3/build_blend.py",
        "hash": True,
    },
    {
        "role": "first-explainer visuals and caption compositor source",
        "rel": "first-explainer/visuals.py",
        "hash": True,
    },
    {
        "role": "iron-man inertia stickman sample v3 source",
        "rel": "second-explainer/iron-man-inertia/stickman_sample_v3.py",
        "hash": True,
    },
    {
        "role": "iron-man inertia body mechanics v2 source",
        "rel": "second-explainer/iron-man-inertia/body_mechanics_v2.py",
        "hash": True,
    },
    {
        "role": "cached Blender executable - existence/path check only",
        "rel": "../clipflow/.tools/blender-4.5.9-windows-x64/blender.exe",
        "hash": False,
    },
    {
        "role": "rig parts directory (ordinary files, nonrecursive)",
        "rel": "approved-v3/assets/parts/",
        "hash": False,
        "is_dir": True,
    },
]

EYE_AND_POINTER_REFS = {"eyes_neutral.png", "eyes_happy.png", "eyes_surprised.png", "hand_point.png"}

EVIDENCE_LIMITS = [
    "Parsing rig.json describes pivots/hierarchy only; it does not inspect .blend internals.",
    "A present Blender executable does not prove Blender can launch, load the rig, or render.",
    "PNG alpha presence does not prove correct 3D contact shadows or compositing.",
    "No GPU/VRAM fit, render speed, texture packing, add-on compatibility, motion quality,",
    "or hybrid-renderer capability is claimed. This is an asset-preflight report, not a",
    "readiness verdict for hybrid production.",
]

_REPARSE_FLAG = 0x00000400
_INVALID_ATTRIBUTES = 0xFFFFFFFF


def _get_file_attributes(path: Path):
    """Return Windows file attributes, or None if they cannot be inspected."""
    if sys.platform != "win32":
        return None
    try:
        return ctypes.windll.kernel32.GetFileAttributesW(str(path))
    except (AttributeError, OSError):
        return None


def is_reparse_point(path: Path) -> bool:
    """True only when ``path`` exists and is a symlink/junction/reparse point.

    A non-existent path cannot be a reparse point. Inspection failures on an
    existing path fail closed (treated as unsafe) rather than silently safe.
    """
    try:
        exists = path.exists()
    except OSError:
        return True
    if not exists:
        return False
    try:
        if path.is_symlink():
            return True
    except OSError:
        return True
    if sys.platform == "win32":
        attrs = _get_file_attributes(path)
        if attrs is None:
            return True
        if attrs == _INVALID_ATTRIBUTES:
            return True
        return bool(attrs & _REPARSE_FLAG)
    return False


def _check_chain(candidate: Path, base: Path):
    """Check ``candidate`` and existing ancestors up to ``base`` for reparse points.

    Returns ``(ok, reason)``. Does not follow links; checks the lexical chain
    before any resolution. ``base`` itself is included.
    """
    current = candidate
    while True:
        try:
            exists = current.exists()
        except OSError:
            return False, "stat_error"
        if exists and is_reparse_point(current):
            return False, "reparse_point"
        if current == base:
            break
        try:
            current.relative_to(base)
        except ValueError:
            break
        parent = current.parent
        if parent == current:
            break
        current = parent
    return True, None


def _safe_resolve_internal(base: Path, rel: str):
    """Resolve ``rel`` under ``base`` with no external allowlist.

    Rejects traversal (``..``), absolute/drive-qualified escapes, reparse
    points in the chain or at the target, and canonical escapes outside
    ``base``. Returns ``(Path | None, reason | None)``.
    """
    rel_path = Path(rel)
    if ".." in rel_path.parts:
        return None, "traversal_rejected"
    candidate = base / rel_path
    if is_reparse_point(base):
        return None, "base_reparse_point"
    ok, reason = _check_chain(candidate, base)
    if not ok:
        return None, reason
    try:
        resolved = candidate.resolve(strict=False)
    except (OSError, ValueError) as exc:
        return None, f"resolve_failed: {exc}"
    try:
        resolved.relative_to(base)
    except ValueError:
        return None, "escapes_base"
    if is_reparse_point(resolved):
        return None, "resolved_reparse_point"
    return resolved, None


def safe_resolve(base: Path, rel: str):
    """Resolve ``rel`` under ``base`` after validating the lexical chain.

    Project-internal paths use containment (no escapes outside ``base``). The
    one allowlisted external Blender executable is handled as a narrow
    existence/path-only read case without containment. Output validation must
    NOT use this function; use ``_safe_resolve_internal`` there.
    Returns ``(Path | None, reason | None)``.
    """
    rel_path = Path(rel)
    is_external = rel in ALLOWLISTED_EXTERNAL
    if not is_external:
        return _safe_resolve_internal(base, rel)
    # External allowlisted case: existence/path only, no containment.
    candidate = base / rel_path
    try:
        exists = candidate.exists()
    except OSError:
        return None, "stat_error"
    if not exists:
        return None, "missing"
    if is_reparse_point(candidate):
        return None, "reparse_point"
    try:
        st = candidate.lstat()
    except OSError:
        return None, "stat_error"
    if not stat.S_ISREG(st.st_mode):
        return None, "unsafe_type"
    try:
        resolved = candidate.resolve(strict=False)
    except (OSError, ValueError) as exc:
        return None, f"resolve_failed: {exc}"
    return resolved, None


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def png_info(path: Path):
    if not HAS_PILLOW:
        return None
    try:
        with Image.open(path) as image:
            image.load()
            width, height = image.size
            alpha = image.mode in ("RGBA", "LA", "PA") or "transparency" in image.info
        return {"width": width, "height": height, "alpha": bool(alpha)}
    except Exception as exc:  # Pillow present but file unreadable as an image
        return {"error": str(exc)}


def _new_entry(role, rel):
    return {
        "role": role,
        "path": rel,
        "exists": False,
        "status": None,  # ok | missing | rejected | unsafe_type | error
        "size": None,
        "sha256": None,
        "kind": None,
        "png": None,
        "reparse_point": False,
        "rejected_reason": None,
        "notes": [],
    }


def inventory_target(target: dict, project_root: Path = PROJECT_ROOT) -> dict:
    entry = _new_entry(target["role"], target["rel"])
    rel = target["rel"]
    is_external = rel in ALLOWLISTED_EXTERNAL
    resolved, reason = safe_resolve(project_root, rel)
    if resolved is None:
        entry["status"] = "rejected"
        entry["rejected_reason"] = reason
        entry["notes"].append(f"path rejected before any content access: {reason}")
        return entry

    try:
        st = resolved.lstat()
    except FileNotFoundError:
        entry["status"] = "missing"
        entry["notes"].append("path resolved safely but file does not exist; not generated")
        return entry
    except OSError as exc:
        entry["status"] = "error"
        entry["notes"].append(f"could not stat: {exc}")
        return entry

    entry["exists"] = True
    entry["reparse_point"] = is_reparse_point(resolved)
    is_dir = stat.S_ISDIR(st.st_mode)
    is_reg = stat.S_ISREG(st.st_mode)
    expect_dir = target.get("is_dir", False)

    if expect_dir:
        if not is_dir:
            entry["status"] = "unsafe_type"
            entry["notes"].append("expected directory but found non-directory; not read")
            return entry
        entry["kind"] = "directory"
        entry["size"] = None
        entry["notes"].append("directory inventoried nonrecursively in parts_directory")
        entry["status"] = "ok"
        return entry

    # Expect a regular file.
    if not is_reg:
        entry["status"] = "unsafe_type"
        entry["notes"].append("expected regular file but found non-regular; not read")
        return entry
    entry["kind"] = "file"
    entry["size"] = int(st.st_size)

    if rel.lower().endswith(".exe"):
        entry["notes"].append(
            "existence/path check only; not hashed (large Blender binary) per report contract"
        )
        entry["status"] = "ok"
        return entry

    if rel.lower().endswith(".png"):
        entry["png"] = png_info(resolved)
        pi = entry["png"]
        if pi is None and not HAS_PILLOW:
            entry["notes"].append("Pillow not installed; PNG info unavailable")
        elif isinstance(pi, dict) and "error" in pi:
            entry["notes"].append(f"PNG unreadable: {pi['error']}")

    if target.get("hash", False):
        entry["sha256"] = sha256_file(resolved)
    entry["status"] = "ok"
    return entry


def _load_rig_references(project_root: Path) -> dict:
    """Return rig-referenced part names plus validity. Never grants arbitrary access.

    rig.json is validated through the ordinary path route (reparse checks and an
    ordinary-file requirement) before any content is read. A rejection sets
    valid=false with no rig content access; only the safe eye/pointer convention
    names are returned, never JSON-derived names.
    """
    result = {"valid": True, "names": set(EYE_AND_POINTER_REFS), "error": None}
    resolved, reason = safe_resolve(project_root, "approved-v3/assets/rig.json")
    if resolved is None:
        result["valid"] = False
        result["error"] = f"rig.json path rejected before read: {reason}"
        return result
    try:
        st = resolved.lstat()
    except FileNotFoundError:
        result["valid"] = False
        result["error"] = "rig.json missing; not generated"
        return result
    except OSError as exc:
        result["valid"] = False
        result["error"] = f"rig.json stat error: {exc}"
        return result
    if not stat.S_ISREG(st.st_mode):
        result["valid"] = False
        result["error"] = "rig.json is not an ordinary file; not read"
        return result
    try:
        data = json.loads(resolved.read_text(encoding="utf-8"))
    except Exception as exc:
        result["valid"] = False
        result["error"] = f"rig.json unreadable: {exc}"
        return result
    if not isinstance(data, dict) or not isinstance(data.get("hierarchy"), dict):
        result["valid"] = False
        result["error"] = "rig.json missing hierarchy object"
        return result
    for name in data["hierarchy"]:
        candidate = f"{name}.png"
        candidate_path = Path(candidate)
        if candidate_path.name != candidate or ".." in candidate_path.parts:
            result["valid"] = False
            result["error"] = f"unsafe rig reference name: {name}"
            continue
        result["names"].add(candidate)
    return result


def rig_reference_names(project_root: Path) -> set:
    """Public part-name set implied by rig.json plus the eye/pointer convention.

    Asset names from JSON only name parts inside approved-v3/assets/parts/.
    Unsafe hierarchy names are ignored (never granted access).
    """
    return _load_rig_references(project_root)["names"]


def _set_rig_validation(result: dict, project_root: Path) -> dict:
    """Validate rig.json independently of the parts directory and record it.

    Always sets rig_json_valid; returns the references dict for downstream use.
    """
    refs = _load_rig_references(project_root)
    result["rig_json_valid"] = refs["valid"]
    if not refs["valid"]:
        result["notes"].append(f"rig.json invalid: {refs['error']}")
    return refs


def inventory_parts(project_root: Path = PROJECT_ROOT) -> dict:
    result = {
        "path": "approved-v3/assets/parts/",
        "exists": False,
        "status": None,
        "reparse_point": False,
        "entries": None,
        "files": [],
        "references_checked": 0,
        "missing_references": [],
        "unreferenced_files": [],
        "rig_json_valid": True,
        "notes": [],
    }
    resolved, reason = safe_resolve(project_root, "approved-v3/assets/parts/")
    if resolved is None:
        result["status"] = "rejected"
        result["rejected_reason"] = reason
        result["notes"].append(f"parts directory rejected before listing: {reason}")
        _set_rig_validation(result, project_root)
        return result
    try:
        st = resolved.lstat()
    except FileNotFoundError:
        result["status"] = "missing"
        result["notes"].append("parts directory missing; not created")
        _set_rig_validation(result, project_root)
        return result
    except OSError as exc:
        result["status"] = "error"
        result["notes"].append(f"could not stat parts directory: {exc}")
        _set_rig_validation(result, project_root)
        return result

    result["exists"] = True
    result["reparse_point"] = is_reparse_point(resolved)
    if result["reparse_point"]:
        result["status"] = "rejected"
        result["notes"].append("parts directory is a reparse point; contents not traversed")
        _set_rig_validation(result, project_root)
        return result
    if not stat.S_ISDIR(st.st_mode):
        result["status"] = "unsafe_type"
        result["notes"].append("parts path is not a directory; not traversed")
        _set_rig_validation(result, project_root)
        return result
    result["status"] = "ok"

    try:
        children = sorted(resolved.iterdir())
    except OSError as exc:
        result["notes"].append(f"could not list directory: {exc}")
        _set_rig_validation(result, project_root)
        return result
    result["entries"] = len(children)

    present_names = set()
    for child in children:
        if child.is_dir():
            result["notes"].append(f"nonrecursive inventory skipped subdirectory: {child.name}")
            continue
        child_resolved, child_reason = safe_resolve(resolved, child.name)
        if child_resolved is None:
            result["notes"].append(f"part {child.name} rejected before content access: {child_reason}")
            continue
        try:
            cst = child_resolved.lstat()
        except OSError:
            result["notes"].append(f"part {child.name} could not be stat'ed")
            continue
        if not stat.S_ISREG(cst.st_mode):
            result["notes"].append(f"part {child.name} is not a regular file; not read")
            continue
        fe = {
            "name": child.name,
            "size": int(cst.st_size),
            "sha256": None,
            "png": None,
            "rejected": False,
            "rejected_reason": None,
        }
        if child.name.lower().endswith(".png"):
            fe["png"] = png_info(child_resolved)
            if isinstance(fe["png"], dict) and "error" in fe["png"]:
                result["notes"].append(f"part {child.name} PNG unreadable: {fe['png']['error']}")
        # Hash accepted ordinary project asset files only after path checks.
        fe["sha256"] = sha256_file(child_resolved)
        present_names.add(child.name)
        result["files"].append(fe)

    refs = _set_rig_validation(result, project_root)
    references = refs["names"]
    result["references_checked"] = len(references)
    for ref in sorted(references):
        if ref not in present_names:
            result["missing_references"].append(ref)
            result["notes"].append(f"rig reference {ref} not found inside parts/")
    result["unreferenced_files"] = sorted(
        name for name in present_names if name not in references
    )
    return result


def build_report(project_root: Path = PROJECT_ROOT, task_dir: Path = TASK_DIR) -> dict:
    inputs = [inventory_target(target, project_root) for target in TARGETS]
    parts = inventory_parts(project_root)

    issues = []
    missing_inputs = []
    rejected_inputs = []
    unsafe_types = []
    unreadable_images = []

    for entry in inputs:
        status = entry["status"]
        if status == "rejected":
            rejected_inputs.append(entry["path"])
            issues.append(f"input {entry['path']} rejected: {entry['rejected_reason']}")
        elif status == "missing":
            missing_inputs.append(entry["path"])
            issues.append(f"input {entry['path']} missing")
        elif status == "unsafe_type":
            unsafe_types.append(entry["path"])
            issues.append(f"input {entry['path']} wrong type: {entry['notes'][-1] if entry['notes'] else status}")
        elif status == "error":
            issues.append(f"input {entry['path']} stat error: {entry['notes'][-1] if entry['notes'] else status}")
        if isinstance(entry.get("png"), dict) and "error" in entry["png"]:
            unreadable_images.append(entry["path"])
            issues.append(f"input {entry['path']} PNG unreadable: {entry['png']['error']}")

    if parts["status"] != "ok":
        issues.append(f"parts directory {parts['status']}: {parts.get('rejected_reason') or parts['notes'][-1] if parts['notes'] else parts['status']}")
    if not parts["rig_json_valid"]:
        issues.append(f"rig.json invalid: {parts.get('error', parts['notes'][-1] if parts['notes'] else '')}")
    if parts["missing_references"]:
        issues.append(f"missing part references: {parts['missing_references']}")
    for fe in parts["files"]:
        if fe.get("rejected"):
            issues.append(f"part {fe['name']} rejected: {fe.get('rejected_reason')}")
        if isinstance(fe.get("png"), dict) and "error" in fe["png"]:
            unreadable_images.append(fe["name"])
            issues.append(f"part {fe['name']} PNG unreadable: {fe['png']['error']}")

    result = "ok" if not issues else "incomplete"
    return {
        "schema": "hybrid-preflight-inventory-1",
        "generated_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "project_root": str(project_root),
        "task_dir": str(task_dir),
        "inputs": inputs,
        "parts_directory": parts,
        "missing_inputs": missing_inputs,
        "rejected_inputs": rejected_inputs,
        "validation": {
            "rejected_inputs": rejected_inputs,
            "missing_inputs": missing_inputs,
            "unsafe_types": unsafe_types,
            "missing_part_references": parts["missing_references"],
            "unreadable_images": unreadable_images,
            "rig_json_valid": parts["rig_json_valid"],
        },
        "evidence_limits": EVIDENCE_LIMITS,
        "result": result,
    }


def validate_output_path(out: str, task_dir: Path = TASK_DIR) -> Path:
    """Validate ``--out``: require containment independently of the external read exception.

    The external Blender-exe allowlist is not available to output validation.
    Rejects traversal, escapes, reparse points and writes outside ``task_dir``.
    Preserves before-resolution reparse checks. Absolute output paths inside
    the task folder are allowed.
    """
    resolved, reason = _safe_resolve_internal(task_dir, out)
    if resolved is None:
        raise ValueError(f"--out rejected: {reason}")
    return resolved


def write_report(report: dict, out: str, task_dir: Path = TASK_DIR) -> Path:
    resolved = validate_output_path(out, task_dir)
    resolved.parent.mkdir(parents=True, exist_ok=True)
    resolved.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return resolved


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description="Print a JSON hybrid-scene asset preflight report. Writes nothing by default."
    )
    parser.add_argument(
        "--out",
        help="write the JSON report only inside quality/hybrid-preflight/",
    )
    args = parser.parse_args(argv)
    report = build_report()
    text = json.dumps(report, indent=2) + "\n"
    if args.out:
        path = write_report(report, args.out)
        sys.stdout.write(f"wrote {path}\n")
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
