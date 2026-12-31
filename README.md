# Maestro Score Studio

**Turn any piano recording, sheet music PDF, photo, or link into clean, playable piano sheet music, 100% free and private on your computer.**

Built by [Liminality](https://liminalityhub.com) for **[Maestro](https://maestro.liminalityhub.com)** (and works great with MuseScore, forScore, or printing).

**[Open Maestro](https://maestro.liminalityhub.com)** · **[Import a Score in Maestro](https://maestro.liminalityhub.com/songs)** · **[Liminality](https://liminalityhub.com)**

<p align="center">
  <a href="https://maestro.liminalityhub.com">
    <img src="assets/maestro-practice-preview.png" alt="Public-domain J.S. Bach MusicXML score open in Maestro Practice Studio with dynamics, fingerings, Edit score, and practice controls" width="100%" />
  </a>
</p>

- **100% Local & Private**: Runs directly on your Mac, Windows, or Linux computer. Your files never get uploaded to a server.
- **No Subscriptions or API Keys**: Uses free, open-source music tools behind the scenes.
- **Musical Results, Not Messy Robots**: Splits Right Hand and Left Hand cleanly, groups notes into readable beats, and adds dynamics (`pp` to `ff`), tempo, and pedal marks so the score is genuinely playable.

---

## How It Works

```mermaid
flowchart LR
    A["Your Source\n(Audio, Link, PDF, Photo, MIDI)"] --> B["Maestro Score Studio\n(100% Local AI Skill)"]
    B --> C["Engraving Quality Gate\n(Grand Staff, Beaming, Dynamics)"]
    C --> D["Your Output\n(.mxl, .pdf, .mscz, .mid, .mp3)"]
    D --> E["Practice in Maestro\n(Sheet, Roll, Wait Mode, 3D Hands)"]
```

---

## What Can It Convert?

| What You Give It | What You Can Get Back |
| :--- | :--- |
| **Piano recording** (`.mp3`, `.wav`, `.m4a`, voice memo) | **Maestro Practice Score** (`.mxl` / `.musicxml`) |
| **YouTube or audio/video link** | **Printable Sheet Music** (`.pdf`) |
| **PDF or photos of printed sheet music** (`.pdf`, `.png`, `.jpg`) | **MuseScore Project** (`.mscz`) |
| **MIDI file** (`.mid`) | **MIDI File** (`.mid`) |
| **Existing MusicXML or MuseScore file** | **Practice Audio** (`.mp3` / `.wav`) |

---

## Quick Start (3 Easy Steps)

This tool is an **AI Assistant Skill**. You do not need to write code: once you add it to your AI assistant (such as Antigravity, Claude Code, Cursor, or Codex), you just drop a file or paste a link and ask in plain English (or Italian, or any language).

### Step 1: Install the 2 Free Helper Apps (One Time Only)

1. **[MuseScore 4](https://musescore.org/en/download)** (free) so the skill can render crisp sheet music pages and export PDFs.
2. **FFmpeg** (free audio helper):
   - **Mac**: Open Terminal and paste `brew install ffmpeg`
   - **Windows**: Open PowerShell and paste `winget install Gyan.FFmpeg`
   - **Linux**: Run `sudo apt install ffmpeg`

*(You also need [Python 3.11+](https://www.python.org/downloads/) installed, which most Macs and AI coding tools already have.)*

### Step 2: Add the Skill to Your AI Assistant

Paste this command in your terminal:

```bash
npx skills add LiminalityHub/maestro-score-studio
```

Or simply open your AI assistant and tell it:

> *"Install the skill from https://github.com/LiminalityHub/maestro-score-studio"*

### Step 3: Drop a File or Link and Ask!

Once installed, just talk to your AI assistant naturally. Here are examples you can copy and paste:

- *"Convert these 4 photos of my sheet music into a Maestro `.mxl` file with dynamics and pedal markings."*
- *"Turn this piano recording (`recording.m4a`) into a clean `.mxl` for Maestro and a printable `.pdf`."*
- *"Clean up this `.mid` file so the left and right hands make sense and export it as `.mxl` and `.pdf`."*
- *"Convert this `.mxl` score into `.mscz` and `.mp3` so I can listen to it."*

Then open **[Maestro](https://maestro.liminalityhub.com/songs)**, click **Import Score**, and drop your `.mxl` file to practice with sheet music, Piano Roll, Wait Mode, 3D Hands, and live MIDI feedback.

---

## Good to Know

- **First run takes 1 to 2 minutes**: The very first time you transcribe audio, the skill automatically creates its own private workspace on your computer and downloads the open-source piano transcription model. Every run after that is fast (and uses Apple Silicon GPU acceleration automatically on M1/M2/M3/M4 Macs).
- **Nothing clutters your system**: All Python packages stay isolated inside `~/.cache/maestro-score-studio/venv`.
- **Edit directly in Maestro**: If you want to tweak a hand assignment, fix a wrong note, or delete an extra note after importing, click **Edit score** right inside [Maestro](https://maestro.liminalityhub.com).

---

<details>
<summary><strong>For Developers & Power Users</strong></summary>

### Manual Clone

```bash
git clone https://github.com/LiminalityHub/maestro-score-studio.git ~/.agents/skills/maestro-score-studio
```

### Bootstrap the Isolated Environment Manually

```bash
python3 scripts/setup_env.py
```

Add `--with-demucs` if you also want stem separation for mixed (non-solo) recordings.

### Run the Built-In Pipeline Test

```bash
~/.cache/maestro-score-studio/venv/bin/pytest tests/test_pipeline.py -v
```

### Engraving Quality Gate

Every score passes `scripts/render_and_verify.py` before export:
- Grand staff integrity (Treble + Bass)
- Tempo (`<sound tempo="..."/>`) and dynamics present
- `0` double-dotted or triple-dotted rhythmic clutter
- `0` physically impossible single-hand chord spans (`> 14` semitones)
- `<= 25%` unbeamed 8th/16th notes
- Visual PNG page check rendered via MuseScore 4

</details>

---

## Copyright & Responsible Use

Maestro Score Studio runs **100% locally** on your own machine. It does not host, stream, or redistribute any audio, video, or sheet music, and it collects zero telemetry.

You are responsible for ensuring you have the right to transcribe, convert, or study any recording, URL, PDF, or score you provide (for example, your own recordings, public-domain pieces, Creative Commons material, or personal study copies permitted by law).

## License

MIT License. See [LICENSE](LICENSE) for details. Third-party local tools invoked at runtime (such as MuseScore, FFmpeg, Transkun, `music21`, and `yt-dlp`) remain subject to their own respective licenses.
