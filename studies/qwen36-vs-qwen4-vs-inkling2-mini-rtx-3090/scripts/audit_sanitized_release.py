#!/usr/bin/env python3
"""Scan a release run archive for common local and runtime identifiers."""

from __future__ import annotations

import argparse
import gzip
import ipaddress
import re
import sys
from pathlib import Path


PATTERNS = {
    "local path": re.compile(rb"/(?:Users|Volumes|tmp)/"),
    "pod identifier field": re.compile(rb"(?i)(?:\"|\b)(?:pod[_ -]?id|podId)(?:\"|\b)"),
    "credential token": re.compile(
        rb"(?i)(?:hf_[A-Za-z0-9]{20,}|gh[pousr]_[A-Za-z0-9]{20,}|sk-[A-Za-z0-9_-]{20,}|xox[baprs]-[A-Za-z0-9-]{10,})"
    ),
    "SSH public key": re.compile(rb"ssh-(?:ed25519|rsa) AAAA[A-Za-z0-9+/=]{30,}"),
    "UUID": re.compile(
        rb"\b[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\b"
    ),
}
IPV4 = re.compile(rb"(?<![\w.])(?:\d{1,3}\.){3}\d{1,3}(?::\d+)?(?![\w.])")
PROHIBITED_PARTS = {"private", "pod-private", "local-evidence"}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("archive", type=Path, help="run archive directory to scan")
    root = parser.parse_args().archive.resolve()
    if not root.is_dir():
        parser.error(f"not a directory: {root}")

    findings: set[tuple[str, str]] = set()
    count = 0
    for path in root.rglob("*"):
        relative = path.relative_to(root)
        if any(part.casefold() in PROHIBITED_PARTS for part in relative.parts):
            findings.add((relative.as_posix(), "prohibited path"))
            continue
        if path.is_symlink():
            findings.add((relative.as_posix(), "symlink"))
            continue
        if not path.is_file():
            continue
        count += 1
        try:
            data = gzip.decompress(path.read_bytes()) if path.suffix.lower() == ".gz" else path.read_bytes()
        except (OSError, EOFError):
            findings.add((relative.as_posix(), "unreadable compressed file"))
            continue
        if b"\0" in data:
            continue
        for name, pattern in PATTERNS.items():
            if pattern.search(data):
                findings.add((relative.as_posix(), name))
        for match in IPV4.finditer(data):
            # llama.cpp verbose logs use four dotted numeric fields as a
            # timestamp immediately before the severity marker.
            if re.match(rb" [DIWEF] ", data[match.end():match.end() + 5]):
                continue
            raw = match.group(0).split(b":", 1)[0]
            try:
                address = ipaddress.ip_address(raw.decode("ascii"))
            except ValueError:
                continue
            if not address.is_loopback and not address.is_unspecified:
                findings.add((relative.as_posix(), "network address"))
                break

    for path, finding in sorted(findings):
        print(f"BLOCK {path}: {finding}")
    status = "FAIL" if findings else "PASS"
    print(f"{status}: {len(findings)} finding(s), {count} file(s) scanned")
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
