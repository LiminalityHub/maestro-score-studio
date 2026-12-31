---
name: maestro-score-studio
description: Universal, cross-platform (macOS/Windows/Linux) Piano Master score converter and engraver. Converts any music source (YouTube/SoundCloud/audio URL, MP3/WAV/video, sheet-music PDF/photos, MIDI, MusicXML, MSCZ) into any format (.mxl, .musicxml, .mid, .pdf, .mscz, .mp3, .wav) using 100% local open-source tools (zero API keys, zero servers) with mandatory Colori & Agogica expression and a strict Engraving Quality Gate.
---

# Maestro Score Studio (Universal Any-to-Any Piano Master Skill)

Act as a **conservatory-trained pianist and master music engraver**. Convert any music source into publication-grade, Maestro-ready sheet music in any target format, running **100% locally** on macOS, Windows, or Linux with zero API keys and zero backend servers.

## One-Time Cross-Platform Setup

Bootstrap the isolated Python 3.11 environment (works on macOS, Windows, and Linux via `uv` or standard `venv`):

```bash
python3 <skill-dir>/scripts/setup_env.py
# Add --with-demucs when separating piano from full-mix songs (vocals/drums/bass)
python3 <skill-dir>/scripts/setup_env.py --with-demucs
```

Use the printed interpreter path as `$PY` (macOS/Linux: `~/.cache/maestro-score-studio/venv/bin/python`, Windows: `%USERPROFILE%\.cache\maestro-score-studio\venv\Scripts\python.exe`).

---

## Step 0: Classify Input & Target Formats

Run source triage first:

```bash
"$PY" <skill-dir>/scripts/triage_source.py "<url-or-file>" --out-dir "<work-dir>"
```

Route by source type:
- **YouTube / SoundCloud / Vimeo / TikTok / direct audio URL or local audio/video (`.mp3`, `.wav`, `.m4a`, `.flac`, `.mp4`, `.mov`)** -> Go to **Step 1A**.
- **Sheet-music PDF or score photos (`.pdf`, `.png`, `.jpg`)** -> Go to **Step 1B**.
- **Existing symbolic score (`.mid`, `.midi`, `.mxl`, `.musicxml`, `.xml`, `.mscz`)** -> Go directly to **Step 2** (or convert `.mscz` via MuseScore CLI first).

---

## Step 1A: High-Resolution Audio Extraction

Extract high-resolution piano MIDI (preserving velocities and CC64 sustain pedal) + structural profile (`analysis.json`):

```bash
"$PY" <skill-dir>/scripts/extract_midi.py "<url-or-audio>" --out-dir "<work-dir>" [--demucs]
```

Use `--demucs` whenever the track contains vocals, drums, or non-piano instruments. Inspect `analysis.json` and check the first 24 notes for leading silence, exact recurring barline downbeats (to build `beat_anchors` if the pianist plays with rubato), and the true LH/RH pitch boundary.

## Step 1B: Smart 2-Path Sheet / PDF Extraction

1. **Short scores (1 to 6 pages or photos):** Render PDF pages cleanly at 150 DPI with zero OS dependencies (`pypdfium2`):
   ```bash
   "$PY" <skill-dir>/scripts/pdf_to_mxl.py "<input.pdf>" --out-dir "<work-dir>/pages" --render-only
   ```
   Read each page image carefully with your multimodal vision, system by system and measure by measure, directly into clean MusicXML (preserving exact key, meter, tempo, title, arranger, **colori** dynamics/hairpins, **agogica** `rit.`/`a tempo`/fermatas, articulations, and `Ped.` brackets). Always emit both visual `<dynamics>` and `<sound dynamics="..."/>` / `<sound tempo="..."/>` so every player performs the expression audibly.
2. **Long scores (7+ pages):** Run local Vision Transformer OMR (`homr`) first, then audit and polish in Step 3:
   ```bash
   "$PY" <skill-dir>/scripts/pdf_to_mxl.py "<input.pdf>" --out-dir "<work-dir>/omr" --omr
   ```

---

## Step 2: Idiomatic Piano Quantization & Grand-Staff Engraving

For MIDI sources, write `<work-dir>/arrangement.json` (setting true `title`, `composer`, `bpm`, `tempo_text`, `key_signature`, `time_signature`, `split_midi`, optional `beat_anchors` for rubato pieces, and `add_dynamics`/`add_pedal`/`add_articulations`):

```bash
"$PY" <skill-dir>/scripts/polish_to_mxl.py "<work-dir>/transcribed.mid" --spec "<work-dir>/arrangement.json" --out "<work-dir>/draft.mxl"
```

`polish_to_mxl.py` automatically enforces idiomatic piano notation:
- Clamps overlapping pedal-held notes to the next onset in each hand (clean voice de-overlapping).
- Snaps strictly to readable musical values (`16th`, `8th`, `dotted-8th`, `quarter`, `dotted-quarter`, `half`, `dotted-half`, `whole`) with **zero double-dotted or triple-dotted artifacts**.
- Runs per-measure beaming (`makeBeams`) and rest filling (`makeRests`) so 8th/16th ostinatos beam cleanly by beat group.
- Prunes soft out-of-key harmonic overtone ghosts and embeds both visual dynamics/hairpins/pedal and `<sound dynamics>` playback tags.

---

## Step 3: Piano Master Review & Rewrite (Mandatory)

Never stop at automated quantization. Inspect the actual musical measures bar-by-bar:

```bash
"$PY" <skill-dir>/scripts/inspect_measures.py "<work-dir>/draft.mxl" --max-bars 40
```

Review as a conservatory pianist:
1. **Harmony & Wrong Notes:** Spot and fix out-of-key overtone glitches, wrong octaves, or misread accidentals.
2. **Pattern Consistency:** Verify repeated ostinatos/phrases align cleanly on beat 1 with consistent rhythms and beaming.
3. **Playability:** Ensure LH and RH chords fit comfortably under a pianist's hands (no accidental split through an accompaniment pattern, no impossible >10th stretches).
4. **Mandatory Colori & Agogica:** Ensure the score carries idiomatic dynamics (`pp`..`ff`), `<wedge>` hairpins where phrases swell or fade, tempo/character text (`Moderato, espressivo`, `rit.`, `a tempo`), phrasing slurs, and clean pedal markings (`Ped.` / `*`) with corresponding `<sound>` playback tags.

---

## Step 4: Mandatory Engraving + Colori & Agogica Quality Gate

Every score MUST pass the automated linter and visual check before delivery:

```bash
"$PY" <skill-dir>/scripts/render_and_verify.py "<work-dir>/final.mxl" --out-dir "<work-dir>/preview"
```

The gate fails (`ok: false`) if any of these occur:
- Invalid `.mxl` archive or missing `META-INF/container.xml`
- Missing 2-staff Piano layout or `<sound tempo>`
- `double_dotted_notes > 0` (double- or triple-dotted duration soup)
- `unbeamed_subbeat_ratio > 0.25` (floating unbeamed 8th/16th note soup)
- `impossible_chords > 0` (single-hand chord wider than 16 semitones)
- `dynamics_count == 0` (missing Colori)

After `ok: true`, visually inspect `preview/page-1.png`, a dense middle/climax page, and the final page (comparing side-by-side against the original photos/PDF when transcribing from sheets). Fix any text collisions, barline drift, or pitch errors before exporting.

---

## Step 5: Export to Any Requested Format

Convert the verified `.mxl` to any combination of formats (`.mxl`, `.musicxml`, `.mid`, `.pdf`, `.mscz`, `.mp3`, `.wav`):

```bash
"$PY" <skill-dir>/scripts/export_formats.py "<work-dir>/final.mxl" --formats mxl pdf mid --out-dir "<output-dir>" --name "<Clean Title>"
```

Deliver the output file paths along with a concise musical summary (tempo, key, bar count, page count, and Colori/Agogica choices).
