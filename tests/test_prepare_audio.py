from pathlib import Path
from unittest.mock import patch

import pytest

from scripts.prepare_audio import PrepError, prepare


SOURCE_INFO = {
    "codec": "aac", "sample_rate": 44100, "channels": 2,
    "duration_seconds": 60.0, "size_bytes": 1000,
}
MP3_INFO = {
    "codec": "mp3", "sample_rate": 44100, "channels": 2,
    "duration_seconds": 60.0, "size_bytes": 900,
}
WAV_INFO = {
    "codec": "pcm_s16le", "sample_rate": 16000, "channels": 1,
    "duration_seconds": 60.0, "size_bytes": 100000,
}


def _mock_environment(probe_results):
    return (
        patch("scripts.prepare_audio.shutil.which", return_value="/usr/bin/tool"),
        patch("scripts.prepare_audio.probe", side_effect=probe_results),
        patch("scripts.prepare_audio.run"),
    )


def test_prepare_creates_validated_outputs_and_manifest(tmp_path: Path):
    source = tmp_path / "recording.wav"
    source.write_bytes(b"authorized input")
    out = tmp_path / "out"
    which, probe, run = _mock_environment([SOURCE_INFO, MP3_INFO, WAV_INFO])
    with which, probe, run:
        mp3, wav = prepare(source, out)

    assert mp3.is_file()
    assert wav.is_file()
    assert (out / "recording.melo.json").is_file()
    assert source.read_bytes() == b"authorized input"


def test_existing_outputs_are_not_overwritten_without_force(tmp_path: Path):
    source = tmp_path / "recording.wav"
    source.write_bytes(b"original")
    out = tmp_path / "out"
    out.mkdir()
    existing = out / "recording.melo.mp3"
    existing.write_bytes(b"keep me")
    which, probe, run = _mock_environment([SOURCE_INFO])
    with which, probe, run, pytest.raises(PrepError, match="já existe"):
        prepare(source, out)

    assert existing.read_bytes() == b"keep me"


def test_invalid_wav_prevents_all_output_publication(tmp_path: Path):
    source = tmp_path / "recording.wav"
    source.write_bytes(b"authorized input")
    out = tmp_path / "out"
    invalid_wav = {**WAV_INFO, "sample_rate": 44100}
    which, probe, run = _mock_environment([SOURCE_INFO, MP3_INFO, invalid_wav])
    with which, probe, run, pytest.raises(PrepError, match="WAV não está"):
        prepare(source, out)

    assert not (out / "recording.melo.mp3").exists()
    assert not (out / "recording.melo_16k_mono.wav").exists()
    assert not (out / "recording.melo.json").exists()


def test_force_replaces_previous_outputs_only_after_validation(tmp_path: Path):
    source = tmp_path / "recording.wav"
    source.write_bytes(b"authorized input")
    out = tmp_path / "out"
    out.mkdir()
    old_mp3 = out / "recording.melo.mp3"
    old_mp3.write_bytes(b"old")
    which, probe, run = _mock_environment([SOURCE_INFO, MP3_INFO, WAV_INFO])
    with which, probe, run:
        mp3, wav = prepare(source, out, force=True)

    assert mp3.read_bytes() != b"old"
    assert wav.is_file()
    assert (out / "recording.melo.json").is_file()
    assert not list(out.glob("*.backup"))
