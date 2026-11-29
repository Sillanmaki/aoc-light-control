# AOC Light FX WinUSB backend, experimental, for AG276UZD (05F6:AC37 MI_00).
# Inserted into Glowback 0.8.0 by build.py; uses its Win32 declarations.
class _AocSetup(ctypes.Structure):
    _pack_ = 1
    _fields_ = [('request_type', ctypes.c_ubyte), ('request', ctypes.c_ubyte),
                ('value', ctypes.c_uint16), ('index', ctypes.c_uint16), ('length', ctypes.c_uint16)]


def _aoc_path_matches(path):
    return path.lower().startswith('\\\\?\\usb#vid_05f6&pid_ac37&mi_00#')


def _aoc_paths():
    import uuid
    guid = GUID.from_buffer_copy(uuid.UUID('dee824ef-729b-4a0e-9c14-b7117d33a817').bytes_le)
    hset = setupapi.SetupDiGetClassDevsW(byref(guid), None, None, 0x12)
    if hset in (None, INVALID_HANDLE):
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        i = 0
        while True:
            data = SP_DEVICE_INTERFACE_DATA()
            data.cbSize = sizeof(data)
            if not setupapi.SetupDiEnumDeviceInterfaces(hset, None, byref(guid), i, byref(data)):
                err = ctypes.get_last_error()
                if err == 259:  # ERROR_NO_MORE_ITEMS
                    break
                raise ctypes.WinError(err)
            i += 1
            need = wt.DWORD()
            setupapi.SetupDiGetDeviceInterfaceDetailW(hset, byref(data), None, 0, byref(need), None)
            if not need.value:
                continue
            buf = ctypes.create_string_buffer(need.value)
            ctypes.cast(buf, ctypes.POINTER(wt.DWORD))[0] = 8 if sizeof(ctypes.c_void_p) == 8 else 6
            if setupapi.SetupDiGetDeviceInterfaceDetailW(hset, byref(data), buf, need, None, None):
                path = ctypes.wstring_at(ctypes.addressof(buf) + 4)
                if _aoc_path_matches(path):
                    yield path
    finally:
        setupapi.SetupDiDestroyDeviceInfoList(hset)


_AOC_START = ((0x0023, b'\x00'), (0xE021, b'\x10'), (0xE031, b'\x10'),
              (0xE02F, b'\x01'), (0xE03F, b'\x01'))
_AOC_RELEASE = ((0xE021, b'\x00'), (0xE031, b'\x00'), (0xE02F, b'\x01'),
                (0xE03F, b'\x01'), (0x0023, b'\x04'))


def _aoc_stamp(elapsed_ms):
    return 0x8E0000 | ((0xD000 + int(elapsed_ms)) & 0xFFFF)


def _aoc_send(write, rgb, stamp):
    for index, data in _AOC_START:
        write(index, data)
    write(0xE9E0, b'\x00\x00\x03\x01' + bytes(rgb) + stamp().to_bytes(3, 'little'))
    write(0xE9E7, (stamp() & 0xFFFF).to_bytes(2, 'little'))


class AocWinUSBDevice:
    vid, pid = 0x05F6, 0xAC37
    name = 'AOC AG276UZD Light FX'
    kind, kind_label = 5, 'AOC WinUSB (one RGB zone)'
    intensity = 1
    width_mm = height_mm = 0
    min_interval = 1 / 30

    def __init__(self, path):
        self.path = path
        self.h = self.handle = None
        self.active = False
        self.lamps = [Lamp(0, 0, 0, 0)]  # center -> Glowback's whole-screen average
        self.clock = time.perf_counter()
        self.usb = ctypes.WinDLL('winusb', use_last_error=True)
        _sig(self.usb.WinUsb_Initialize, wt.BOOL, HANDLE, ctypes.POINTER(HANDLE))
        _sig(self.usb.WinUsb_Free, wt.BOOL, HANDLE)
        _sig(self.usb.WinUsb_ControlTransfer, wt.BOOL, HANDLE, _AocSetup,
             ctypes.c_void_p, wt.ULONG, ctypes.POINTER(wt.ULONG), ctypes.c_void_p)
        self.h = k32.CreateFileW(path, 0xC0000000, 3, None, 3, 0x40000000, None)
        if self.h in (None, INVALID_HANDLE):
            self.h = None
            raise ctypes.WinError(ctypes.get_last_error())
        try:
            handle = HANDLE()
            if not self.usb.WinUsb_Initialize(self.h, byref(handle)):
                raise ctypes.WinError(ctypes.get_last_error())
            self.handle = handle
        except BaseException:
            self.close()
            raise

    def _write(self, index, data):
        if self.handle is None:
            raise OSError('AOC WinUSB handle closed')
        setup = _AocSetup(0x40, 0x80, 0, index, len(data))
        buf = (ctypes.c_ubyte * len(data)).from_buffer_copy(data)
        n = wt.ULONG()
        if not self.usb.WinUsb_ControlTransfer(self.handle, setup, buf, len(data), byref(n), None):
            err = ctypes.get_last_error()
            raise OSError(err, f'AOC WinUSB write 0x{index:04X}: {ctypes.FormatError(err)}')
        if n.value != len(data):
            raise OSError(f'AOC WinUSB short write at 0x{index:04X}')

    def _stamp(self):
        return _aoc_stamp((time.perf_counter() - self.clock) * 1000)

    def set_autonomous(self, on):
        if on and self.active:
            # G-Menu's captured release sequence; hardware restoration not yet verified.
            for index, data in _AOC_RELEASE:
                self._write(index, data)
                time.sleep(0.110)
            self.active = False
        # All seven writes are always performed by send_all, including takeover.

    def send_all(self, rgb):
        self.active = True
        _aoc_send(self._write, rgb, self._stamp)

    def send(self, colors):
        if colors:
            self.send_all(tuple(round(sum(c[i] for c in colors) / len(colors)) for i in range(3)))

    def close(self):
        # Do not write to a disconnected or merely enumerated device.
        try:
            if self.handle is not None:
                self.usb.WinUsb_Free(self.handle)
        finally:
            self.handle = None
            if self.h is not None:
                k32.CloseHandle(self.h)
                self.h = None


def open_aoc_devices(device_filter, known=()):
    devs, skipped = [], []
    if device_filter and device_filter != 'all':
        f = _norm(device_filter)
        if f not in _norm(AocWinUSBDevice.name) and f not in '05F6AC37':
            return devs, skipped
    try:
        paths = list(_aoc_paths())
    except OSError as e:
        return [], [f'AOC WinUSB discovery: {e}']
    for path in paths:
        if path.lower() in {p.lower() for p in known}:
            continue
        try:
            devs.append(AocWinUSBDevice(path))
        except OSError as e:
            skipped.append(f'AOC AG276UZD: {e}')
    return devs, skipped


def _aoc_list(args):
    print('\nAOC Light FX WinUSB devices (experimental):')
    devs, skipped = open_aoc_devices('all')
    if not devs and not skipped:
        print('  none found (check USB upstream cable)')
    for d in devs:
        try:
            print(f'  {d.name} [05F6:AC37] 1 RGB zone, max 30 Hz -> ' +
                  ('used' if wanted(d, args.device) else 'ignored'))
            m = pick_monitor(d.name, list_monitors(), args.screen)
            if m:
                print(f'      screen: {m.label()}')
        finally:
            d.close()
    for msg in skipped:
        print('  ' + msg)
