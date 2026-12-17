#!/usr/bin/env python3
"""Prepare an authorized local audio file for MELO.

Creates a high-quality MP3 copy and a 16 kHz mono PCM WAV for Whisper.
This intentionally does not download or extract media from streaming platforms.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any


class PrepError(RuntimeError):
    """Expected, actionable preparation failure."""


def run(command: list[str], *, timeout: int = 24 * 60 * 60) -> str:
    try:
        result = subprocess.run(
            command, check=False, text=True, stdout=subprocess.PIPE,
            stderr=subprocess.PIPE, timeout=timeout,
        )
    except FileNotFoundError as exc:
        raise PrepError(f"Executável não encontrado: {command[0]}") from exc
    except subprocess.TimeoutExpired as exc:
        raise PrepError(f"Tempo limite excedido: {command[0]}") from exc
    if result.returncode:
        detail = (result.stderr or result.stdout).strip()
        raise PrepError(f"Comando falhou ({result.returncode}): {detail[-3000:]}")
    return result.stdout


def probe(path: Path) -> dict[str, Any]:
    raw = run([
        "ffprobe", "-v", "error", "-select_streams", "a:0",
        "-show_entries", "stream=codec_name,sample_rate,channels:format=duration,size", "-of", "json", str(path),
    ], timeout=120)
    try:
        data = json.loads(raw)
        streams = data.get("streams") or []
        duration = float((data.get("format") or {}).get("duration") or 0)
        size = int((data.get("format") or {}).get("size") or 0)
    except (ValueError, TypeError, json.JSONDecodeError) as exc:
        raise PrepError(f"Metadados inválidos em {path}") from exc
    if not streams or duration <= 0 or size <= 0:
        raise PrepError(f"Arquivo sem faixa de áudio válida ou vazio: {path}")
    stream = streams[0]
    return {
        "codec": stream.get("codec_name"),
        "sample_rate": int(stream.get("sample_rate") or 0),
        "channels": int(stream.get("channels") or 0),
        "duration_seconds": duration,
        "size_bytes": size,
    }


def temp_path(directory: Path, suffix: str) -> Path:
    fd, name = tempfile.mkstemp(prefix=".melo-", suffix=suffix, dir=directory)
    os.close(fd)
    return Path(name)


def prepare(source: Path, out_dir: Path, force: bool = False) -> tuple[Path, Path]:
    source = source.expanduser().resolve()
    out_dir = out_dir.expanduser().resolve()
    if not source.exists() or not source.is_file():
        raise PrepError(f"Entrada não encontrada ou não é arquivo: {source}")
    if source.stat().st_size == 0:
        raise PrepError("Arquivo de entrada está vazio.")
    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        raise PrepError("Instale FFmpeg e ffprobe e confirme que estão no PATH.")

    source_info = probe(source)
    out_dir.mkdir(parents=True, exist_ok=True)
    stem = source.stem or "audio"
    mp3 = out_dir / f"{stem}.melo.mp3"
    wav = out_dir / f"{stem}.melo_16k_mono.wav"
    manifest_path = out_dir / f"{stem}.melo.json"
    targets = (mp3, wav, manifest_path)

    if not force and any(p.exists() for p in targets):
        raise PrepError(
            "Saída já existe; nada foi sobrescrito. Use --force para substituir: "
            + ", ".join(str(p) for p in targets if p.exists())
        )
    if any(p == source for p in targets):
        raise PrepError("A saída não pode sobrescrever o arquivo original.")

    tmp_mp3 = temp_path(out_dir, ".mp3")
    tmp_wav = temp_path(out_dir, ".wav")
    try:
        run([
            "ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-y",
            "-i", str(source), "-map", "0:a:0", "-vn", "-sn", "-dn",
            "-c:a", "libmp3lame", "-b:a", "192k", str(tmp_mp3),
        ])
        run([
            "ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-y",
            "-i", str(source), "-map", "0:a:0", "-vn", "-sn", "-dn",
            "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", str(tmp_wav),
        ])

        mp3_info, wav_info = probe(tmp_mp3), probe(tmp_wav)
        for label, info in (("MP3", mp3_info), ("WAV", wav_info)):
            if abs(info["duration_seconds"] - source_info["duration_seconds"]) > 2.0:
                raise PrepError(f"Duração do {label} diverge mais de 2s da origem.")
        if mp3_info["codec"] != "mp3":
            raise PrepError("Validação falhou: o arquivo convertido não é MP3.")
        if (wav_info["codec"] != "pcm_s16le"
                or wav_info["sample_rate"] != 16000 or wav_info["channels"] != 1):
            raise PrepError("Validação falhou: WAV não está em PCM 16 kHz mono.")

        manifest = {
            "source": str(source),
            "source_info": source_info,
            "mp3": {"path": str(mp3), **mp3_info},
            "whisper_wav": {"path": str(wav), **wav_info},
            "validation": "PASS",
        }
        manifest_tmp = temp_path(out_dir, ".json")
        backups: dict[Path, Path] = {}
        published: list[Path] = []
        try:
            manifest_tmp.write_text(
                json.dumps(manifest, indent=2, ensure_ascii=False) + "\\n",
                encoding="utf-8",
            )
            staged = ((tmp_mp3, mp3), (tmp_wav, wav), (manifest_tmp, manifest_path))
            if not force and any(target.exists() for _, target in staged):
                raise PrepError("Uma saída apareceu durante a execução; publicação cancelada.")
            if force:
                for _, target in staged:
                    if target.exists():
                        backup = temp_path(out_dir, ".backup")
                        backup.unlink()
                        os.replace(target, backup)
                        backups[target] = backup
            for temporary, target in staged:
                os.replace(temporary, target)
                published.append(target)
        except Exception:
            for target in published:
                target.unlink(missing_ok=True)
            for target, backup in backups.items():
                if backup.exists():
                    os.replace(backup, target)
            raise
        else:
            for backup in backups.values():
                backup.unlink(missing_ok=True)
        finally:
            manifest_tmp.unlink(missing_ok=True)
        return mp3, wav
    finally:
        tmp_mp3.unlink(missing_ok=True)
        tmp_wav.unlink(missing_ok=True)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("audio", type=Path, help="Arquivo local de áudio que você tem direito de usar")
    parser.add_argument("--out-dir", type=Path, default=Path("output/prepared"))
    parser.add_argument("--force", action="store_true", help="Substitui saídas anteriores após validar as novas")
    args = parser.parse_args()
    try:
        mp3, wav = prepare(args.audio, args.out_dir, args.force)
    except (PrepError, OSError) as exc:
        print(f"ERRO: {exc}", file=sys.stderr)
        return 2
    print("PASS — arquivos convertidos e verificados:")
    print(f"MP3: {mp3}")
    print(f"WAV: {wav}")
    print(f"JSON: {wav.parent / (args.audio.stem + '.melo.json')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
