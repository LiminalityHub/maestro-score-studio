# Maestro Score Studio

An agent-agnostic, cross-platform (macOS, Windows, Linux) AI Agent Skill for converting local audio, recordings, sheet-music PDFs/photos, MIDI, and MusicXML into clean, Maestro-ready piano scores (`.mxl`, `.musicxml`, `.mid`, `.pdf`, `.mscz`, `.mp3`, `.wav`) using **100% local open-source tools**, with zero API keys and zero backend servers.

Built by [Liminality](https://github.com/LiminalityHub) for [Maestro](https://github.com/LiminalityHub).

## Features

- **Any-to-Any Score Conversion**: Accepts local audio (`.mp3`, `.wav`, `.m4a`, `.flac`, `.ogg`), video (`.mp4`, `.mov`), audio/video URLs, sheet-music PDFs and photos (`.pdf`, `.png`, `.jpg`), MIDI (`.mid`), MusicXML (`.mxl`, `.musicxml`), and MuseScore (`.mscz`).
- **Idiomatic Piano Engraving**: Quantizes raw performances onto clean musical grids, groups beams properly, splits Right Hand / Left Hand ergonomically, eliminates impossible chord spans and double-dotted clutter, and preserves rubato phrasing via beat anchors.
- **Mandatory Colori & Agogica**: Adds expressive dynamics (`pp` through `ff`, hairpins), articulation, tempo markings (`<sound tempo="..."/>`), and pedal lines so scores look and sound musical in Maestro and MuseScore.
- **Strict Visual & Structural Quality Gate**: Renders every output page via MuseScore 4 and enforces objective readability metrics (`0` double-dotted notes, `0` impossible chords, `<= 25%` unbeamed sub-beat ratio, grand staff integrity) before shipping.
- **Multi-Format Export**: Exports to `.mxl`, `.musicxml`, `.mid`, `.pdf`, `.mscz`, `.mp3`, and `.wav`.

## Installation

Install with the Agent Skills CLI (works with Antigravity, Claude Code, Codex, Cursor, and other `SKILL.md`-compatible agents):

```bash
npx skills add LiminalityHub/maestro-score-studio
```

Or clone directly into your agent's skills directory:

```bash
git clone https://github.com/LiminalityHub/maestro-score-studio.git ~/.agents/skills/maestro-score-studio
```

## Local Prerequisites

The skill bootstraps its own isolated Python virtual environment in `~/.cache/maestro-score-studio/venv` (Python 3.11, PyTorch, Transkun, `music21`, `pypdfium2`, `mido`, `yt-dlp`). You only need:

- **Python 3.11+** (or `uv`)
- **FFmpeg** (`brew install ffmpeg` on macOS, `winget install Gyan.FFmpeg` on Windows, `apt install ffmpeg` on Linux)
- **MuseScore 4** (for PDF/PNG rendering, quality-gate verification, and `.mscz`/`.pdf`/`.mp3`/`.wav` export)

Bootstrap the local environment once:

```bash
python3 scripts/setup_env.py
```

## Running Tests

```bash
~/.cache/maestro-score-studio/venv/bin/pytest tests/test_pipeline.py -v
```

## Copyright & Responsible Use

Maestro Score Studio runs **100% locally** on your own machine. It does not host, stream, or redistribute any audio, video, or sheet music, and it collects zero telemetry.

You are solely responsible for ensuring that you have the legal right to transcribe, convert, or study any recording, URL, PDF, or score you provide (for example, your own recordings, public-domain works, Creative Commons material, or legally permitted personal practice copies).

## License

MIT License. See [LICENSE](LICENSE) for details. Third-party local tools invoked at runtime (such as MuseScore, FFmpeg, Transkun, `music21`, and `yt-dlp`) remain subject to their own respective licenses.
