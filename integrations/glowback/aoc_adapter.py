# Thin Glowback adapter; protocol and transport are owned by aoc_light_control.
from aoc_light_control import LightFXController
from aoc_light_control.protocol import MODEL as _AOC_MODEL, VID as _AOC_VID, PID as _AOC_PID, MIN_INTERVAL as _AOC_INTERVAL
from aoc_light_control.winusb import enumerate_devices as _aoc_enumerate


class AocWinUSBDevice:
    """Adapt the verified whole-monitor RGB zone to Glowback's output interface."""
    vid, pid = _AOC_VID, _AOC_PID
    name = _AOC_MODEL
    kind, kind_label = 5, "AOC WinUSB (one RGB zone)"
    intensity = 1
    width_mm = height_mm = 0
    min_interval = _AOC_INTERVAL

    def __init__(self, path):
        self.path = path
        self.lamps = [Lamp(0, 0, 0, 0)]
        self.controller = LightFXController.open(path)

    def set_autonomous(self, on):
        if on:
            self.controller.release()

    def send_all(self, rgb):
        self.controller.set_color(rgb)

    def send(self, colors):
        if colors:
            self.send_all(tuple(round(sum(c[i] for c in colors) / len(colors)) for i in range(3)))

    def close(self):
        self.controller.close()


def open_aoc_devices(device_filter, known=()):
    devices, skipped = [], []
    if not wanted(AocWinUSBDevice, device_filter):
        return devices, skipped
    known = {path.lower() for path in known}
    try:
        candidates = _aoc_enumerate()
    except OSError as error:
        code = getattr(error, "winerror", None)
        return [], [f"AOC discovery failed (Windows error {code})" if code else "AOC discovery unavailable"]
    for candidate in candidates:
        if candidate.path.lower() in known:
            continue
        try:
            devices.append(AocWinUSBDevice(candidate.path))
        except OSError:
            skipped.append("AOC AG276UZD unavailable: close other lighting apps and check the USB cable")
    return devices, skipped


def _aoc_list(args):
    print("\nAOC Light FX WinUSB devices (experimental):")
    devices, skipped = open_aoc_devices("all")
    if not devices and not skipped:
        print("  none found (check USB upstream cable)")
    for device in devices:
        try:
            print(f"  {device.name} [05F6:AC37] 1 RGB zone, max 30 Hz -> " +
                  ("used" if wanted(device, args.device) else "ignored"))
            monitor = pick_monitor(device.name, list_monitors(), args.screen)
            if monitor:
                print(f"      screen: {monitor.label()}")
        finally:
            device.close()
    for message in skipped:
        print("  " + message)
