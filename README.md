# AOC Light Control

Unofficial RGB control for the AOC AG276UZD through its existing Windows WinUSB
interface. Supports one whole-monitor colour zone.

## Use

Requires Windows 10/11, Python 3.9+ and the monitor's USB upstream cable.
Run these commands from the extracted repository:

```powershell
python -m aoc_light_control list
python -m aoc_light_control color FF0000 --seconds 5
python -m aoc_light_control off
python -m aoc_light_control release
```

`diagnose --json` provides device information for support. Discovery does not
change the LEDs. Close other lighting apps before changing colours.

Without `--seconds`, a colour command closes its handles without sending release.
Timed colour sends the captured release sequence afterwards. Restoring a previous
G-Menu effect is not guaranteed.

For screen-reactive lighting, use [Glowback AOC](https://github.com/Sillanmaki/glowback/tree/chatgpt/aoc-standalone).
Its Windows installer includes this module and the Python runtime.

## Compatibility

The supported interface is `05F6:AC37 MI_00` on AG276UZD. Other models and individual
LED control are unverified. The tested device reports AG276QZD2 in its USB name;
that name alone does not establish support for that model.

See [protocol notes](docs/protocol.md) and [development](docs/development.md).
Compatibility reports should include the physical model, Windows version and
visible results. Omit private USB identifiers from logs.

## Licence

MIT; see [LICENSE](LICENSE). This project is not affiliated with AOC.
