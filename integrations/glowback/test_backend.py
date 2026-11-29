import ctypes
from pathlib import Path
import unittest
from build import patch

ROOT = Path(__file__).resolve().parent
ns = {'ctypes': ctypes}
exec(compile((ROOT / 'aoc_backend.py').read_text(), 'aoc_backend.py', 'exec'), ns)


class ProtocolTests(unittest.TestCase):
    def test_setup_packet(self):
        setup = ns['_AocSetup'](0x40, 0x80, 0, 0xE9E0, 10)
        self.assertEqual(bytes(setup), bytes.fromhex('40800000e0e90a00'))

    def test_color_write_sequence(self):
        actual = []
        stamps = iter([0x8EFFFE, 0x8E0003])
        ns['_aoc_send'](lambda i, b: actual.append((i, b.hex())), (255, 0, 128), lambda: next(stamps))
        self.assertEqual(actual, [(0x0023,'00'), (0xE021,'10'), (0xE031,'10'),
                                  (0xE02F,'01'), (0xE03F,'01'),
                                  (0xE9E0,'00000301ff0080feff8e'), (0xE9E7,'0300')])

    def test_maximum_brightness_white(self):
        actual = []
        stamps = iter([0x8E4C58, 0x8E4CC6])
        ns['_aoc_send'](lambda i, b: actual.append((i, b)), (255,255,255), lambda: next(stamps))
        self.assertEqual(actual[-2], (0xE9E0, bytes.fromhex('00000301ffffff584c8e')))
        self.assertEqual(actual[-1], (0xE9E7, bytes.fromhex('c64c')))

    def test_timestamp_wrap(self):
        stamp = ns['_aoc_stamp']
        self.assertEqual(stamp(0), 0x8ED000)
        self.assertEqual(stamp(0x2FFF), 0x8EFFFF)
        self.assertEqual(stamp(0x3000), 0x8E0000)
        for elapsed in range(0, 3600000, 31):
            self.assertEqual(stamp(elapsed) >> 16, 0x8E)

    def test_device_path(self):
        match = ns['_aoc_path_matches']
        self.assertTrue(match(r'\\?\USB#VID_05F6&PID_AC37&MI_00#8&test#{guid}'))
        self.assertFalse(match(r'\\?\USB#VID_05F6&PID_AC37&MI_02#8&test#{guid}'))
        self.assertFalse(match(r'\\?\USB#VID_05F6&PID_AC38&MI_00#8&test#{guid}'))

    def test_filter(self):
        ns['_norm'] = lambda s: ''.join(c for c in s.upper() if c.isalnum())
        self.assertEqual(ns['open_aoc_devices']('unrelated'), ([], []))

    def test_patch_anchors(self):
        fixture = '''import ctypes
LOG_DIR = ("package" if PACKAGE
           else os.path.join(LOCAL_APPDATA, "Glowback"))
def open_devices(device_filter, known=(), args=None):
    devs, skipped = [], []
    return devs, skipped
def cmd_list(args):
    monitors = list_monitors()
def run_with_tray():
    if not PACKAGE:  # the Store updates the Store version
        pass
'''
        result = patch(fixture, (ROOT / 'aoc_backend.py').read_text())
        self.assertIn('devs, skipped = open_aoc_devices(device_filter, known)', result)
        self.assertIn('    _aoc_list(args)', result)
        self.assertIn('Glowback-AOC-preview', result)
        self.assertIn('if False:  # AOC preview', result)
        with self.assertRaises(ValueError):
            patch('invalid upstream', '')

    def test_release_only_after_use(self):
        dev = ns['AocWinUSBDevice'].__new__(ns['AocWinUSBDevice'])
        writes = []
        dev.active = False
        dev._write = lambda index, data: writes.append((index, data))
        dev._stamp = lambda: 0x8ED123
        ns['time'] = type('MockTime', (), {'sleep': staticmethod(lambda _: None)})
        dev.set_autonomous(True)
        self.assertFalse(writes)
        dev.send_all((1,2,3))
        self.assertTrue(dev.active)
        self.assertEqual(len(writes), 7)
        dev.set_autonomous(True)
        self.assertEqual(writes[7:], list(ns['_AOC_RELEASE']))
        self.assertFalse(dev.active)
        dev.set_autonomous(True)
        self.assertEqual(len(writes), 12)

if __name__ == '__main__':
    unittest.main(verbosity=2)
