"""Automated tests for maestro-score-studio pipeline and quality gate."""

from __future__ import annotations

import sys
from pathlib import Path

import mido

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
sys.path.insert(0, str(SCRIPTS_DIR))

from export_formats import export_score  # noqa: E402
from polish_to_mxl import polish_midi_to_mxl  # noqa: E402
from render_and_verify import verify_mxl  # noqa: E402


def create_pedaled_ostinato_midi(path: Path) -> None:
    mid = mido.MidiFile(ticks_per_beat=480)
    tr = mido.MidiTrack()
    mid.tracks.append(tr)
    tr.append(mido.MetaMessage("set_tempo", tempo=mido.bpm2tempo(100), time=0))

    # Bar 1: 8-eighth-note LH ostinato held with sustain pedal + soft ghost overtone
    tr.append(mido.Message("control_change", control=64, value=127, time=0))
    ostinato = [52, 59, 64, 55, 52, 59, 64, 55]
    for idx, p in enumerate(ostinato):
        tr.append(mido.Message("note_on", note=p, velocity=56, time=0))
        if idx == 0:
            # Tiny out-of-key ghost artifact
            tr.append(mido.Message("note_on", note=61, velocity=14, time=0))
            tr.append(mido.Message("note_off", note=61, velocity=0, time=15))
            tr.append(mido.Message("note_off", note=p, velocity=0, time=225))
        else:
            tr.append(mido.Message("note_off", note=p, velocity=0, time=240))
    tr.append(mido.Message("control_change", control=64, value=0, time=0))

    # Bar 2: louder RH melody over LH ostinato (tests dynamic contrast & zero double-dots)
    for idx, (lh_p, rh_p) in enumerate(zip(ostinato, [76, 76, 74, 74, 72, 72, 71, 71])):
        tr.append(mido.Message("note_on", note=lh_p, velocity=78, time=0))
        if idx % 2 == 0:
            tr.append(mido.Message("note_on", note=rh_p, velocity=96, time=0))
        tr.append(mido.Message("note_off", note=lh_p, velocity=0, time=240))
        if idx % 2 == 1:
            tr.append(mido.Message("note_off", note=rh_p, velocity=0, time=0))

    mid.save(str(path))


def test_idiomatic_engraving_quality_gate_and_export(tmp_path: Path) -> None:
    midi_in = tmp_path / "ostinato.mid"
    mxl_out = tmp_path / "ostinato.mxl"
    create_pedaled_ostinato_midi(midi_in)

    summary = polish_midi_to_mxl(
        midi_in,
        {
            "title": "Ostinato Etude",
            "composer": "Test Master",
            "bpm": 100,
            "tempo_text": "Moderato, espressivo",
            "key_signature": "e",
            "time_signature": "4/4",
            "split_midi": 65,
            "add_dynamics": True,
            "add_articulations": True,
        },
        mxl_out,
    )

    assert mxl_out.exists()
    assert summary["pruned_ghosts"] >= 1
    assert summary["rh_notes"] > 0
    assert summary["lh_notes"] > 0

    report = verify_mxl(mxl_out)
    assert report["ok"] is True, f"Quality gate failed: {report['issues']}"
    assert report["double_dotted_notes"] == 0
    assert report["unbeamed_subbeat_ratio"] <= 0.25
    assert report["impossible_chords"] == 0
    assert report["dynamics_count"] >= 1

    exported = export_score(mxl_out, ["mxl", "musicxml", "mid"], tmp_path / "exports", "Ostinato Etude")
    for fmt in ("mxl", "musicxml", "mid"):
        assert Path(exported[fmt]).exists()
        assert Path(exported[fmt]).stat().st_size > 0
