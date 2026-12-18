"""Independent motion-data validation for quality/hybrid-scene-v2.

Read-only: inspects motion-samples.json and rig.json only. No rendering, no
Blender launch, no scene import, no asset modification. Results are written to
stdout JSON by default; ``--out validation-report.json`` writes beside this
script.
"""
import argparse
import hashlib
import json
import math
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parent.parent

MOTION_PATH = PROJECT_ROOT / "outputs" / "quality-hybrid-scene-v2" / "motion-samples.json"
RIG_PATH = PROJECT_ROOT / "approved-v3" / "assets" / "rig.json"

THRESHOLD = 1e-5
FPS = 24
EXPECTED_FRAME_COUNT = 168
EXPECTED_SCHEMA = "cipher-hybrid-motion-1"
SCHEMA = EXPECTED_SCHEMA

# Shoe art: 55x44, anchor (0.5, 0.24) per rig.json shoe entries.
SHOE_W = 55
SHOE_H = 44
SHOE_ANCHOR = (0.5, 0.24)
FLOOR_Y = 0.0

# (parent, child) segment pairs checked for joint reconstruction.
SEGMENTS = [
    ("thigh_L", "shin_L"),
    ("thigh_R", "shin_R"),
    ("shin_L", "shoe_L"),
    ("shin_R", "shoe_R"),
    ("upper_L", "forearm_L"),
    ("upper_R", "forearm_R"),
    ("forearm_L", "hand_L"),
    ("forearm_R", "hand_R"),
]

# Leg triples (hip/thigh, knee/shin, shoe) for bend-direction check.
LEG_TRIPLES = [
    ("thigh_L", "shin_L", "shoe_L"),
    ("thigh_R", "shin_R", "shoe_R"),
]

EXPECTED_PARTS = [
    "pelvis", "torso", "head",
    "thigh_L", "shin_L", "shoe_L",
    "thigh_R", "shin_R", "shoe_R",
    "upper_R", "forearm_R", "hand_R",
    "upper_L", "forearm_L", "hand_L",
]

EXPECTED_FRAME_FIELDS = ["frame", "time", "parts", "controls", "press", "feet", "button_palm_target"]
EXPECTED_FEET_FIELDS = ["swing", "clearance_px", "support"]
CONTROLS_FIELDS = ["gaze_x", "gaze_y", "blink"]
OUT_FILENAME = "validation-report.json"


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def is_finite_number(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def point_is_finite(pt) -> bool:
    return (
        isinstance(pt, (list, tuple))
        and len(pt) == 2
        and all(is_finite_number(v) for v in pt)
    )


def part_is_finite(entry) -> bool:
    return (
        isinstance(entry, (list, tuple))
        and len(entry) == 3
        and point_is_finite(entry[0])
        and is_finite_number(entry[1])
        and is_finite_number(entry[2])
    )


def rot_point(dx, dy, angle_deg):
    rad = math.radians(angle_deg)
    c = math.cos(rad)
    s = math.sin(rad)
    return dx * c - dy * s, dx * s + dy * c


def dist_point_to_line(p, a, b):
    vx = b[0] - a[0]
    vy = b[1] - a[1]
    wx = p[0] - a[0]
    wy = p[1] - a[1]
    denom = math.hypot(vx, vy)
    if denom == 0:
        return math.hypot(wx, wy)
    return abs(vx * wy - vy * wx) / denom


def load_json(path: Path):
    with open(path, "r", encoding="utf-8") as handle:
        return json.load(handle)


def _check_result(errors, info=None, evaluated=True):
    info = dict(info or {})
    info["evaluated"] = bool(evaluated)
    info["ok"] = bool(evaluated) and not errors
    return errors, info


def validate_schema_and_timing(data):
    """Check 1: schema, finite values, frame count, fps, timestamps, fields.

    Also validates mandatory timing metadata: finite ordered two-number
    contact_window and L/R swing_windows, and exact frame numbers i+1 with
    timestamps i/24. Returns (errors, meta) where meta carries evaluated
    flags and parsed windows for downstream checks.
    """
    errors = []
    meta = {
        "evaluated": isinstance(data, dict),
        "contact_window": None,
        "swing_windows": None,
        "frames_list": False,
    }
    if not isinstance(data, dict):
        errors.append("motion data is not a JSON object")
        return errors, meta
    if data.get("schema") != EXPECTED_SCHEMA:
        errors.append(f"schema {data.get('schema')!r} != {EXPECTED_SCHEMA!r}")
    if data.get("fps") != FPS:
        errors.append(f"fps {data.get('fps')!r} != {FPS}")
    if data.get("frame_count") != EXPECTED_FRAME_COUNT:
        errors.append(f"frame_count {data.get('frame_count')!r} != {EXPECTED_FRAME_COUNT}")

    # Mandatory contact_window: finite, ordered, two numbers.
    cw = data.get("contact_window")
    if not (isinstance(cw, (list, tuple)) and len(cw) == 2
            and all(is_finite_number(v) for v in cw)):
        errors.append("contact_window missing or invalid: must be two finite numbers")
    elif cw[1] < cw[0]:
        errors.append("contact_window not ordered: start > end")
    else:
        meta["contact_window"] = (float(cw[0]), float(cw[1]))

    # Mandatory swing_windows: L and R, finite, ordered, two numbers.
    sw = data.get("swing_windows")
    if not isinstance(sw, dict):
        errors.append("swing_windows missing or invalid: must be an object")
    else:
        sw_ok = True
        for side in ("L", "R"):
            w = sw.get(side)
            if not (isinstance(w, (list, tuple)) and len(w) == 2
                    and all(is_finite_number(v) for v in w)):
                errors.append(f"swing_windows.{side} missing or invalid: must be two finite numbers")
                sw_ok = False
            elif w[1] < w[0]:
                errors.append(f"swing_windows.{side} not ordered: start > end")
                sw_ok = False
        if sw_ok:
            meta["swing_windows"] = {s: (float(sw[s][0]), float(sw[s][1])) for s in ("L", "R")}

    frames = data.get("frames")
    if not isinstance(frames, list):
        errors.append("frames is not a list")
        return errors, meta
    meta["frames_list"] = True
    if len(frames) != EXPECTED_FRAME_COUNT:
        errors.append(f"actual frames {len(frames)} != {EXPECTED_FRAME_COUNT}")
    for i, frame in enumerate(frames):
        if not isinstance(frame, dict):
            errors.append(f"frame index {i} is not an object")
            continue
        # Exact frame sequence: frame == i+1.
        if frame.get("frame") != i + 1:
            errors.append(
                f"frame index {i} frame {frame.get('frame')!r} != {i + 1}"
            )
        # Exact timestamp: time == i/24.
        expected_time = i / FPS
        t = frame.get("time")
        if not is_finite_number(t) or abs(t - expected_time) > THRESHOLD:
            errors.append(
                f"frame index {i} time {t!r} != {i}/24 = {expected_time}"
            )
        for field in EXPECTED_FRAME_FIELDS:
            if field not in frame:
                errors.append(f"frame {i} missing field {field}")
        parts = frame.get("parts")
        if not isinstance(parts, dict):
            errors.append(f"frame {i} parts is not an object")
            continue
        for part in EXPECTED_PARTS:
            if part not in parts:
                errors.append(f"frame {i} missing part {part}")
            elif not part_is_finite(parts[part]):
                errors.append(f"frame {i} part {part} not finite: {parts[part]!r}")
        controls = frame.get("controls")
        if not isinstance(controls, dict):
            errors.append(f"frame {i} controls is not an object")
        else:
            for key in CONTROLS_FIELDS:
                if key not in controls or not is_finite_number(controls[key]):
                    errors.append(
                        f"frame {i} controls.{key} missing or non-finite: {controls.get(key)!r}"
                    )
        press = frame.get("press")
        if press is not None and not is_finite_number(press):
            errors.append(f"frame {i} press non-finite: {press!r}")
        feet = frame.get("feet")
        if not isinstance(feet, dict):
            errors.append(f"frame {i} feet is not an object")
            continue
        for side in ("L", "R"):
            if side not in feet:
                errors.append(f"frame {i} feet missing {side}")
                continue
            footside = feet[side]
            if not isinstance(footside, dict):
                errors.append(f"frame {i} feet.{side} not an object")
                continue
            for field in EXPECTED_FEET_FIELDS:
                if field not in footside:
                    errors.append(f"frame {i} feet.{side} missing {field}")
            if not is_finite_number(footside.get("clearance_px")):
                errors.append(
                    f"frame {i} feet.{side}.clearance_px missing or non-finite: {footside.get('clearance_px')!r}"
                )
            if "support" in footside and not isinstance(footside["support"], bool):
                errors.append(f"frame {i} feet.{side}.support not bool")
            if "swing" in footside and not isinstance(footside["swing"], bool):
                errors.append(f"frame {i} feet.{side}.swing not bool")
        target = frame.get("button_palm_target")
        if not (isinstance(target, (list, tuple)) and len(target) == 2
                and all(is_finite_number(v) for v in target)):
            errors.append(f"frame {i} button_palm_target missing or invalid: {target!r}")
    return errors, meta


def validate_joint_reconstruction(data, rig):
    """Check 2: reconstruct child pivot from parent angle+90, source offset
    LENGTH, parent scale. Threshold 1e-5px."""
    errors = []
    info = {"max_err": 0.0, "worst_frame": None, "worst_segment": None,
            "threshold": THRESHOLD}
    hierarchy = rig.get("hierarchy", {}) if isinstance(rig, dict) else {}
    frames = data.get("frames", []) if isinstance(data, dict) else []
    evaluated = (
        isinstance(data, dict)
        and isinstance(frames, list)
        and isinstance(rig, dict)
        and isinstance(hierarchy, dict)
    )
    if not evaluated:
        errors.append("cannot run joint reconstruction: missing frames, rig, or hierarchy")
        return _check_result(errors, info, evaluated=False)
    worst = {"err": 0.0, "frame": None, "segment": None}
    for pname, cname in SEGMENTS:
        entry = hierarchy.get(cname)
        if not (isinstance(entry, (list, tuple)) and len(entry) == 5):
            errors.append(f"rig hierarchy entry {cname} missing or malformed offset")
            continue
        child_off = entry[4]
        if not point_is_finite(child_off):
            errors.append(f"rig hierarchy offset {cname} not a finite 2-vector: {child_off!r}")
            continue
        length = math.hypot(child_off[0], child_off[1])
        for f in frames:
            if not isinstance(f, dict):
                continue
            parts = f.get("parts", {})
            if pname not in parts or cname not in parts:
                continue
            parent = parts[pname]
            child = parts[cname]
            if not (part_is_finite(parent) and part_is_finite(child)):
                continue
            pp = parent[0]
            pa = parent[1]
            ps = parent[2]
            cp = child[0]
            ang = math.radians(pa + 90.0)
            ux = math.cos(ang)
            uy = math.sin(ang)
            rx = pp[0] + length * ux * ps
            ry = pp[1] + length * uy * ps
            err = math.hypot(rx - cp[0], ry - cp[1])
            if err > worst["err"]:
                worst = {"err": err, "frame": f.get("frame"), "segment": f"{pname}->{cname}"}
            if err > THRESHOLD:
                errors.append(
                    f"joint {pname}->{cname} frame {f.get('frame')} "
                    f"reconstruction err {err} > {THRESHOLD}"
                )
    info["max_err"] = worst["err"]
    info["worst_frame"] = worst["frame"]
    info["worst_segment"] = worst["segment"]
    return _check_result(errors, info)


def validate_shoe_floor(data):
    """Check 3: rotate 55x44 shoe corners about anchor(.5,.24), add pivot;
    lowest corner must not cross floor y=0. Tolerance 1e-5."""
    errors = []
    info = {"max_lowest_corner_y": None, "worst_frame": None,
            "worst_side": None, "floor_y": FLOOR_Y, "threshold": THRESHOLD}
    frames = data.get("frames", []) if isinstance(data, dict) else []
    evaluated = isinstance(data, dict) and isinstance(frames, list)
    if not evaluated:
        errors.append("cannot run shoe floor check: missing frames")
        return _check_result(errors, info, evaluated=False)
    anchor_x = SHOE_ANCHOR[0] * SHOE_W
    anchor_y = SHOE_ANCHOR[1] * SHOE_H
    rel_corners = [
        (-anchor_x, -anchor_y),
        (SHOE_W - anchor_x, -anchor_y),
        (SHOE_W - anchor_x, SHOE_H - anchor_y),
        (-anchor_x, SHOE_H - anchor_y),
    ]
    worst = {"max_lowest_corner_y": None, "worst_frame": None, "worst_side": None}
    for f in frames:
        if not isinstance(f, dict):
            continue
        parts = f.get("parts", {})
        for side in ("L", "R"):
            shoe = parts.get(f"shoe_{side}")
            if not shoe or not part_is_finite(shoe):
                continue
            pivot = shoe[0]
            angle = shoe[1]
            c = math.cos(math.radians(angle))
            s = math.sin(math.radians(angle))
            max_y = -math.inf
            for dx, dy in rel_corners:
                rx = dx * c - dy * s
                ry = dx * s + dy * c
                cy = pivot[1] + ry
                if cy > max_y:
                    max_y = cy
            if worst["max_lowest_corner_y"] is None or max_y > worst["max_lowest_corner_y"]:
                worst = {"max_lowest_corner_y": max_y, "worst_frame": f.get("frame"), "worst_side": side}
            if max_y > FLOOR_Y + THRESHOLD:
                errors.append(
                    f"shoe_{side} frame {f.get('frame')} lowest corner {max_y} "
                    f"crosses floor y={FLOOR_Y}"
                )
    info.update(worst)
    return _check_result(errors, info)


def validate_planted_foot(data):
    """Check 4: planted-foot world position fixed across each continuous support
    interval outside declared swing window. Tolerance 1e-5px.

    Support intervals are derived from the declared swing windows independently
    of the support/swing flags (swing is strictly a<t<b, endpoints planted).
    Flags inconsistent with the declared windows are rejected. Each planted
    frame is compared against the first position of its continuous support
    interval so subthreshold per-frame drift cannot accumulate.
    """
    errors = []
    info = {"max_slide": 0.0, "worst_frame": None, "worst_side": None,
            "threshold": THRESHOLD}
    frames = data.get("frames", []) if isinstance(data, dict) else []
    swing_windows = data.get("swing_windows", {}) if isinstance(data, dict) else {}
    evaluated = (
        isinstance(data, dict)
        and isinstance(frames, list)
        and isinstance(swing_windows, dict)
        and all(
            isinstance(swing_windows.get(s), (list, tuple)) and len(swing_windows.get(s)) == 2
            and all(is_finite_number(v) for v in swing_windows.get(s))
            for s in ("L", "R")
        )
    )
    if not evaluated:
        errors.append("cannot run planted-foot check: missing frames or swing_windows")
        return _check_result(errors, info, evaluated=False)
    windows = {s: (float(swing_windows[s][0]), float(swing_windows[s][1])) for s in ("L", "R")}
    worst = {"max_slide": 0.0, "worst_frame": None, "worst_side": None}
    for side in ("L", "R"):
        a, b = windows[side]
        interval_started = False
        interval_first_pos = None
        interval_first_frame = None
        for f in frames:
            if not isinstance(f, dict):
                continue
            time = f.get("time")
            if not is_finite_number(time):
                continue
            in_swing = a < time < b  # strict; endpoints planted
            feet = f.get("feet", {})
            footside = feet.get(side, {}) if isinstance(feet, dict) else {}
            support = footside.get("support", False)
            swing = footside.get("swing", False)
            planted = not in_swing
            # Flag consistency with declared windows.
            if in_swing:
                if not swing:
                    errors.append(
                        f"frame {f.get('frame')} feet.{side}.swing false but in declared swing window"
                    )
                if support:
                    errors.append(
                        f"frame {f.get('frame')} feet.{side}.support true but in declared swing window"
                    )
            else:
                if swing:
                    errors.append(
                        f"frame {f.get('frame')} feet.{side}.swing true but outside declared swing window"
                    )
                if not support:
                    errors.append(
                        f"frame {f.get('frame')} feet.{side}.support false but outside declared swing window"
                    )
            shoe = f.get("parts", {}).get(f"shoe_{side}")
            pos = tuple(shoe[0]) if shoe and part_is_finite(shoe) else None
            if planted:
                if not interval_started:
                    interval_started = True
                    interval_first_pos = pos
                    interval_first_frame = f.get("frame")
                else:
                    if interval_first_pos is not None and pos is not None:
                        disp = math.hypot(
                            pos[0] - interval_first_pos[0], pos[1] - interval_first_pos[1]
                        )
                        if disp > worst["max_slide"]:
                            worst = {
                                "max_slide": disp,
                                "worst_frame": f.get("frame"),
                                "worst_side": side,
                            }
                        if disp > THRESHOLD:
                            errors.append(
                                f"planted foot {side} frame {f.get('frame')} drifted {disp} "
                                f"from interval start frame {interval_first_frame} (> {THRESHOLD})"
                            )
            else:
                interval_started = False
                interval_first_pos = None
                interval_first_frame = None
    info.update(worst)
    return _check_result(errors, info)


def validate_button_contact(data):
    """Check 5: during contact_window, hand_L angle zero and wrist+(0,14)
    equals button_palm_target. Threshold 1e-5px."""
    errors = []
    info = {"max_angle": 0.0, "max_palm_err": 0.0, "worst_frame": None,
            "coverage_count": 0, "threshold": THRESHOLD}
    frames = data.get("frames", []) if isinstance(data, dict) else []
    contact_window = data.get("contact_window") if isinstance(data, dict) else None
    evaluated = (
        isinstance(data, dict)
        and isinstance(frames, list)
        and isinstance(contact_window, (list, tuple)) and len(contact_window) == 2
        and all(is_finite_number(v) for v in contact_window)
    )
    if not evaluated:
        errors.append("cannot run button contact check: missing frames or contact_window")
        return _check_result(errors, info, evaluated=False)
    a, b = float(contact_window[0]), float(contact_window[1])
    worst_angle = 0.0
    worst_palm = 0.0
    worst_frame = None
    coverage = 0
    for f in frames:
        if not isinstance(f, dict):
            continue
        time = f.get("time")
        if not is_finite_number(time) or not (a <= time <= b):
            continue
        coverage += 1
        parts = f.get("parts", {})
        hand = parts.get("hand_L")
        target = f.get("button_palm_target")
        if not hand or not part_is_finite(hand):
            errors.append(f"frame {f.get('frame')} missing/invalid hand_L in contact window")
            continue
        angle = hand[1]
        err_angle = abs(angle)
        wrist = hand[0]
        palm = (wrist[0], wrist[1] + 14.0)
        if not (isinstance(target, (list, tuple)) and len(target) == 2
                and all(is_finite_number(v) for v in target)):
            errors.append(f"frame {f.get('frame')} invalid button_palm_target {target!r}")
            continue
        err_palm = math.hypot(palm[0] - target[0], palm[1] - target[1])
        if err_angle > worst_angle:
            worst_angle = err_angle
        if err_palm > worst_palm:
            worst_palm = err_palm
            worst_frame = f.get("frame")
        if err_angle > THRESHOLD:
            errors.append(
                f"hand_L angle {angle} not zero at frame {f.get('frame')} in contact window"
            )
        if err_palm > THRESHOLD:
            errors.append(
                f"palm {palm} != target {target} at frame {f.get('frame')} (err {err_palm})"
            )
    if coverage == 0:
        errors.append("contact_window covers no frames")
        return _check_result(errors, info, evaluated=False)
    info.update({"max_angle": worst_angle, "max_palm_err": worst_palm,
                 "worst_frame": worst_frame, "coverage_count": coverage})
    return _check_result(errors, info)


def validate_bend_direction(data):
    """Check 6: knee pivot lies on hip->shoe projected line. Threshold 1e-5px."""
    errors = []
    info = {"max_err": 0.0, "worst_frame": None, "worst_side": None,
            "threshold": THRESHOLD}
    frames = data.get("frames", []) if isinstance(data, dict) else []
    evaluated = isinstance(data, dict) and isinstance(frames, list)
    if not evaluated:
        errors.append("cannot run bend-direction check: missing frames")
        return _check_result(errors, info, evaluated=False)
    worst = {"err": 0.0, "frame": None, "side": None}
    for hip, knee, shoe in LEG_TRIPLES:
        for f in frames:
            if not isinstance(f, dict):
                continue
            parts = f.get("parts", {})
            h = parts.get(hip)
            k = parts.get(knee)
            s = parts.get(shoe)
            if not (h and k and s and part_is_finite(h) and part_is_finite(k) and part_is_finite(s)):
                continue
            err = dist_point_to_line(k[0], h[0], s[0])
            if err > worst["err"]:
                worst = {"err": err, "frame": f.get("frame"), "side": hip}
            if err > THRESHOLD:
                errors.append(
                    f"knee {knee} frame {f.get('frame')} off hip->{shoe} line by {err} "
                    f"> {THRESHOLD}"
                )
    info["max_err"] = worst["err"]
    info["worst_frame"] = worst["frame"]
    info["worst_side"] = worst["side"]
    return _check_result(errors, info)


def validate_diagnostics(data):
    """Check 7: min/max limb length scales and max per-frame joint displacement."""
    scales = []
    max_disp = 0.0
    max_disp_frame = None
    max_disp_part = None
    prev_pivots = {}
    frames = data.get("frames", []) if isinstance(data, dict) else []
    evaluated = isinstance(frames, list)
    if isinstance(frames, list):
        for f in frames:
            if not isinstance(f, dict):
                continue
            parts = f.get("parts", {})
            for name, entry in parts.items():
                if part_is_finite(entry):
                    scales.append(entry[2])
            for name, entry in parts.items():
                if not part_is_finite(entry):
                    continue
                pivot = entry[0]
                if name in prev_pivots:
                    disp = math.hypot(pivot[0] - prev_pivots[name][0],
                                      pivot[1] - prev_pivots[name][1])
                    if disp > max_disp:
                        max_disp = disp
                        max_disp_frame = f.get("frame")
                        max_disp_part = name
                prev_pivots[name] = pivot
    return {
        "min_scale": min(scales) if scales else None,
        "max_scale": max(scales) if scales else None,
        "max_per_frame_joint_displacement": max_disp,
        "max_displacement_frame": max_disp_frame,
        "max_displacement_part": max_disp_part,
        "evaluated": evaluated,
    }


def run_validation():
    motion = load_json(MOTION_PATH)
    rig = load_json(RIG_PATH)
    check1, meta = validate_schema_and_timing(motion)
    frames_ok = meta.get("frames_list", False)
    cw_valid = meta.get("contact_window") is not None
    sw_valid = meta.get("swing_windows") is not None

    # Orchestration gate: if schema/finite validation failed, downstream
    # geometry/diagnostic checks cannot safely index containers; mark them not
    # evaluated instead of crashing on malformed nested containers.
    schema_failed = bool(check1)
    if schema_failed:
        check2, info2 = [], {"ok": False, "evaluated": False,
                             "max_err": None, "worst_frame": None,
                             "worst_segment": None, "threshold": THRESHOLD}
        check3, info3 = [], {"ok": False, "evaluated": False,
                             "max_lowest_corner_y": None, "worst_frame": None,
                             "worst_side": None, "floor_y": FLOOR_Y,
                             "threshold": THRESHOLD}
        check4, info4 = [], {"ok": False, "evaluated": False,
                             "max_slide": None, "worst_frame": None,
                             "worst_side": None, "threshold": THRESHOLD}
        check5, info5 = [], {"ok": False, "evaluated": False,
                             "max_angle": None, "max_palm_err": None,
                             "worst_frame": None, "coverage_count": 0,
                             "threshold": THRESHOLD}
        check6, info6 = [], {"ok": False, "evaluated": False,
                             "max_err": None, "worst_frame": None,
                             "worst_side": None, "threshold": THRESHOLD}
        diagnostics = {"min_scale": None, "max_scale": None,
                       "max_per_frame_joint_displacement": None,
                       "max_displacement_frame": None,
                       "max_displacement_part": None,
                       "evaluated": False}
    else:
        check2, info2 = validate_joint_reconstruction(motion, rig)
        check3, info3 = validate_shoe_floor(motion)
        check4, info4 = validate_planted_foot(motion)
        check5, info5 = validate_button_contact(motion)
        check6, info6 = validate_bend_direction(motion)
        diagnostics = validate_diagnostics(motion)

    all_errors = []
    all_errors.extend(check1)
    all_errors.extend(check2)
    all_errors.extend(check3)
    all_errors.extend(check4)
    all_errors.extend(check5)
    all_errors.extend(check6)

    checks = {
        "schema_timing": {
            "ok": meta.get("evaluated", False) and not check1,
            "errors": check1,
            "evaluated": meta.get("evaluated", False),
        },
        "joint_reconstruction": {
            "ok": info2["ok"],
            "errors": check2,
            "evaluated": info2.get("evaluated", False),
            "max_err": info2["max_err"],
            "worst_frame": info2["worst_frame"],
            "worst_segment": info2["worst_segment"],
            "threshold": THRESHOLD,
        },
        "shoe_floor": {
            "ok": info3["ok"],
            "errors": check3,
            "evaluated": info3.get("evaluated", False),
            "max_lowest_corner_y": info3["max_lowest_corner_y"],
            "worst_frame": info3["worst_frame"],
            "worst_side": info3["worst_side"],
            "floor_y": FLOOR_Y,
            "threshold": THRESHOLD,
        },
        "planted_foot": {
            "ok": info4["ok"],
            "errors": check4,
            "evaluated": info4.get("evaluated", False),
            "max_slide": info4["max_slide"],
            "worst_frame": info4["worst_frame"],
            "worst_side": info4["worst_side"],
            "threshold": THRESHOLD,
        },
        "button_contact": {
            "ok": info5["ok"],
            "errors": check5,
            "evaluated": info5.get("evaluated", False),
            "max_angle": info5["max_angle"],
            "max_palm_err": info5["max_palm_err"],
            "worst_frame": info5["worst_frame"],
            "coverage_count": info5["coverage_count"],
            "threshold": THRESHOLD,
        },
        "bend_direction": {
            "ok": info6["ok"],
            "errors": check6,
            "evaluated": info6.get("evaluated", False),
            "max_err": info6["max_err"],
            "worst_frame": info6["worst_frame"],
            "worst_side": info6["worst_side"],
            "threshold": THRESHOLD,
        },
        "diagnostics": diagnostics,
    }

    result = "ok" if (not all_errors and all(c.get("ok", False) for c in checks.values()
                                               if c is not checks["diagnostics"])) else "fail"
    report = {
        "schema": "motion-validation-1",
        "inputs": {
            "motion_samples": str(MOTION_PATH),
            "rig_json": str(RIG_PATH),
            "motion_sha256": sha256_file(MOTION_PATH),
            "rig_sha256": sha256_file(RIG_PATH),
        },
        "result": result,
        "errors": all_errors,
        "checks": checks,
        "evidence_limits": [
            "Numeric joint data does not establish actual encoded motion quality.",
            "Low reconstruction error does not prove natural movement or acting.",
            "No claim about 3D camera, lighting, audio, popularity, or production readiness.",
            "This is a data-integrity preflight, not a creative or visual verdict.",
        ],
    }
    return report


def write_report(report, out: str) -> Path:
    if out != OUT_FILENAME:
        raise ValueError(f"--out accepts only the literal filename {OUT_FILENAME!r}")
    dest = SCRIPT_DIR / out
    dest.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return dest


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Validate hybrid-scene-v2 motion data and emit a JSON report."
    )
    parser.add_argument(
        "--out",
        help=f"write the JSON report as {OUT_FILENAME} beside this script",
    )
    args = parser.parse_args(argv)
    report = run_validation()
    text = json.dumps(report, indent=2) + "\n"
    if args.out:
        path = write_report(report, args.out)
        sys.stdout.write(f"wrote {path}\n")
    else:
        sys.stdout.write(text)
    return 0 if report["result"] == "ok" else 1


if __name__ == "__main__":
    raise SystemExit(main())
