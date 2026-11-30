# Development

`aoc_light_control` is the canonical AOC implementation. It is independent of Glowback,
uses only Python's standard library and has no import-time Windows or USB activity.

- `protocol.py`: observed packets, validation and timing tokens.
- `controller.py`: sequencing, rate limiting, release and resource lifecycle.
- `winusb.py`: device discovery and exclusive access to the verified MI_00 interface.
- `cli.py`: standalone list, diagnose, color, off and release commands.
- `integrations/glowback/aoc_adapter.py`: thin adapter using Glowback's device interface.

Run from the repository root:

```powershell
python -m unittest discover -s tests -v
python integrations/glowback/test_backend.py
python -m aoc_light_control --version
python -m aoc_light_control list
```

Tests inject a fake USB transport and exercise captured packet bytes, timing wrap,
partial failures, retry, disconnect cleanup, rate limiting, interface filtering,
exclusive ownership, command-line validation and handle cleanup. They never write
to hardware. Device list and diagnostics are read-only.

## Glowback integration

The maintained preview lives in the `Sillanmaki/glowback` fork. Its vendored package
and adapter must be refreshed with its `tools/vendor_aoc.py`, using this repository
at a reviewed commit. The manifest records that commit and SHA-256 hashes. Never
edit the bundled protocol independently in the fork.

`integrations/glowback/build.py` remains a legacy preview builder for the pinned
upstream 0.8.0 source. It bundles the local core alongside its generated file.
Use the maintained fork for new builds; the builder is retained for reproducibility.

## Hardware validation for the standalone-core refactor

The original protocol was visually validated on an AG276UZD. Earlier preview
tests covered sleep/wake, reconnect and HDR/game usage. The separately compiled
OpenRGB harness was visually confirmed and measured 150 frames in 6.889 s
(21.77 Hz). Those results do not validate this new Python core or its changed
exclusive-open behaviour. They also do not validate other monitor models.

Before calling the refactor hardware-tested, check:

1. Read-only discovery, then red, green, blue, white and black.
2. At least 30 minutes of screen-average output; record the actual rate.
3. Pause/resume, quit, sleep/wake and USB unplug/replug.
4. A second controller cannot interleave commands while the first holds MI_00.
5. Cleanup succeeds after errors and the device can be reopened.

Restoring a particular previous G-Menu effect remains unverified. The captured
release sequence is not a snapshot/restore mechanism.
