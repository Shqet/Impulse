import pytest

from test import convert_dat


def test_legacy_conversion_preserves_header_and_payload(tmp_path):
    source = tmp_path / "original.DAT"
    destination = tmp_path / "converted.DAT"
    header = bytes(range(256)) * 2
    first = b"a" * 960
    second = b"b" * 960
    source.write_bytes(header + first + bytes(64) + second + bytes(64))

    convert_dat(source, destination)
    assert destination.read_bytes() == header + first + second

    with pytest.raises(FileExistsError):
        convert_dat(source, destination)
    assert destination.read_bytes() == header + first + second


def test_legacy_conversion_rejects_partial_header(tmp_path):
    source = tmp_path / "original.DAT"
    destination = tmp_path / "converted.DAT"
    source.write_bytes(bytes(511))

    with pytest.raises(ValueError, match="complete header"):
        convert_dat(source, destination)
    assert not destination.exists()
