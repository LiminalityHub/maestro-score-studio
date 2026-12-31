#!/usr/bin/env python3
"""Cross-platform (macOS/Windows/Linux) environment bootstrapper for maestro-score-studio."""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path


def venv_python(venv_dir: Path) -> Path:
    if os.name == "nt":
        return venv_dir / "Scripts" / "python.exe"
    return venv_dir / "bin" / "python"


def run(cmd: list[str]) -> None:
    print("+", " ".join(cmd))
    subprocess.run(cmd, check=True)


def main() -> int:
    parser = argparse.ArgumentParser(description="Bootstrap isolated Python environment for maestro-score-studio.")
    parser.add_argument("--with-demucs", action="store_true", help="Install optional Demucs for mixed-audio stem isolation")
    args = parser.parse_args()

    cache_dir = Path(os.environ.get("MAESTRO_SKILL_CACHE", Path.home() / ".cache" / "maestro-score-studio"))
    venv_dir = cache_dir / "venv"
    cache_dir.mkdir(parents=True, exist_ok=True)

    uv_bin = shutil.which("uv")
    py_bin = venv_python(venv_dir)

    if uv_bin:
        if not py_bin.exists():
            run([uv_bin, "venv", "--python", "3.11", str(venv_dir)])
        install_prefix = [uv_bin, "pip", "install", "--python", str(py_bin)]
    else:
        if not py_bin.exists():
            run([sys.executable, "-m", "venv", str(venv_dir)])
        install_prefix = [str(py_bin), "-m", "pip", "install", "--upgrade"]

    core_packages = [
        "setuptools<81",
        "torch<2.10",
        "torchaudio<2.10",
        "yt-dlp",
        "mido",
        "music21",
        "numpy",
        "pypdfium2",
        "pytest",
        "transkun",
    ]
    run(install_prefix + core_packages)

    if args.with_demucs:
        run(install_prefix + ["demucs"])

    print(f"\nReady. Python interpreter: {py_bin}")
    run(
        [
            str(py_bin),
            "-c",
            (
                "import torch, transkun, music21, mido, pypdfium2; "
                "dev = 'mps' if torch.backends.mps.is_available() else ('cuda' if torch.cuda.is_available() else 'cpu'); "
                "print(f'PyTorch {torch.__version__} ({dev}) | music21 {music21.__version__} | pypdfium2 ready')"
            ),
        ]
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
