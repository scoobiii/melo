#!/usr/bin/env python3
"""MELO CLI: estimate vocals, drums, bass, guitar, piano and other stems."""
from __future__ import annotations

import argparse

from packages.separation.instruments import separate_instruments


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("audio", help="Arquivo local de áudio autorizado")
    parser.add_argument("--out", default="output/stems", help="Diretório de saída")
    parser.add_argument("--device", default="cpu", help="Dispositivo Demucs")
    parser.add_argument("--model", choices=("htdemucs", "htdemucs_6s"), default="htdemucs")
    parser.add_argument("--segment", type=float, default=7.8)
    parser.add_argument("--shifts", type=int, default=1)
    args = parser.parse_args()

    result = separate_instruments(
        args.audio, args.out, model=args.model, device=args.device,
        segment=args.segment, shifts=args.shifts,
    )
    for name, path in result.stems.items():
        print(f"{name.upper():8} : {path}")


if __name__ == "__main__":
    main()
