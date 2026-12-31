#!/usr/bin/env python3
"""Step 1B: Render PDF pages cleanly (pypdfium2, cross-platform) and optionally run local homr OMR."""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pypdfium2 as pdfium


def render_pdf_to_pngs(pdf_path: Path, out_dir: Path, dpi: int = 150) -> list[str]:
    out_dir.mkdir(parents=True, exist_ok=True)
    doc = pdfium.PdfDocument(str(pdf_path))
    scale = dpi / 72.0
    rendered: list[str] = []
    for idx in range(len(doc)):
        page = doc[idx]
        bitmap = page.render(scale=scale)
        pil_img = bitmap.to_pil()
        target = out_dir / f"page-{idx + 1}.png"
        pil_img.save(target)
        rendered.append(str(target))
    return rendered


def run_homr(input_path: Path, out_dir: Path) -> list[str]:
    uvx_bin = shutil.which("uvx")
    homr_bin = shutil.which("homr")
    if uvx_bin:
        cmd = [uvx_bin, "--from", "homr[cpu]", "homr", str(input_path)]
    elif homr_bin:
        cmd = [homr_bin, str(input_path)]
    else:
        raise RuntimeError("Neither 'uvx' nor 'homr' found on PATH. Install uv or run: pip install 'homr[cpu]'")

    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if proc.returncode != 0:
        raise RuntimeError(f"homr failed (exit {proc.returncode}): {proc.stderr.strip()}")

    xml_candidates = sorted(input_path.parent.glob(f"{input_path.stem}*.musicxml"))
    copied: list[str] = []
    for xml_file in xml_candidates:
        dest = out_dir / xml_file.name
        if xml_file.resolve() != dest.resolve():
            shutil.copy2(xml_file, dest)
        copied.append(str(dest))
    return copied


def main() -> int:
    parser = argparse.ArgumentParser(description="Render PDF score pages to PNG and optionally run local homr OMR.")
    parser.add_argument("source", help="Input PDF or sheet-music image (.pdf, .png, .jpg)")
    parser.add_argument("--out-dir", required=True, help="Output directory")
    parser.add_argument("--dpi", type=int, default=150, help="Render DPI for PDF pages (default 150)")
    parser.add_argument("--render-only", action="store_true", help="Only render PDF pages to PNG for Vision-First reading")
    parser.add_argument("--omr", action="store_true", help="Run local homr OMR after rendering")
    args = parser.parse_args()

    src = Path(args.source).expanduser().resolve()
    out_dir = Path(args.out_dir).expanduser().resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    if not src.exists():
        raise FileNotFoundError(f"File not found: {src}")

    ext = src.suffix.lower()
    pages = render_pdf_to_pngs(src, out_dir, dpi=args.dpi) if ext == ".pdf" else [str(src)]

    omr_outputs: list[str] = []
    if args.omr and not args.render_only:
        for page_img in pages:
            omr_outputs.extend(run_homr(Path(page_img), out_dir))

    result = {
        "source": str(src),
        "page_count": len(pages),
        "rendered_pages": pages,
        "omr_musicxml": omr_outputs,
        "recommended_mode": "vision-first" if len(pages) <= 6 else "homr-plus-spotcheck",
    }
    (out_dir / "pdf_extract.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
