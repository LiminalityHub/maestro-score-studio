#!/usr/bin/env python3
"""Step 4: Strict Engraving + Colori & Agogica Quality Gate and cross-platform PNG renderer."""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path


def extract_xml(score_path: Path) -> str:
    if score_path.suffix.lower() in (".xml", ".musicxml"):
        return score_path.read_text(encoding="utf-8", errors="replace")
    with zipfile.ZipFile(score_path, "r") as zf:
        if "META-INF/container.xml" not in zf.namelist():
            raise ValueError("Missing META-INF/container.xml in .mxl archive")
        container = ET.fromstring(zf.read("META-INF/container.xml"))
        rootfile = container.find(".//rootfile")
        if rootfile is None or not rootfile.attrib.get("full-path"):
            raise ValueError("container.xml does not declare a rootfile full-path")
        return zf.read(rootfile.attrib["full-path"]).decode("utf-8", errors="replace")


def pitch_to_midi(note_el: ET.Element) -> int | None:
    pitch_el = note_el.find("pitch")
    if pitch_el is None:
        return None
    step_map = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}
    step = pitch_el.findtext("step")
    oct_str = pitch_el.findtext("octave")
    if step not in step_map or not oct_str:
        return None
    alter = int(round(float(pitch_el.findtext("alter") or 0)))
    return (int(oct_str) + 1) * 12 + step_map[step] + alter


def verify_mxl(score_path: Path) -> dict:
    issues: list[str] = []
    if not score_path.exists():
        return {"ok": False, "issues": [f"File not found: {score_path}"]}

    try:
        root = ET.fromstring(extract_xml(score_path))
    except Exception as exc:
        return {"ok": False, "issues": [f"Invalid MXL/XML: {exc}"]}

    parts = root.findall(".//part")
    measures = root.findall(".//measure")
    staves_tags = [int(s.text) for s in root.findall(".//attributes/staves") if s.text and s.text.isdigit()]
    tempos = [s.attrib.get("tempo") for s in root.findall(".//sound") if s.attrib.get("tempo")]
    dynamics_found = [d.tag for dyn in root.findall(".//dynamics") for d in list(dyn)]
    work_title = root.findtext(".//work/work-title") or root.findtext(".//movement-title") or ""

    pitched_notes = 0
    double_dotted = 0
    subbeat_total = 0
    subbeat_unbeamed = 0
    impossible_chords = 0
    current_chord: list[int] = []

    def flush_chord() -> None:
        nonlocal impossible_chords
        if len(current_chord) >= 2 and (max(current_chord) - min(current_chord)) > 16:
            impossible_chords += 1
        current_chord.clear()

    for n in root.findall(".//note"):
        midi = pitch_to_midi(n)
        if midi is None:
            flush_chord()
            continue
        pitched_notes += 1
        if len(n.findall("dot")) >= 2:
            double_dotted += 1
        ntype = (n.findtext("type") or "").strip()
        is_chord = n.find("chord") is not None
        if ntype in ("eighth", "16th", "32nd") and not is_chord:
            subbeat_total += 1
            if n.find("beam") is None:
                subbeat_unbeamed += 1
        if is_chord:
            current_chord.append(midi)
        else:
            flush_chord()
            current_chord.append(midi)
    flush_chord()

    unbeamed_ratio = round(subbeat_unbeamed / subbeat_total, 3) if subbeat_total > 0 else 0.0
    has_grand_staff = any(s >= 2 for s in staves_tags) or len(parts) == 2

    if pitched_notes == 0:
        issues.append("Score contains 0 pitched notes.")
    if not has_grand_staff:
        issues.append("Score does not have a 2-staff piano layout.")
    if not tempos:
        issues.append("Score is missing a <sound tempo='...'> marking.")
    if double_dotted > 0:
        issues.append(f"Found {double_dotted} double/triple-dotted notes (violates idiomatic engraving gate).")
    if subbeat_total >= 12 and unbeamed_ratio > 0.25:
        issues.append(f"Unbeamed 8th/16th note ratio is {unbeamed_ratio:.0%} (> 25% gate).")
    if impossible_chords > 0:
        issues.append(f"Found {impossible_chords} single-hand chords wider than 16 semitones.")
    if len(dynamics_found) == 0:
        issues.append("Missing dynamics/Colori (<dynamics> count is 0).")

    return {
        "ok": len(issues) == 0,
        "mxl_path": str(score_path),
        "title": work_title.strip(),
        "parts_count": len(parts),
        "measures_count": len(measures),
        "pitched_notes_count": pitched_notes,
        "has_grand_staff": has_grand_staff,
        "tempos": tempos[:5],
        "dynamics_count": len(dynamics_found),
        "double_dotted_notes": double_dotted,
        "unbeamed_subbeat_ratio": unbeamed_ratio,
        "impossible_chords": impossible_chords,
        "issues": issues,
    }


def find_musescore_cli() -> str | None:
    candidates = [
        shutil.which("mscore"),
        shutil.which("mscore4"),
        shutil.which("musescore4"),
        shutil.which("MuseScore4"),
        "/Applications/MuseScore 4.app/Contents/MacOS/mscore",
        "/Applications/MuseScore 3.app/Contents/MacOS/mscore",
        r"C:\Program Files\MuseScore 4\bin\MuseScore4.exe",
        r"C:\Program Files\MuseScore 3\bin\MuseScore3.exe",
    ]
    for cand in candidates:
        if cand and Path(cand).exists():
            return cand
    return None


def render_png_previews(mxl_path: Path, out_dir: Path) -> list[str]:
    cli = find_musescore_cli()
    if not cli:
        return []
    out_dir.mkdir(parents=True, exist_ok=True)
    target = out_dir / "page.png"
    subprocess.run(
        [cli, "-r", "150", "-o", str(target), str(mxl_path)],
        capture_output=True,
        text=True,
        check=False,
        timeout=90,
        env={**os.environ},
    )
    return [str(p) for p in sorted(out_dir.glob("page*.png"))]


def main() -> int:
    parser = argparse.ArgumentParser(description="Strict Engraving + Colori Quality Gate & PNG preview renderer.")
    parser.add_argument("mxl", help="Path to .mxl or .musicxml score")
    parser.add_argument("--out-dir", help="Optional output dir for 150 DPI PNG renders and verify.json")
    args = parser.parse_args()

    score_path = Path(args.mxl).expanduser().resolve()
    report = verify_mxl(score_path)

    if args.out_dir:
        out_dir = Path(args.out_dir).expanduser().resolve()
        out_dir.mkdir(parents=True, exist_ok=True)
        report["rendered_pages"] = render_png_previews(score_path, out_dir)
        (out_dir / "verify.json").write_text(json.dumps(report, indent=2), encoding="utf-8")

    print(json.dumps(report, indent=2))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
