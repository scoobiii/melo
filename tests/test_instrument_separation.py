from pathlib import Path

import pytest

from packages.separation import instruments
from packages.separation.instruments import separate_instruments

STEM_NAMES = ("vocals", "drums", "bass", "other", "guitar", "piano")


def test_missing_input_rejected(tmp_path: Path):
    with pytest.raises(FileNotFoundError):
        separate_instruments(tmp_path / "missing.wav", tmp_path / "out")


def test_invalid_options_rejected(tmp_path: Path):
    src = tmp_path / "mix.wav"
    src.write_bytes(b"audio")
    with pytest.raises(ValueError, match="shifts"):
        separate_instruments(src, tmp_path / "out", shifts=0)
    with pytest.raises(ValueError, match="segment"):
        separate_instruments(src, tmp_path / "out", segment=0)
    with pytest.raises(ValueError, match="htdemucs_6s"):
        separate_instruments(src, tmp_path / "out", model="htdemucs")


def test_six_stems_are_published(tmp_path: Path, monkeypatch):
    src = tmp_path / "mix.wav"
    src.write_bytes(b"audio")
    out = tmp_path / "out"
    captured = {}

    class FakeDemucs:
        @staticmethod
        def main(argv):
            captured["argv"] = argv
            target = out / "htdemucs_6s" / "mix"
            target.mkdir(parents=True)
            for name in STEM_NAMES:
                (target / f"{name}.wav").write_bytes(name.encode())

    monkeypatch.setattr(instruments.importlib, "import_module", lambda _: FakeDemucs)
    result = separate_instruments(src, out, model="htdemucs_6s")

    assert set(result.stems) == set(STEM_NAMES)
    assert all(path.is_file() for path in result.stems.values())
    assert result.stems["vocals"].read_bytes() == b"vocals"
    assert result.stems["piano"].read_bytes() == b"piano"
    assert "-n" in captured["argv"]
    assert captured["argv"][captured["argv"].index("-n") + 1] == "htdemucs_6s"


def test_existing_output_is_not_overwritten(tmp_path: Path, monkeypatch):
    src = tmp_path / "mix.wav"
    src.write_bytes(b"audio")
    out = tmp_path / "out"
    out.mkdir()
    existing = out / "mix_VOCALS.wav"
    existing.write_bytes(b"keep")
    monkeypatch.setattr(
        instruments.importlib, "import_module",
        lambda _: pytest.fail("backend must not run when output exists"),
    )
    with pytest.raises(FileExistsError):
        separate_instruments(src, out)
    assert existing.read_bytes() == b"keep"
