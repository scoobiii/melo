"""Multi-stem music separation using the six-source Demucs model.

The htdemucs_6s model estimates vocals, drums, bass, guitar, piano and other.
These are model source classes, not guaranteed isolated physical instruments.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import importlib


STEMS_BY_MODEL = {"htdemucs": ("vocals", "drums", "bass", "other"), "htdemucs_6s": ("vocals", "drums", "bass", "other", "guitar", "piano")}


@dataclass(frozen=True)
class InstrumentSeparationResult:
    input_path: Path
    stems: dict[str, Path]
    model: str
    device: str


def separate_instruments(
    input_path: str | Path,
    output_dir: str | Path,
    *,
    model: str = "htdemucs",
    device: str = "cpu",
    segment: float | None = 7.8,
    shifts: int = 1,
) -> InstrumentSeparationResult:
    """Estimate six stems from a locally available audio file.

    Demucs performs model inference; this wrapper does not download audio.
    Outputs are WAV files named <track>_<stem>.wav. Existing outputs are
    rejected to avoid accidental replacement.
    """
    src = Path(input_path).expanduser().resolve()
    out = Path(output_dir).expanduser().resolve()
    if not src.exists():
        raise FileNotFoundError(f"Audio não encontrado: {src}")
    if not src.is_file() or src.stat().st_size == 0:
        raise ValueError(f"Entrada de áudio inválida: {src}")
    if shifts < 1:
        raise ValueError("shifts deve ser >= 1")
    if segment is not None and (segment <= 0 or segment > 7.8):
        raise ValueError("segment deve ser > 0 e <= 7.8 para modelos HT")
    if model not in STEMS_BY_MODEL:
        raise ValueError(f"Modelo não suportado: {model}")
    if model != "htdemucs_6s":
        raise ValueError("A separação de seis fontes exige model='htdemucs_6s'")

    out.mkdir(parents=True, exist_ok=True)
    track_dir = out / model / src.stem
    stem_names = STEMS_BY_MODEL[model]
    expected = {name: out / f"{src.stem}_{name.upper()}.wav" for name in stem_names}
    existing = [path for path in expected.values() if path.exists()]
    if existing:
        raise FileExistsError(
            "Saídas já existem; escolha outro diretório ou remova-as explicitamente: "
            + ", ".join(str(path) for path in existing)
        )

    try:
        backend = importlib.import_module("demucs.separate")
    except ImportError as exc:
        raise RuntimeError(
            "Dependência opcional ausente. Instale com: pip install demucs"
        ) from exc

    argv = ["-n", model, "-d", device, "--out", str(out), "--shifts", str(shifts)]
    if segment is not None:
        argv.extend(["--segment", str(segment)])
    argv.append(str(src))
    backend.main(argv)

    missing = [name for name in stem_names if not (track_dir / f"{name}.wav").is_file()]
    if missing:
        raise RuntimeError(
            f"Demucs não produziu todas as fontes esperadas em {track_dir}: "
            + ", ".join(missing)
        )

    # Publish only after every backend stem has been verified.
    for name, destination in expected.items():
        destination.write_bytes((track_dir / f"{name}.wav").read_bytes())

    return InstrumentSeparationResult(
        input_path=src, stems=expected, model=model, device=device
    )
