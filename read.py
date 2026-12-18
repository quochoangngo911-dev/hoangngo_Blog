#!/usr/bin/env python3
"""CLI reader and encoder for Base64-encoded entries in hoangngo_Blog."""

from __future__ import annotations

import argparse
import base64
import binascii
from pathlib import Path
import sys

IGNORED_NAMES = {
    "README.md",
    "read.py",
    "LICENSE",
    "LICENSE.md",
    "LICENSE.txt",
}

IGNORED_SUFFIXES = {
    ".py",
    ".md",
    ".json",
    ".yml",
    ".yaml",
    ".toml",
    ".ini",
    ".cfg",
    ".lock",
    ".sh",
    ".png",
    ".jpg",
    ".jpeg",
    ".gif",
    ".svg",
    ".pdf",
}


def configure_utf8_stdout() -> None:
    """Ensure UTF-8 output on platforms where default stdout encoding differs."""
    if hasattr(sys.stdout, "reconfigure"):
        try:
            sys.stdout.reconfigure(encoding="utf-8")
        except (ValueError, OSError):
            pass


def decode_base64_chunk(chunk: str) -> str:
    """Decode a single Base64 string into UTF-8 text."""
    cleaned = "".join(chunk.split())
    if not cleaned:
        return ""
    raw = base64.b64decode(cleaned, validate=True)
    return raw.decode("utf-8")


def decode_entry_text(raw_text: str) -> list[str]:
    """Decode either line-by-line independent Base64 blocks or wrapped Base64."""
    lines = [line.strip() for line in raw_text.splitlines() if line.strip()]
    if not lines:
        return []

    # Case 1: Each non-empty line is an independent Base64 payload
    # (e.g., "The Way of What is to Come").
    try:
        return [decode_base64_chunk(line) for line in lines]
    except (binascii.Error, UnicodeDecodeError):
        pass

    # Case 2: Standard line-wrapped Base64 (e.g., 76-character MIME lines).
    joined = "".join(lines)
    return [decode_base64_chunk(joined)]


def is_valid_base64_entry(path: Path) -> bool:
    """Return True if the file exists and decodes cleanly as Base64 UTF-8."""
    try:
        raw_text = path.read_text(encoding="utf-8")
        blocks = decode_entry_text(raw_text)
        return len(blocks) > 0
    except (OSError, binascii.Error, UnicodeDecodeError):
        return False


def discover_entries(repo_dir: Path) -> list[Path]:
    """Find Base64-encoded entry files in the repository root."""
    entries: list[Path] = []
    for item in sorted(repo_dir.iterdir(), key=lambda p: p.name.casefold()):
        if not item.is_file():
            continue
        if item.name.startswith(".") or item.name in IGNORED_NAMES:
            continue
        if item.suffix.lower() in IGNORED_SUFFIXES:
            continue
        if is_valid_base64_entry(item):
            entries.append(item)
    return entries


def format_size(num_bytes: int) -> str:
    """Format file size in a compact human-readable string."""
    if num_bytes < 1024:
        return f"{num_bytes} B"
    return f"{num_bytes / 1024:.1f} KB"


def display_entry(path: Path) -> None:
    """Decode and print a single entry to stdout."""
    raw_text = path.read_text(encoding="utf-8")
    blocks = decode_entry_text(raw_text)

    border = "=" * 72
    print(border)
    print(f"ENTRY: {path.name}")
    print(border)
    for idx, block in enumerate(blocks):
        if idx > 0:
            print("\n" + "-" * 72 + "\n")
        print(block.strip())
    print()


def resolve_target(target: str, entries: list[Path], repo_dir: Path) -> Path | None:
    """Resolve a user argument by 1-based index, path, exact name, or partial name."""
    if target.isdigit():
        index = int(target) - 1
        if 0 <= index < len(entries):
            return entries[index]

    direct_path = Path(target)
    if direct_path.is_file():
        return direct_path

    repo_path = repo_dir / target
    if repo_path.is_file():
        return repo_path

    lowered = target.casefold()
    for entry in entries:
        if entry.name.casefold() == lowered:
            return entry

    matches = [entry for entry in entries if lowered in entry.name.casefold()]
    if len(matches) == 1:
        return matches[0]
    if len(matches) > 1:
        print(f"Multiple entries match '{target}':", file=sys.stderr)
        for match in matches:
            print(f"  - {match.name}", file=sys.stderr)
        return None

    return None


def print_list(entries: list[Path]) -> None:
    """Print numbered list of discovered entries."""
    if not entries:
        print("No Base64-encoded entries found in this directory.")
        return

    print("Available entries:\n")
    for idx, entry in enumerate(entries, start=1):
        size_str = format_size(entry.stat().st_size)
        print(f"  [{idx}] {entry.name} ({size_str})")
    print()


def interactive_menu(entries: list[Path]) -> int:
    """Run an interactive terminal menu to browse and decode entries."""
    if not entries:
        print("No Base64-encoded entries found in this directory.")
        return 1

    while True:
        print_list(entries)
        try:
            choice = input("Select an entry number (or 'q' to quit): ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            return 0

        if choice.lower() in {"q", "quit", "exit"}:
            return 0

        selected = resolve_target(choice, entries, entries[0].parent)
        if selected is None:
            print(f"Invalid selection: '{choice}'. Please try again.\n")
            continue

        print()
        display_entry(selected)


def encode_file(source: Path) -> int:
    """Encode a UTF-8 text file into a single-line Base64 string on stdout."""
    if not source.is_file():
        print(f"File not found: {source}", file=sys.stderr)
        return 1
    data = source.read_text(encoding="utf-8").encode("utf-8")
    print(base64.b64encode(data).decode("ascii"))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Decode and read Base64-encoded entries in hoangngo_Blog."
    )
    parser.add_argument(
        "entry",
        nargs="?",
        help="Entry filename, partial name, or index number to decode.",
    )
    parser.add_argument(
        "-l",
        "--list",
        action="store_true",
        help="List all available Base64-encoded entries.",
    )
    parser.add_argument(
        "-a",
        "--all",
        action="store_true",
        help="Decode and print all entries.",
    )
    parser.add_argument(
        "-e",
        "--encode",
        metavar="FILE",
        help="Encode a UTF-8 text file to Base64 and print to stdout.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    configure_utf8_stdout()
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.encode:
        return encode_file(Path(args.encode))

    repo_dir = Path(__file__).resolve().parent
    entries = discover_entries(repo_dir)

    if args.list:
        print_list(entries)
        return 0

    if args.all:
        if not entries:
            print("No Base64-encoded entries found in this directory.")
            return 1
        for entry in entries:
            display_entry(entry)
        return 0

    if args.entry:
        target = resolve_target(args.entry, entries, repo_dir)
        if target is None:
            print(f"Entry not found: {args.entry}", file=sys.stderr)
            return 1
        try:
            display_entry(target)
        except (binascii.Error, UnicodeDecodeError) as exc:
            print(f"Failed to decode '{target.name}': {exc}", file=sys.stderr)
            return 1
        return 0

    return interactive_menu(entries)


if __name__ == "__main__":
    raise SystemExit(main())