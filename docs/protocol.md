# Light FX protocol notes

Reverse-engineered from G-Menu Light FX Sync USB traffic on an AG276UZD. This is an unofficial description, not a vendor specification.

## USB interface

- VID: 0x05F6; PID: 0xAC37; interface: MI_00 (WinUSB).
- WinUSB device interface GUID: dee824ef-729b-4a0e-9c14-b7117d33a817.
- USB product description on the tested unit: AGON3 AG276QZD2 Light FX Device. This string alone does not establish model compatibility.
- MI_02 exposes a vendor-defined HID interface (usage page FF72, usage A1); it is not the standard LampArray usage page 0059.

## Static RGB update

All seven writes are vendor-specific USB control transfers (bmRequestType 0x40, bRequest 0x80, wValue 0, wIndex as below, wLength matching payload).

| wIndex | Payload (hex) |
| --- | --- |
| 0023 | 00 |
| E021 | 10 |
| E031 | 10 |
| E02F | 01 |
| E03F | 01 |
| E9E0 | 00 00 03 01 RR GG BB TL TH 8E |
| E9E7 | TL TH (sampled again at this write) |

RGB channels are unsigned bytes. The third payload byte is the hardware brightness step (0–3), with 3 being maximum. The fourth byte is not fully understood; use the observed maximum-brightness static prefix. Brightness steps are not measured percentages of light output.

The last three bytes of the E9E0 payload behave like a timing token. The working implementation holds the upper byte at 8E and wraps the low 16 bits, starting at D000 and advancing in milliseconds. This is an empirical workaround, not a complete explanation of the field. The E9E7 token is sampled independently. Do not increment the high byte on rollover.

## Release sequence

G-Menu shutdown capture showed writes E021=00, E031=00, E02F=01, E03F=01, 0023=04. The preview sends these with 110 ms spacing when relinquishing control. Restoration on physical hardware is not yet verified.

## Results and limitations

Continuous seven-write testing using the earlier brightness prefix produced 14.99, 29.29 and 29.60 updates/s at requested 15, 30 and 60 Hz respectively. Mean USB sequence time was about 19.3 ms. All stages were visually confirmed smooth. The maximum-brightness revision was subsequently confirmed working in Glowback; its sustained rate has not been separately measured.

The static update controls one logical RGB zone. An earlier failed update briefly left LEDs in different colors; a subsequent group test did not establish independent addressing. Internal firmware effects do not prove host-streamed per-LED control. No unobserved register writes or firmware changes are recommended.

Manual hardware testing on AG276UZD, confirmed by the maintainer on 2026-11-30, passed sleep/wake, USB reconnect, pause/exit and sustained HDR/game usage. Restoration of a specific previous G-Menu effect has not been separately recorded.

Raw USB captures are not distributed in this repository. Other AOC models and individual LED addressing require further validation.
