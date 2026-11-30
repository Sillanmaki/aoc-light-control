"""Only control writes observed on the AOC AG276UZD. No Windows imports."""

MODEL = "AOC AG276UZD Light FX"
VID, PID = 0x05F6, 0xAC37
MIN_INTERVAL = 1 / 30
START = ((0x0023, b"\x00"), (0xE021, b"\x10"), (0xE031, b"\x10"),
         (0xE02F, b"\x01"), (0xE03F, b"\x01"))
RELEASE = ((0xE021, b"\x00"), (0xE031, b"\x00"), (0xE02F, b"\x01"),
           (0xE03F, b"\x01"), (0x0023, b"\x04"))


def validate_rgb(rgb):
    """Validate before starting a takeover or sending any USB data."""
    rgb = tuple(rgb)
    if len(rgb) != 3 or any(type(channel) is not int or not 0 <= channel <= 255 for channel in rgb):
        raise ValueError("RGB requires three integers between 0 and 255")
    return rgb


def timing_token(elapsed_ms):
    return 0x8E0000 | ((0xD000 + int(elapsed_ms)) & 0xFFFF)


def write_color(write, rgb, stamp):
    """Sample the two timing tokens separately; abort on the first failed write."""
    rgb = validate_rgb(rgb)
    for index, payload in START:
        write(index, payload)
    write(0xE9E0, b"\x00\x00\x03\x01" + bytes(rgb) + stamp().to_bytes(3, "little"))
    write(0xE9E7, (stamp() & 0xFFFF).to_bytes(2, "little"))
