#!/usr/bin/env python3
"""Step 5: Universal exporter converting a verified .mxl into any target format(s)."""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

from music21 import converter

from render_and_verify import extract_xml, find_musescore_cli


def export_score(mxl_path: Path, formats: list[str], out_dir: Path, base_name: str) -> dict[str, str]:
    out_dir.mkdir(parents=True, exist_ok=True)
    mscore = find_musescore_cli()
    outputs: dict[str, str] = {}

    for fmt in [f.lower().lstrip(".") for f in formats]:
        dest = out_dir / f"{base_name}.{fmt}"
        if fmt == "mxl":
            if mxl_path.resolve() != dest.resolve():
                shutil.copy2(mxl_path, dest)
            outputs[fmt] = str(dest)
        elif fmt in ("musicxml", "xml"):
            dest.write_text(extract_xml(mxl_path), encoding="utf-8")
            outputs[fmt] = str(dest)
        elif fmt in ("pdf", "mscz", "mp3", "wav"):
            if not mscore:
                raise RuntimeError(f"Exporting to .{fmt} requires MuseScore 4 CLI installed locally.")
            subprocess.run([mscore, "-o", str(dest), str(mxl_path)], capture_output=True, text=True, check=False, timeout=120)
            if not dest.exists():
                raise RuntimeError(f"MuseScore failed to produce {dest}")
            outputs[fmt] = str(dest)
        elif fmt in ("mid", "midi"):
            if mscore:
                subprocess.run([mscore, "-o", str(dest), str(mxl_path)], capture_output=True, text=True, check=False, timeout=120)
            if not dest.exists():
                s = converter.parse(str(mxl_path))
                s.write("midi", fp=str(dest))
            outputs[fmt] = str(dest)
        else:
            raise ValueError(f"Unsupported export format: {fmt}")

    return outputs


def main() -> int:
    parser = argparse.ArgumentParser(description="Export a verified .mxl score to any format(s).")
    parser.add_argument("mxl", help="Input verified .mxl file")
    parser.add_argument("--formats", nargs="+", required=True, help="Target formats: mxl musicxml mid pdf mscz mp3 wav")
    parser.add_argument("--out-dir", required=True, help="Output directory")
    parser.add_argument("--name", help="Base filename without extension (defaults to input stem)")
    args = parser.parse_args()

    mxl_path = Path(args.mxl).expanduser().resolve()
    out_dir = Path(args.out_dir).expanduser().resolve()
    base_name = args.name or mxl_path.stem
    outputs = export_score(mxl_path, args.formats, out_dir, base_name)
    print(json.dumps({"outputs": outputs}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
