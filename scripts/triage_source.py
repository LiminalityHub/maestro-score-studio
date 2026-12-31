#!/usr/bin/env python3
"""Stage 1: Triage a YouTube URL or local file and extract sample frames + metadata."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlparse


def is_url(value: str) -> bool:
    parsed = urlparse(value)
    return parsed.scheme in ("http", "https") and bool(parsed.netloc)


def run_cmd(cmd: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(cmd, capture_output=True, text=True, check=False)


def triage_youtube(url: str, out_dir: Path) -> dict:
    meta_proc = run_cmd(["yt-dlp", "--dump-single-json", "--no-playlist", url])
    if meta_proc.returncode != 0:
        raise RuntimeError(f"yt-dlp metadata failed: {meta_proc.stderr.strip()}")
    meta = json.loads(meta_proc.stdout)

    duration = float(meta.get("duration") or 0)
    title = (meta.get("title") or "Untitled").strip()
    uploader = (meta.get("uploader") or meta.get("channel") or "").strip()

    # Download a tiny low-res video (<=360p) to sample 3 frames quickly for visual triage.
    sample_video = out_dir / "triage_sample.mp4"
    dl_proc = run_cmd(
        [
            "yt-dlp",
            "--no-playlist",
            "-f",
            "worst[ext=mp4]/worst",
            "-o",
            str(sample_video),
            url,
        ]
    )

    frames: list[str] = []
    if dl_proc.returncode == 0 and sample_video.exists() and duration > 0:
        stamps = [duration * 0.15, duration * 0.45, duration * 0.75]
        for idx, ts in enumerate(stamps, start=1):
            frame_path = out_dir / f"frame_{idx}.jpg"
            ff = run_cmd(
                [
                    "ffmpeg",
                    "-y",
                    "-ss",
                    f"{ts:.2f}",
                    "-i",
                    str(sample_video),
                    "-frames:v",
                    "1",
                    "-q:v",
                    "4",
                    str(frame_path),
                ]
            )
            if ff.returncode == 0 and frame_path.exists():
                frames.append(str(frame_path))
        sample_video.unlink(missing_ok=True)

    lower_title = title.lower()
    hint = "unknown"
    if any(k in lower_title for k in ("sheet music", "sheets", "score", "spartito")):
        hint = "likely-sheet-video"
    elif any(k in lower_title for k in ("synthesia", "piano tutorial", "falling notes")):
        hint = "likely-synthesia"
    elif any(k in lower_title for k in ("piano cover", "solo piano", "piano version")):
        hint = "likely-solo-piano"

    return {
        "source_type": "youtube",
        "url": url,
        "title": title,
        "uploader": uploader,
        "duration_seconds": duration,
        "title_hint": hint,
        "sample_frames": frames,
        "next_step": "Inspect sample_frames visually to confirm solo-piano vs mixed-audio vs synthesia vs sheet-video.",
    }


def triage_local(path_str: str) -> dict:
    p = Path(path_str).expanduser().resolve()
    if not p.exists():
        raise FileNotFoundError(f"Input file not found: {p}")
    ext = p.suffix.lower()
    kind_map = {
        ".mid": "local-midi",
        ".midi": "local-midi",
        ".xml": "local-xml",
        ".musicxml": "local-xml",
        ".mxl": "local-xml",
        ".mscz": "local-mscz",
        ".pdf": "local-pdf",
        ".png": "local-image",
        ".jpg": "local-image",
        ".jpeg": "local-image",
        ".webp": "local-image",
        ".heic": "local-image",
        ".tiff": "local-image",
        ".mp3": "local-audio",
        ".wav": "local-audio",
        ".m4a": "local-audio",
        ".flac": "local-audio",
        ".ogg": "local-audio",
        ".mp4": "local-video",
        ".mov": "local-video",
        ".webm": "local-video",
    }
    return {
        "source_type": kind_map.get(ext, "unknown"),
        "path": str(p),
        "title": p.stem,
        "extension": ext,
        "size_bytes": p.stat().st_size,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Triage a YouTube URL or local score/audio file.")
    parser.add_argument("source", help="YouTube URL or local file path")
    parser.add_argument("--out-dir", required=True, help="Working directory for triage output")
    args = parser.parse_args()

    out_dir = Path(args.out_dir).expanduser().resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    result = triage_youtube(args.source, out_dir) if is_url(args.source) else triage_local(args.source)
    triage_file = out_dir / "triage.json"
    triage_file.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
