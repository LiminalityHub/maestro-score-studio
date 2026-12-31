#!/usr/bin/env python3
"""Step 2: Idiomatic Piano Master MIDI -> MusicXML (.mxl) engraver (zero double-dots, clean beaming, colori)."""

from __future__ import annotations

import argparse
import json
import sys
import zipfile
from dataclasses import dataclass
from pathlib import Path

import mido
import numpy as np
from music21 import articulations, clef, chord, dynamics, instrument, key, layout, metadata, meter, note, pitch, stream, tempo

IDIOMATIC_DURATIONS = (0.25, 0.5, 0.75, 1.0, 1.5, 2.0, 3.0, 4.0)
DYN_TO_SOUND = {"pp": 33, "p": 49, "mp": 64, "mf": 80, "f": 96, "ff": 112}


@dataclass
class RawNote:
    start_sec: float
    end_sec: float
    midi: int
    velocity: int
    track: int


@dataclass
class PedalSpan:
    start_sec: float
    end_sec: float


def load_midi_events(midi_path: Path) -> tuple[list[RawNote], list[PedalSpan], float]:
    mid = mido.MidiFile(str(midi_path))
    bpm_first = 120.0
    seen_tempo = False
    tempo_events: list[tuple[int, int]] = [(0, 500000)]
    for tr in mid.tracks:
        abs_tick = 0
        for msg in tr:
            abs_tick += msg.time
            if msg.type == "set_tempo":
                tempo_events.append((abs_tick, msg.tempo))
                if not seen_tempo:
                    bpm_first = round(mido.tempo2bpm(msg.tempo), 2)
                    seen_tempo = True
    tempo_events.sort(key=lambda x: x[0])

    def tick_to_sec(target_tick: int) -> float:
        sec, prev_tick, cur_tempo = 0.0, 0, 500000
        for t_tick, t_val in tempo_events:
            if t_tick >= target_tick:
                break
            sec += mido.tick2second(t_tick - prev_tick, mid.ticks_per_beat, cur_tempo)
            prev_tick, cur_tempo = t_tick, t_val
        return sec + mido.tick2second(target_tick - prev_tick, mid.ticks_per_beat, cur_tempo)

    notes: list[RawNote] = []
    pedals: list[PedalSpan] = []
    for tr_idx, tr in enumerate(mid.tracks):
        abs_tick = 0
        active: dict[int, tuple[float, int]] = {}
        pedal_down: float | None = None
        for msg in tr:
            abs_tick += msg.time
            t_sec = tick_to_sec(abs_tick)
            if msg.type == "note_on" and msg.velocity > 0:
                if msg.note in active:
                    st, vel = active.pop(msg.note)
                    if t_sec > st:
                        notes.append(RawNote(st, t_sec, msg.note, vel, tr_idx))
                active[msg.note] = (t_sec, msg.velocity)
            elif msg.type == "note_off" or (msg.type == "note_on" and msg.velocity == 0):
                if msg.note in active:
                    st, vel = active.pop(msg.note)
                    if t_sec > st:
                        notes.append(RawNote(st, t_sec, msg.note, vel, tr_idx))
            elif msg.type == "control_change" and msg.control == 64:
                if msg.value >= 64 and pedal_down is None:
                    pedal_down = t_sec
                elif msg.value < 64 and pedal_down is not None:
                    if t_sec - pedal_down >= 0.25:
                        pedals.append(PedalSpan(pedal_down, t_sec))
                    pedal_down = None
        for pitch_num, (st, vel) in active.items():
            notes.append(RawNote(st, st + 0.25, pitch_num, vel, tr_idx))

    notes.sort(key=lambda n: (n.start_sec, n.midi))
    return notes, pedals, bpm_first


def prune_overtone_ghosts(notes: list[RawNote], ks: key.Key | None) -> tuple[list[RawNote], int]:
    if not ks:
        return notes, 0
    scale_pcs = {p.pitchClass for p in ks.pitches}
    kept: list[RawNote] = []
    pruned = 0
    for n in notes:
        if n.velocity < 34 and (n.midi % 12) not in scale_pcs and (n.end_sec - n.start_sec) < 0.25:
            pruned += 1
            continue
        kept.append(n)
    return kept, pruned


def assign_ergonomic_hands(notes: list[RawNote], split_midi: int, preserve_tracks: bool) -> tuple[list[RawNote], list[RawNote]]:
    populated_tracks = sorted({n.track for n in notes})
    if preserve_tracks and len(populated_tracks) == 2:
        t0, t1 = populated_tracks[0], populated_tracks[1]
        mean0 = float(np.mean([n.midi for n in notes if n.track == t0]))
        mean1 = float(np.mean([n.midi for n in notes if n.track == t1]))
        rh_track, lh_track = (t0, t1) if mean0 >= mean1 else (t1, t0)
        return [n for n in notes if n.track == rh_track], [n for n in notes if n.track == lh_track]

    rh, lh = [], []
    i = 0
    while i < len(notes):
        j = i + 1
        while j < len(notes) and notes[j].start_sec - notes[i].start_sec <= 0.035:
            j += 1
        cluster = sorted(notes[i:j], key=lambda n: n.midi)
        if len(cluster) >= 2 and (cluster[-1].midi - cluster[0].midi) <= 11:
            avg_pitch = float(np.mean([n.midi for n in cluster]))
            (rh if avg_pitch >= split_midi - 1 else lh).extend(cluster)
        else:
            for n in cluster:
                (rh if n.midi >= split_midi else lh).append(n)
        i = j
    return rh, lh


def make_sec_to_quarter(bpm: float, anchors: list[list[float]] | None):
    if not anchors or len(anchors) < 2:
        return lambda sec: sec * (bpm / 60.0)
    pts = sorted([(float(a[0]), float(a[1])) for a in anchors], key=lambda x: x[0])

    def convert(sec: float) -> float:
        if sec <= pts[0][0]:
            return pts[0][1] + (sec - pts[0][0]) * (bpm / 60.0)
        for i in range(len(pts) - 1):
            t0, q0 = pts[i]
            t1, q1 = pts[i + 1]
            if sec <= t1 and t1 > t0:
                return q0 + ((sec - t0) / (t1 - t0)) * (q1 - q0)
        t_last, q_last = pts[-1]
        return q_last + (sec - t_last) * (bpm / 60.0)

    return convert


def snap_idiomatic_duration(raw_q: float, max_q: float, min_q: float = 0.25) -> float:
    capped = min(max(raw_q, min_q), max(min_q, max_q))
    valid = [d for d in IDIOMATIC_DURATIONS if d >= min_q and d <= max(min_q, max_q) + 1e-6]
    if not valid:
        return min_q
    return min(valid, key=lambda d: abs(d - capped))


def velocity_to_dynamic(vel: float) -> str:
    if vel < 34:
        return "pp"
    if vel < 50:
        return "p"
    if vel < 66:
        return "mp"
    if vel < 84:
        return "mf"
    if vel < 104:
        return "f"
    return "ff"


def is_pedaled(sec: float, pedals: list[PedalSpan]) -> bool:
    return any(p.start_sec - 0.05 <= sec <= p.end_sec for p in pedals)


def build_staff_stream(
    hand_notes: list[RawNote],
    staff_id: str,
    staff_clef: clef.Clef,
    bpm: float,
    sec_to_q,
    pedals: list[PedalSpan],
    divisor: int,
    bar_beats: float,
    add_articulations: bool,
) -> stream.PartStaff:
    part = stream.PartStaff(id=staff_id)
    part.insert(0.0, instrument.Piano())
    part.insert(0.0, staff_clef)

    by_onset: dict[float, list[RawNote]] = {}
    min_q = 1.0 / divisor
    for rn in hand_notes:
        q_start = max(0.0, round(sec_to_q(rn.start_sec) * divisor) / divisor)
        by_onset.setdefault(q_start, []).append(rn)

    onsets = sorted(by_onset.keys())
    for idx, q_start in enumerate(onsets):
        rns = by_onset[q_start]
        # Clamp end to next onset AND remaining beats in the current bar so we never get double-dotted cross-bar soup
        next_q = onsets[idx + 1] if idx + 1 < len(onsets) else q_start + bar_beats
        bar_end = (int(q_start // bar_beats) + 1) * bar_beats
        rem_in_bar = max(min_q, bar_end - q_start)
        gap_to_next = max(min_q, next_q - q_start)
        max_q = min(gap_to_next, rem_in_bar)

        raw_q_dur = float(np.median([max(min_q, sec_to_q(r.end_sec) - sec_to_q(r.start_sec)) for r in rns]))
        q_dur = snap_idiomatic_duration(raw_q_dur, max_q=max_q, min_q=min_q)

        # Keep chord within playable 10th (<= 16 semitones) by retaining upper voice if stray bass leaked
        unique_pitches = sorted({r.midi for r in rns})
        while len(unique_pitches) >= 2 and (unique_pitches[-1] - unique_pitches[0]) > 16:
            unique_pitches.pop(0)

        avg_vel = int(round(float(np.mean([r.velocity for r in rns]))))
        raw_dur_sec = float(np.mean([r.end_sec - r.start_sec for r in rns]))
        gate_ratio = raw_dur_sec / max(q_dur * (60.0 / bpm), 1e-4)

        if len(unique_pitches) == 1:
            elem: note.NotRest = note.Note(pitch.Pitch(midi=unique_pitches[0]), quarterLength=q_dur)
        else:
            elem = chord.Chord([pitch.Pitch(midi=m) for m in unique_pitches], quarterLength=q_dur)
        elem.volume.velocity = avg_vel
        if add_articulations:
            if gate_ratio < 0.45 and q_dur <= 0.5 and not is_pedaled(rns[0].start_sec, pedals):
                elem.articulations.append(articulations.Staccato())
            elif avg_vel >= 108 and q_dur >= 0.5:
                elem.articulations.append(articulations.Accent())
        part.insert(q_start, elem)

    return part


def inject_bar_dynamics(rh_part: stream.PartStaff, all_notes: list[RawNote], sec_to_q, beats_per_bar: float) -> None:
    if not all_notes:
        return
    bar_vels: dict[int, list[int]] = {}
    for n in all_notes:
        b = max(0, int(sec_to_q(n.start_sec) // beats_per_bar))
        bar_vels.setdefault(b, []).append(n.velocity)

    last_dyn = ""
    last_bar = -99
    for b in sorted(bar_vels.keys()):
        dyn = velocity_to_dynamic(float(np.mean(bar_vels[b])))
        if dyn != last_dyn and (b == 0 or b - last_bar >= 2):
            d_obj = dynamics.Dynamic(dyn)
            d_obj.volumeScalar = DYN_TO_SOUND.get(dyn, 80) / 127.0
            rh_part.insert(b * beats_per_bar, d_obj)
            last_dyn = dyn
            last_bar = b


def package_mxl(xml_bytes: bytes, out_path: Path) -> None:
    container_xml = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<container>\n'
        '  <rootfiles>\n'
        '    <rootfile full-path="score.xml" media-type="application/vnd.recordare.musicxml+xml"/>\n'
        '  </rootfiles>\n'
        '</container>\n'
    ).encode("utf-8")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(out_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("META-INF/container.xml", container_xml)
        zf.writestr("score.xml", xml_bytes)


def polish_midi_to_mxl(midi_path: Path, spec: dict, out_path: Path) -> dict:
    raw_notes, pedals, detected_bpm = load_midi_events(midi_path)
    prune_ms = float(spec.get("prune_ghost_ms", 40.0))
    prune_vel = int(spec.get("prune_ghost_velocity", 20))
    filtered = [n for n in raw_notes if (n.end_sec - n.start_sec) * 1000.0 >= prune_ms and n.velocity >= prune_vel]
    if not filtered:
        filtered = raw_notes

    if spec.get("trim_leading_silence", True) and filtered:
        offset = float(spec.get("start_offset_sec", filtered[0].start_sec))
        if offset > 0:
            filtered = [
                RawNote(max(0.0, n.start_sec - offset), max(0.01, n.end_sec - offset), n.midi, n.velocity, n.track)
                for n in filtered
            ]
            pedals = [PedalSpan(max(0.0, p.start_sec - offset), max(0.01, p.end_sec - offset)) for p in pedals if p.end_sec > offset]

    explicit_key = key.Key(spec["key_signature"]) if spec.get("key_signature") else None
    filtered, overtone_pruned = prune_overtone_ghosts(filtered, explicit_key)

    bpm = float(spec.get("bpm") or detected_bpm or 100.0)
    divisor = int(spec.get("quantize_divisor", 4))
    split_midi = int(spec.get("split_midi", 60))
    preserve_tracks = bool(spec.get("preserve_tracks", False))
    time_sig_str = str(spec.get("time_signature", "4/4"))
    ts = meter.TimeSignature(time_sig_str)
    bar_beats = float(ts.barDuration.quarterLength)
    sec_to_q = make_sec_to_quarter(bpm, spec.get("beat_anchors"))

    rh_notes, lh_notes = assign_ergonomic_hands(filtered, split_midi, preserve_tracks)
    rh_part = build_staff_stream(rh_notes, "P1-Staff1", clef.TrebleClef(), bpm, sec_to_q, pedals, divisor, bar_beats, bool(spec.get("add_articulations", True)))
    lh_part = build_staff_stream(lh_notes, "P1-Staff2", clef.BassClef(), bpm, sec_to_q, pedals, divisor, bar_beats, bool(spec.get("add_articulations", True)))

    rh_part.insert(0.0, ts)
    lh_part.insert(0.0, meter.TimeSignature(time_sig_str))
    rh_part.insert(0.0, tempo.MetronomeMark(text=spec.get("tempo_text") or None, number=round(bpm, 1)))
    if bool(spec.get("add_dynamics", True)):
        inject_bar_dynamics(rh_part, filtered, sec_to_q, bar_beats)

    score = stream.Score()
    score.metadata = metadata.Metadata()
    score.metadata.title = str(spec.get("title") or midi_path.stem)
    score.metadata.composer = str(spec.get("composer") or "")
    score.insert(0.0, rh_part)
    score.insert(0.0, lh_part)
    score.insert(0.0, layout.StaffGroup([rh_part, lh_part], name="Piano", abbreviation="Pno.", symbol="brace"))

    ks = explicit_key or score.analyze("key")
    rh_part.insert(0.0, ks)
    lh_part.insert(0.0, key.Key(ks.tonic.name, ks.mode))

    score.makeMeasures(inPlace=True)
    for part in score.parts:
        for m in part.getElementsByClass(stream.Measure):
            m.makeRests(fillGaps=True, inPlace=True)
            try:
                m.makeBeams(inPlace=True)
            except Exception:
                pass
    score.makeTies(inPlace=True)

    tmp_xml = out_path.with_suffix(".musicxml")
    score.write("musicxml", fp=str(tmp_xml))
    xml_bytes = tmp_xml.read_bytes()
    tmp_xml.unlink(missing_ok=True)
    package_mxl(xml_bytes, out_path)

    return {
        "out_path": str(out_path),
        "title": score.metadata.title,
        "composer": score.metadata.composer,
        "bpm": bpm,
        "key_signature": str(ks),
        "time_signature": time_sig_str,
        "rh_notes": len(rh_notes),
        "lh_notes": len(lh_notes),
        "pruned_ghosts": (len(raw_notes) - len(filtered)),
        "overtone_pruned": overtone_pruned,
        "pedal_spans_detected": len(pedals),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Idiomatic Piano Master MIDI -> Maestro .mxl engraver.")
    parser.add_argument("midi", help="Input MIDI file")
    parser.add_argument("--spec", help="Optional JSON arrangement spec")
    parser.add_argument("--out", required=True, help="Output .mxl file path")
    args = parser.parse_args()
    spec = json.loads(Path(args.spec).read_text(encoding="utf-8")) if args.spec else {}
    print(json.dumps(polish_midi_to_mxl(Path(args.midi).expanduser().resolve(), spec, Path(args.out).expanduser().resolve()), indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
