#!/usr/bin/env python3
"""Stage 2: Extract high-resolution piano MIDI (Transkun + optional Demucs) and musical profile."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlparse

import mido
import numpy as np


def is_url(value: str) -> bool:
    parsed = urlparse(value)
    return parsed.scheme in ("http", "https") and bool(parsed.netloc)


def detect_torch_device() -> str:
    try:
        import torch

        if torch.backends.mps.is_available():
            return "mps"
        if torch.cuda.is_available():
            return "cuda"
    except Exception:
        pass
    return "cpu"


def run_checked(cmd: list[str], label: str) -> None:
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if proc.returncode != 0:
        raise RuntimeError(f"{label} failed (exit {proc.returncode}):\n{proc.stderr.strip()}")


def download_audio(url: str, out_dir: Path) -> Path:
    target = out_dir / "source_audio.wav"
    run_checked(
        [
            "yt-dlp",
            "--no-playlist",
            "-x",
            "--audio-format",
            "wav",
            "--audio-quality",
            "0",
            "-o",
            str(out_dir / "source_audio.%(ext)s"),
            url,
        ],
        "yt-dlp audio download",
    )
    if not target.exists():
        wavs = sorted(out_dir.glob("source_audio*.wav"))
        if not wavs:
            raise FileNotFoundError("yt-dlp did not produce a WAV file.")
        target = wavs[0]
    return target


def isolate_piano_stem(audio_path: Path, out_dir: Path, device: str) -> Path:
    stems_dir = out_dir / "demucs_out"
    run_checked(
        [
            sys.executable,
            "-m",
            "demucs",
            "-n",
            "htdemucs_6s",
            "--two-stems",
            "piano",
            "-d",
            device,
            "-o",
            str(stems_dir),
            str(audio_path),
        ],
        "Demucs piano stem isolation",
    )
    piano_wav = next(stems_dir.rglob("piano.wav"), None)
    if not piano_wav:
        raise FileNotFoundError("Demucs finished but piano.wav was not found.")
    return piano_wav


def run_transkun(audio_path: Path, midi_out: Path, device: str) -> None:
    transkun_bin = Path(sys.executable).parent / "transkun"
    cmd = (
        [str(transkun_bin), str(audio_path), str(midi_out), "--device", device]
        if transkun_bin.exists()
        else [sys.executable, "-m", "transkun.transcribe", str(audio_path), str(midi_out), "--device", device]
    )
    run_checked(cmd, "Transkun piano transcription")


def estimate_bpm_from_onsets(onsets: list[float]) -> float:
    if len(onsets) < 8:
        return 100.0
    iois = np.diff(np.sort(onsets))
    iois = iois[(iois >= 0.12) & (iois <= 1.5)]
    if len(iois) == 0:
        return 100.0
    best_bpm = 100.0
    best_score = -1.0
    for bpm in range(56, 176):
        beat = 60.0 / bpm
        sub = beat / 2.0
        dist = np.minimum(iois % sub, sub - (iois % sub)) / sub
        score = float(np.mean(np.exp(-12.0 * dist)))
        if score > best_score:
            best_score = score
            best_bpm = float(bpm)
    return best_bpm


def analyze_midi(midi_path: Path) -> dict:
    mid = mido.MidiFile(str(midi_path))
    tempo = 500000
    t_sec = 0.0
    onsets: list[float] = []
    velocities: list[int] = []
    pitches: list[int] = []
    pedal_downs = 0

    for msg in mido.merge_tracks(mid.tracks):
        t_sec += mido.tick2second(msg.time, mid.ticks_per_beat, tempo)
        if msg.type == "set_tempo":
            tempo = msg.tempo
        elif msg.type == "note_on" and msg.velocity > 0:
            onsets.append(t_sec)
            velocities.append(msg.velocity)
            pitches.append(msg.note)
        elif msg.type == "control_change" and msg.control == 64 and msg.value >= 64:
            pedal_downs += 1

    est_bpm = estimate_bpm_from_onsets(onsets)
    bar_sec = (60.0 / est_bpm) * 4.0
    bar_vels: dict[int, list[int]] = {}
    for t, v in zip(onsets, velocities):
        b = int(t // bar_sec) + 1
        bar_vels.setdefault(b, []).append(v)

    bar_dynamics = [
        {"bar": b, "mean_velocity": round(float(np.mean(vs)), 1), "note_count": len(vs)}
        for b, vs in sorted(bar_vels.items())
    ]

    return {
        "midi_path": str(midi_path),
        "duration_seconds": round(t_sec, 2),
        "note_count": len(onsets),
        "pedal_down_events": pedal_downs,
        "estimated_bpm": est_bpm,
        "pitch_min": min(pitches) if pitches else None,
        "pitch_max": max(pitches) if pitches else None,
        "velocity_min": min(velocities) if velocities else None,
        "velocity_median": round(float(np.median(velocities)), 1) if velocities else None,
        "velocity_max": max(velocities) if velocities else None,
        "bar_dynamics": bar_dynamics[:64],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Extract piano MIDI and musical analysis from YouTube or audio.")
    parser.add_argument("source", help="YouTube URL or local audio/video file")
    parser.add_argument("--out-dir", required=True, help="Output directory")
    parser.add_argument("--demucs", action="store_true", help="Isolate piano stem with Demucs before Transkun")
    parser.add_argument("--device", default="auto", choices=["auto", "mps", "cuda", "cpu"])
    args = parser.parse_args()

    out_dir = Path(args.out_dir).expanduser().resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    device = detect_torch_device() if args.device == "auto" else args.device

    audio_path = download_audio(args.source, out_dir) if is_url(args.source) else Path(args.source).expanduser().resolve()
    if args.demucs:
        audio_path = isolate_piano_stem(audio_path, out_dir, device)

    midi_out = out_dir / "transcribed.mid"
    run_transkun(audio_path, midi_out, device)
    analysis = analyze_midi(midi_out)
    analysis["device_used"] = device
    analysis["demucs_used"] = args.demucs

    (out_dir / "analysis.json").write_text(json.dumps(analysis, indent=2), encoding="utf-8")
    print(json.dumps(analysis, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
