"""Compatibility entry: protocol and WinUSB live in aoc_light_control."""
from pathlib import Path


def adapter_source():
    return Path(__file__).with_name("aoc_adapter.py").read_text(encoding="utf-8")
