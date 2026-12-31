#!/usr/bin/env python3
"""Step 3: Print a musician-readable bar-by-bar inspection of a MusicXML (.mxl/.xml) score."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from music21 import chord, converter, dynamics, note, stream


def fmt_elem(e) -> str:
    dur = round(float(e.quarterLength), 2)
    if isinstance(e, note.Rest):
        return f"r({dur})"
    if isinstance(e, chord.Chord):
        names = "+".join(p.nameWithOctave for p in e.pitches)
        return f"[{names}]({dur})"
    if isinstance(e, note.Note):
        return f"{e.pitch.nameWithOctave}({dur})"
    return ""


def main() -> int:
    parser = argparse.ArgumentParser(description="Inspect a score bar-by-bar like a pianist.")
    parser.add_argument("score", help="Path to .mxl or .musicxml score")
    parser.add_argument("--start-bar", type=int, default=1)
    parser.add_argument("--max-bars", type=int, default=32)
    args = parser.parse_args()

    s = converter.parse(str(Path(args.score).expanduser().resolve()))
    parts = list(s.parts)
    print(f"Title: {s.metadata.title if s.metadata else ''} | Parts: {len(parts)}")
    if not parts:
        return 1

    rh_measures = {m.number: m for m in parts[0].getElementsByClass(stream.Measure)}
    lh_measures = {m.number: m for m in parts[1].getElementsByClass(stream.Measure)} if len(parts) > 1 else {}

    all_nums = sorted(set(rh_measures.keys()) | set(lh_measures.keys()))
    selected = [n for n in all_nums if n >= args.start_bar][: args.max_bars]
    for num in selected:
        rm = rh_measures.get(num)
        lm = lh_measures.get(num)
        dyns = [d.value for d in (rm.getElementsByClass(dynamics.Dynamic) if rm else [])]
        rh_str = " ".join(x for x in (fmt_elem(e) for e in (rm.notesAndRests if rm else [])) if x) or "rest"
        lh_str = " ".join(x for x in (fmt_elem(e) for e in (lm.notesAndRests if lm else [])) if x) or "rest"
        dyn_tag = f" [{'/'.join(dyns)}]" if dyns else ""
        print(f"Bar {num:>3}{dyn_tag} | RH: {rh_str} || LH: {lh_str}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
