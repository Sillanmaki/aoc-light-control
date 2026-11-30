"""List, diagnose and control a monitor without Glowback or extra packages."""
import argparse
import json
import platform
import struct
import sys
import time

from . import LightFXController, __version__
from .winusb import enumerate_devices


def rgb_argument(value):
    try:
        value = value.removeprefix("#")
        if len(value) != 6:
            raise ValueError
        rgb = tuple(bytes.fromhex(value))
        if len(rgb) != 3:
            raise ValueError
        return rgb
    except ValueError:
        raise argparse.ArgumentTypeError("Use six hexadecimal RGB digits, for example FF0080") from None


def duration_argument(value):
    import math
    seconds = float(value)
    if not math.isfinite(seconds) or seconds <= 0:
        raise argparse.ArgumentTypeError("Duration must be a positive, finite number")
    return seconds


def parser():
    result = argparse.ArgumentParser(prog="aoc-light-control", description="AOC AG276UZD lighting control (one RGB zone)")
    result.add_argument("--version", action="version", version=__version__)
    commands = result.add_subparsers(dest="command", required=True)
    for name in ("list", "diagnose"):
        command = commands.add_parser(name, help="Read-only device discovery" if name == "list" else "Read-only diagnostics")
        command.add_argument("--json", action="store_true")
    color = commands.add_parser("color", help="Set RGB; optionally release after a duration")
    color.add_argument("rgb", type=rgb_argument)
    color.add_argument("--seconds", type=duration_argument, help="Hold briefly, then send the captured release sequence")
    for command in (color, commands.add_parser("off", help="Set black"),
                    commands.add_parser("release", help="Send the captured monitor release sequence")):
        command.add_argument("--device", type=int, default=1, metavar="NUMBER", help="1-based number from list (default: 1)")
    return result


def main(argv=None):
    args = parser().parse_args(argv)
    try:
        devices = enumerate_devices()
        if args.command in ("list", "diagnose"):
            info = {"devices": [dict(number=i + 1, **d.public_info()) for i, d in enumerate(devices)]}
            if args.command == "diagnose":
                info.update(version=__version__, windows=platform.platform(), python=platform.python_version(),
                            process_bits=struct.calcsize("P") * 8)
            if args.json:
                print(json.dumps(info, indent=2))
            else:
                for i, device in enumerate(devices, 1):
                    print(f"{i}: {device.model} [{device.vid:04X}:{device.pid:04X} MI_00], one RGB zone")
                if not devices:
                    print("No supported monitor found. Check the USB upstream cable.")
                if args.command == "diagnose":
                    print(f"AOC Light Control {__version__}; Python {info['python']} ({info['process_bits']}-bit); {info['windows']}")
            return 0
        if not 1 <= args.device <= len(devices):
            raise ValueError("Device number is unavailable; run list first")
        controller = LightFXController.open(devices[args.device - 1].path)
        try:
            if args.command == "release":
                controller.release(force=True)
            else:
                controller.set_color(args.rgb if args.command == "color" else (0, 0, 0))
                if args.command == "color" and args.seconds is not None:
                    try:
                        time.sleep(args.seconds)
                    finally:
                        controller.release()
            print("USB commands sent. Confirm the visible result on the monitor.")
        finally:
            controller.close()
        return 0
    except KeyboardInterrupt:
        return 130
    except (OSError, ValueError) as error:
        # Device paths can contain private identifiers. Do not print native filenames.
        code = getattr(error, "winerror", None)
        if code is not None:
            print(f"Windows USB error {code}. Close other lighting apps and check the USB cable.", file=sys.stderr)
        else:
            print(str(error), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
