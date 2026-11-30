# AOC Light Control

Independent, unofficial RGB control for the AOC AG276UZD, using its existing
Windows WinUSB interface. No G-Menu, Glowback, new driver or third-party Python
dependency is required for the command-line controller.

## Compatibility

| Monitor | USB interface | Support |
| --- | --- | --- |
| AOC AGON PRO AG276UZD | 05F6:AC37 MI_00 | One verified protocol, one RGB zone |
| Other AOC models | Varies | Unverified; do not infer support from USB product names |

The tested device reports an AG276QZD2 product string even though the physical
monitor is AG276UZD. That string does not prove compatibility with AG276QZD2.
The vendor HID interface MI_02 is not used by this implementation.

## Standalone use

Requires Windows 10/11, Python 3.9+ and the monitor's USB upstream cable.
Download and extract this repository, then run from its root:

```powershell
python -m aoc_light_control list
python -m aoc_light_control diagnose --json
python -m aoc_light_control color FF0000 --seconds 5
python -m aoc_light_control color 00FF00
python -m aoc_light_control off
python -m aoc_light_control release
```

Close other lighting controllers before color, off or release commands. Discovery
and diagnostics do not open WinUSB or change the LEDs. They omit device paths and
serial identifiers. Use `--device 2` to select the second listed unit.

A color/off command without a duration sends one update and closes its handles
without a release. Timed color sends the captured release sequence afterwards,
including on Ctrl+C. Release does not guarantee restoration of the previous
G-Menu effect.

For Python integrations:

```python
from aoc_light_control import LightFXController
from aoc_light_control.winusb import enumerate_devices

devices = enumerate_devices()
controller = LightFXController.open(devices[0].path)
try:
    controller.set_color((255, 0, 128))
    # Send further colours here; sequence starts are limited to at most 30 Hz.
finally:
    try:
        controller.release()
    finally:
        controller.close()
```

The transport opens only the verified interface, with exclusive ownership.
The protocol is still a reverse-engineered implementation, not a vendor SDK.

## Glowback preview

Use the [maintained AOC fork](https://github.com/Sillanmaki/glowback/tree/chatgpt/aoc-standalone)
for screen-reactive lighting, HDR, brightness, profiles and its tray UI.
The fork bundles a reviewed, pinned copy of this package and a thin adapter.
The older `integrations/glowback/build.py` preview is retained for reproducibility.

## Validation and development

```powershell
python -m unittest discover -s tests -v
python integrations/glowback/test_backend.py
```

The automated tests exercise captured packets, lifecycle, WinUSB failure handling
and the CLI with mocked transports. They do not establish physical compatibility.

The original AG276UZD protocol and earlier Glowback preview have hardware
validation. **This standalone-core refactor still needs a fresh hardware test**,
particularly exclusive USB access, sleep/wake and reconnect.
See [development and test notes](docs/development.md) and the
[observed protocol](docs/protocol.md).

Individual LED control, additional models, an OpenRGB SDK bridge and a Windows
LampArray driver are separate future work. This version exposes one RGB zone.

## Contributing and licence

AOC protocol and transport changes belong in `aoc_light_control`; the canonical
Glowback adapter is `integrations/glowback/aoc_adapter.py`. Do not maintain a
second independent protocol implementation in a downstream application.

Include the physical monitor model, firmware if available, Windows version,
USB VID/PID/interface and visible test results in compatibility reports.
Do not publish unsanitised device identifiers or experiment with arbitrary
register writes or firmware updates.

MIT-licensed; see [LICENSE](LICENSE). AOC and Light FX identify the relevant
products. This project is not affiliated with AOC. Glowback is independently
MIT-licensed by [Ilyomix](https://github.com/Ilyomix/glowback).
