# AOC Light Control

Unofficial open-source lighting control for AOC monitors. Reverse-engineered Light FX protocol, device drivers and third-party integrations.

Control the built-in RGB lighting of supported AOC monitors without G-Menu. The first implementation adds native WinUSB support to [Glowback](https://github.com/Ilyomix/glowback), enabling screen-reactive ambient lighting.

## Compatibility

| Monitor | USB VID:PID | Status |
| --- | --- | --- |
| AOC AGON PRO AG276UZD | 05F6:AC37 | Hardware-tested |
| Other AOC monitors | Varies | Not tested |

The tested USB device reports a product name containing AG276QZD2 even though the actual monitor is AG276UZD. Do not infer support from that string. Other models with matching WinUSB identifiers may work, but firmware and protocol compatibility must be established before enabling them. AG276QZD2 has separately documented native HID LampArray support in Glowback.

## Current features

- Direct RGB control using the existing Windows WinUSB driver.
- One logical color zone, whole-screen average ambient lighting.
- Maximum hardware brightness with software RGB brightness adjustment.
- Approximately 30 updates per second in the continuous protocol benchmark (29.29 Hz measured at a 30 Hz target; maximum-brightness revision separately confirmed working).
- Glowback's screen capture, HDR processing, color settings and profiles.

## Try the Glowback preview

Requires Windows 10/11, Python 3.9+ with the Windows Python launcher, the monitor USB upstream cable, and internet access on first build.

1. Download this repository as a ZIP and extract it.
2. Exit G-Menu, OpenRGB and any running Glowback instance.
3. Open `integrations/glowback` and run `list-aoc.cmd`.
4. Check for the supported device and AG276UZD screen.
5. Run `start-aoc.cmd` to open the preview.
6. Quit through the tray or run `stop-aoc.cmd`. Use G-Menu to restore the previous lighting if necessary.

The builder fetches a pinned Glowback 0.8.0 source blob and checks its Git blob hash before patching it. It does not replace the original installation or install a driver. Do not run both versions together. Preview settings/logs use a separate folder.

## Development

- [Protocol notes](docs/protocol.md): captured control-transfer structure, brightness, timing and known limitations.
- [Glowback integration](integrations/glowback): WinUSB backend, reproducible preview builder and launchers.

Run the eight protocol/mock tests from the integration directory with `python test_backend.py`. These tests do not exercise physical USB hardware.

Manual hardware testing on AG276UZD, confirmed by the maintainer on 2026-11-30: sleep/wake, USB reconnect, pause/exit and sustained HDR/game usage passed. These results are separate from the automated protocol/mock tests and do not establish compatibility with other monitor models.

## Roadmap

- [x] Reverse-engineer static RGB updates and hardware brightness.
- [x] Validate continuous RGB updates on AG276UZD.
- [x] Publish a working Glowback preview.
- [x] Verify sleep/wake, USB reconnect, pause/exit and sustained HDR/game usage.
- [ ] Prepare an upstream Glowback pull request.
- [ ] Extract a reusable C++ protocol implementation and contribute OpenRGB support.
- [ ] Investigate native Hyperion and HyperHDR integrations.
- [ ] Research individual LED control and additional monitor models.
- [ ] Explore Windows Dynamic Lighting compatibility.

## Contributing

Compatibility reports are welcome. Include the exact monitor model, firmware version if available, USB VID/PID/interface, Windows version, and observed behavior. Do not post unsanitized USB captures or personal device identifiers. Do not experiment with arbitrary register writes or firmware updates.

## License and attribution

Original project code and documentation are MIT-licensed; see [LICENSE](LICENSE). Glowback is an independent MIT-licensed project by [Ilyomix](https://github.com/Ilyomix/glowback). The preview patches its source locally; Glowback itself is not distributed in this repository. Preserve upstream license notices when distributing modified Glowback.

AOC and Light FX are names used to identify the relevant products and feature. This project is not affiliated with or endorsed by AOC.
