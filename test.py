"""Legacy utility for stripping auxiliary words from recorded DAT files."""

import argparse
from pathlib import Path

from protocol import DAT_HEADER_SIZE, WIRE_SIZE, zet230_protocol


def convert_dat(source, destination):
    source = Path(source)
    destination = Path(destination)
    if source.resolve() == destination.resolve():
        raise ValueError("Input and output DAT files must be different")

    with source.open("rb") as original:
        header = original.read(DAT_HEADER_SIZE)
        if len(header) != DAT_HEADER_SIZE:
            raise ValueError("Input DAT file does not contain a complete header")
        with destination.open("xb") as converted:
            converted.write(header)
            while block := original.read(WIRE_SIZE):
                # Preserve the useful 960 bytes of every ADC block, in whole words.
                useful = block[:960]
                converted.write(useful[:len(useful) // 4 * 4])


def tmp():
    convert_dat("test.DAT", "test1.DAT")


def tmp1(header: bytes):
    zet230_protocol(header).print_all()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", nargs="?", default="test.DAT")
    parser.add_argument("destination", nargs="?", default="test1.DAT")
    args = parser.parse_args()
    convert_dat(args.source, args.destination)
