"""Captured-packet, lifecycle, transport and CLI checks; never access hardware."""
import ctypes
import io
import json
from contextlib import redirect_stdout, redirect_stderr
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from aoc_light_control import LightFXController
from aoc_light_control import cli, protocol, winusb

PATH = r"\\?\USB#VID_05F6&PID_AC37&MI_00#private-instance#{guid}"


def windows_error(code):
    error = OSError("native error includes private-instance")
    error.winerror = code
    return error


class Clock:
    def __init__(self):
        self.now, self.sleeps = 0, []

    def __call__(self):
        return self.now

    def sleep(self, seconds):
        self.sleeps.append(seconds)
        self.now += seconds


class ControllerTests(unittest.TestCase):
    def setUp(self):
        self.clock, self.transport = Clock(), Mock()
        self.dev = LightFXController(self.transport, clock=self.clock, sleep=self.clock.sleep)

    def test_captured_rgb_and_independently_sampled_tokens(self):
        writes, tokens = [], iter([0x8EFFFE, 0x8E0003])
        protocol.write_color(lambda i, b: writes.append((i, b.hex())), (255, 0, 128), lambda: next(tokens))
        self.assertEqual(writes, [(0x23, '00'), (0xE021, '10'), (0xE031, '10'),
                                  (0xE02F, '01'), (0xE03F, '01'),
                                  (0xE9E0, '00000301ff0080feff8e'), (0xE9E7, '0300')])
        for elapsed in (0, 0x2FFF, 0x3000, 0x10000, 3600000):
            self.assertEqual(protocol.timing_token(elapsed) >> 16, 0x8E)

    def test_invalid_rgb_never_starts_takeover(self):
        for rgb in ((256, 0, 0), (-1, 0, 0), (1, 2), (1.5, 0, 0), (True, 0, 0)):
            with self.subTest(rgb=rgb), self.assertRaises(ValueError):
                self.dev.set_color(rgb)
        self.transport.write.assert_not_called()
        self.assertFalse(self.dev.active)

    def test_every_failed_stage_aborts_then_retries_whole_sequence(self):
        for stage in range(7):
            with self.subTest(stage=stage):
                transport = Mock()
                dev = LightFXController(transport, clock=self.clock, sleep=self.clock.sleep)
                transport.write.side_effect = [None] * stage + [OSError('timeout')]
                with self.assertRaises(OSError):
                    dev.set_color((1, 2, 3))
                self.assertEqual(transport.write.call_count, stage + 1)
                self.assertTrue(dev.active)
                transport.write.reset_mock(side_effect=True)
                dev.set_color((4, 5, 6))
                self.assertEqual(transport.write.call_count, 7)
                self.assertEqual(transport.write.call_args_list[0].args, (0x23, b'\x00'))

    def test_release_only_after_use_and_resume_repeats_takeover(self):
        self.dev.release()
        self.transport.write.assert_not_called()
        self.dev.set_color((1, 2, 3))
        self.transport.write.reset_mock()
        self.dev.release()
        self.assertEqual([c.args for c in self.transport.write.call_args_list], list(protocol.RELEASE))
        self.assertEqual(self.clock.sleeps, [0.110] * 5)
        self.assertFalse(self.dev.active)
        self.transport.write.reset_mock()
        self.dev.set_color((4, 5, 6))
        self.assertEqual(self.transport.write.call_count, 7)

    def test_failed_release_can_be_retried(self):
        self.dev.set_color((1, 2, 3))
        self.transport.write.side_effect = OSError('timeout')
        with self.assertRaises(OSError):
            self.dev.release()
        self.assertTrue(self.dev.active)
        self.transport.write.reset_mock(side_effect=True)
        self.dev.release()
        self.assertEqual(self.transport.write.call_count, 5)

    def test_rate_limit_has_no_backlog(self):
        starts = []
        self.transport.write.side_effect = lambda i, p: starts.append(self.clock()) if i == 0x23 else None
        for _ in range(3):
            self.dev.set_color((1, 2, 3))
        self.assertAlmostEqual(starts[1] - starts[0], 1 / 30)
        self.assertAlmostEqual(starts[2] - starts[1], 1 / 30)
        self.clock.now += 5
        self.dev.set_color((1, 2, 3))
        self.assertLessEqual(max(self.clock.sleeps), 1 / 30 + 1e-9)

    def test_disconnect_closes_once_and_never_releases_stale_handle(self):
        self.transport.write.side_effect = windows_error(1167)
        with self.assertRaises(OSError):
            self.dev.set_color((1, 2, 3))
        self.assertTrue(self.dev.closed)
        self.dev.release()
        self.dev.close()
        self.transport.close.assert_called_once()
        self.assertEqual(self.transport.write.call_count, 1)

    def test_close_is_read_only_and_idempotent(self):
        self.dev.set_color((1, 2, 3))
        self.transport.write.reset_mock()
        self.dev.close()
        self.dev.close()
        self.transport.close.assert_called_once()
        self.transport.write.assert_not_called()
        with self.assertRaises(OSError):
            self.dev.set_color((1, 2, 3))


class TransportTests(unittest.TestCase):
    def api(self):
        api = SimpleNamespace(kernel=Mock(), usb=Mock(), error=lambda: windows_error(5))
        api.kernel.CreateFileW.return_value = 12
        def initialize(handle, output):
            output._obj.value = 34
            return True
        api.usb.WinUsb_Initialize.side_effect = initialize
        def transfer(handle, setup, buffer, size, transferred, overlapped):
            transferred._obj.value = size
            return True
        api.usb.WinUsb_ControlTransfer.side_effect = transfer
        return api

    def test_interface_filter_rejects_hid_and_other_products(self):
        self.assertTrue(winusb.path_matches(PATH))
        for path in (PATH.replace('MI_00', 'MI_02'), PATH.replace('AC37', 'AC38')):
            api = self.api()
            with self.assertRaises(ValueError):
                winusb.WinUSBTransport(path, api=api)
            api.kernel.CreateFileW.assert_not_called()

    def test_setup_packet_exclusive_open_and_cleanup(self):
        api = self.api()
        transport = winusb.WinUSBTransport(PATH, api=api)
        self.assertEqual(api.kernel.CreateFileW.call_args.args[2], 0)
        transport.write(0xE9E0, bytes.fromhex('00000301ff0080feff8e'))
        args = api.usb.WinUsb_ControlTransfer.call_args.args
        self.assertEqual(bytes(args[1]), bytes.fromhex('40800000e0e90a00'))
        self.assertEqual(bytes(args[2]), bytes.fromhex('00000301ff0080feff8e'))
        transport.close()
        transport.close()
        api.usb.WinUsb_Free.assert_called_once_with(34)
        api.kernel.CloseHandle.assert_called_once_with(12)

    def test_initialization_failure_closes_file(self):
        api = self.api()
        api.usb.WinUsb_Initialize.side_effect = None
        api.usb.WinUsb_Initialize.return_value = False
        with self.assertRaises(OSError):
            winusb.WinUSBTransport(PATH, api=api)
        api.kernel.CloseHandle.assert_called_once_with(12)
        api.usb.WinUsb_Free.assert_not_called()

    def test_failed_open_does_not_free_invalid_handles(self):
        api = self.api()
        api.kernel.CreateFileW.return_value = winusb.INVALID_HANDLE
        with self.assertRaises(OSError):
            winusb.WinUSBTransport(PATH, api=api)
        api.kernel.CloseHandle.assert_not_called()

    def test_short_transfers_are_errors(self):
        api = self.api()
        api.usb.WinUsb_ControlTransfer.side_effect = lambda *args: True
        transport = winusb.WinUSBTransport(PATH, api=api)
        with self.assertRaisesRegex(OSError, 'short write'):
            transport.write(0xE021, b'\x10')
        transport.close()

    def test_discovery_filters_interfaces_and_frees_setup_list(self):
        paths = [PATH, PATH.replace('MI_00', 'MI_02'), PATH.replace('AC37', 'AC38')]
        setup, current = Mock(), {'index': 0}
        setup.SetupDiGetClassDevsW.return_value = 99
        def enum(handle, unused, guid, index, output):
            current['index'] = index
            return index < len(paths)
        def detail(handle, data, buffer, size, needed, unused):
            value = ctypes.create_unicode_buffer(paths[current['index']])
            needed._obj.value = 4 + ctypes.sizeof(value)
            if buffer is not None:
                ctypes.memmove(ctypes.addressof(buffer) + 4, value, ctypes.sizeof(value))
                return True
            return False
        setup.SetupDiEnumDeviceInterfaces.side_effect = enum
        setup.SetupDiGetDeviceInterfaceDetailW.side_effect = detail
        api = SimpleNamespace(setup=setup, error=lambda: windows_error(259))
        found = winusb.enumerate_devices(api=api)
        self.assertEqual([d.path for d in found], [PATH])
        self.assertNotIn('private-instance', repr(found))
        setup.SetupDiDestroyDeviceInfoList.assert_called_once_with(99)


class CLITests(unittest.TestCase):
    def run_cli(self, argv, devices=None, controller=None):
        out, err = io.StringIO(), io.StringIO()
        with patch.object(cli, 'enumerate_devices', return_value=devices or []), \
                patch.object(LightFXController, 'open', return_value=controller) as opened, \
                redirect_stdout(out), redirect_stderr(err):
            result = cli.main(argv)
        return result, out.getvalue(), err.getvalue(), opened

    def test_read_only_commands_do_not_open_usb_or_leak_identifiers(self):
        for command in ('list', 'diagnose'):
            result, output, error, opened = self.run_cli([command, '--json'], [winusb.DeviceInfo(PATH)])
            self.assertEqual(result, 0)
            self.assertEqual(json.loads(output)['devices'][0]['vid'], '05F6')
            self.assertNotIn('private-instance', output + error)
            opened.assert_not_called()

    def test_unavailable_device_does_not_write(self):
        result, _, _, opened = self.run_cli(['color', 'FF0000'])
        self.assertEqual(result, 1)
        opened.assert_not_called()

    def test_color_and_off_always_close(self):
        for argv, rgb in ((['color', '#FF0080'], (255, 0, 128)), (['off'], (0, 0, 0))):
            controller = Mock()
            result, _, _, _ = self.run_cli(argv, [winusb.DeviceInfo(PATH)], controller)
            self.assertEqual(result, 0)
            controller.set_color.assert_called_once_with(rgb)
            controller.close.assert_called_once()
            controller.release.assert_not_called()

    def test_timed_color_releases_even_when_interrupted(self):
        controller = Mock()
        with patch.object(cli.time, 'sleep', side_effect=KeyboardInterrupt):
            result, _, _, _ = self.run_cli(['color', 'FF0000', '--seconds', '5'], [winusb.DeviceInfo(PATH)], controller)
        self.assertEqual(result, 130)
        controller.release.assert_called_once_with()
        controller.close.assert_called_once()

    def test_write_failure_closes_and_redacts_native_path(self):
        controller = Mock()
        controller.set_color.side_effect = windows_error(5)
        result, _, error, _ = self.run_cli(['off'], [winusb.DeviceInfo(PATH)], controller)
        self.assertEqual(result, 1)
        self.assertNotIn('private', error)
        controller.close.assert_called_once()

    def test_invalid_arguments_never_discover_hardware(self):
        for argv in (['color', 'ff ff '], ['color', 'GG0000'], ['color', 'FF0000', '--seconds', 'nan']):
            with patch.object(cli, 'enumerate_devices') as discover, redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                cli.main(argv)
            discover.assert_not_called()


if __name__ == '__main__':
    unittest.main()
