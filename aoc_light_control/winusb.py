"""Windows WinUSB transport; importing the module does not access hardware."""
import ctypes
import ctypes.wintypes as wt
from dataclasses import dataclass, field
import sys
import uuid

from .protocol import MODEL, VID, PID

INTERFACE_GUID = "dee824ef-729b-4a0e-9c14-b7117d33a817"
INVALID_HANDLE = ctypes.c_void_p(-1).value


class GUID(ctypes.Structure):
    _fields_ = [("data", ctypes.c_ubyte * 16)]


class DeviceInterfaceData(ctypes.Structure):
    _fields_ = [("cbSize", wt.DWORD), ("InterfaceClassGuid", GUID),
                ("Flags", wt.DWORD), ("Reserved", ctypes.c_size_t)]


class SetupPacket(ctypes.Structure):
    _pack_ = 1
    _fields_ = [("request_type", ctypes.c_ubyte), ("request", ctypes.c_ubyte),
                ("value", ctypes.c_uint16), ("index", ctypes.c_uint16),
                ("length", ctypes.c_uint16)]


def path_matches(path):
    return path.lower().startswith(r"\\?\usb#vid_05f6&pid_ac37&mi_00#")


def _signature(function, result, *arguments):
    function.restype = result
    function.argtypes = arguments


class _WindowsAPI:
    def __init__(self):
        if sys.platform != "win32":
            raise OSError("AOC WinUSB control requires Windows")
        self.setup = ctypes.WinDLL("setupapi", use_last_error=True)
        self.kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        self.usb = ctypes.WinDLL("winusb", use_last_error=True)
        _signature(self.setup.SetupDiGetClassDevsW, wt.HANDLE, ctypes.POINTER(GUID), wt.LPCWSTR, wt.HWND, wt.DWORD)
        _signature(self.setup.SetupDiEnumDeviceInterfaces, wt.BOOL, wt.HANDLE, ctypes.c_void_p,
                   ctypes.POINTER(GUID), wt.DWORD, ctypes.POINTER(DeviceInterfaceData))
        _signature(self.setup.SetupDiGetDeviceInterfaceDetailW, wt.BOOL, wt.HANDLE,
                   ctypes.POINTER(DeviceInterfaceData), ctypes.c_void_p, wt.DWORD,
                   ctypes.POINTER(wt.DWORD), ctypes.c_void_p)
        _signature(self.setup.SetupDiDestroyDeviceInfoList, wt.BOOL, wt.HANDLE)
        _signature(self.kernel.CreateFileW, wt.HANDLE, wt.LPCWSTR, wt.DWORD, wt.DWORD,
                   ctypes.c_void_p, wt.DWORD, wt.DWORD, wt.HANDLE)
        _signature(self.kernel.CloseHandle, wt.BOOL, wt.HANDLE)
        _signature(self.usb.WinUsb_Initialize, wt.BOOL, wt.HANDLE, ctypes.POINTER(wt.HANDLE))
        _signature(self.usb.WinUsb_Free, wt.BOOL, wt.HANDLE)
        _signature(self.usb.WinUsb_ControlTransfer, wt.BOOL, wt.HANDLE, SetupPacket,
                   ctypes.c_void_p, wt.ULONG, ctypes.POINTER(wt.ULONG), ctypes.c_void_p)

    @staticmethod
    def error():
        return ctypes.WinError(ctypes.get_last_error())


@dataclass(frozen=True)
class DeviceInfo:
    path: str = field(repr=False)
    model: str = MODEL
    vid: int = VID
    pid: int = PID
    interface: int = 0

    def public_info(self):
        return {"model": self.model, "vid": f"{self.vid:04X}",
                "pid": f"{self.pid:04X}", "interface": self.interface,
                "zones": 1, "maximum_update_hz": 30}


def enumerate_devices(*, api=None):
    """List matching interfaces without opening WinUSB or sending colour writes."""
    api = api or _WindowsAPI()
    guid = GUID.from_buffer_copy(uuid.UUID(INTERFACE_GUID).bytes_le)
    handle = api.setup.SetupDiGetClassDevsW(ctypes.byref(guid), None, None, 0x12)
    if handle in (None, INVALID_HANDLE):
        raise api.error()
    found = []
    try:
        index = 0
        while True:
            data = DeviceInterfaceData()
            data.cbSize = ctypes.sizeof(data)
            if not api.setup.SetupDiEnumDeviceInterfaces(handle, None, ctypes.byref(guid), index, ctypes.byref(data)):
                error = api.error()
                if error.winerror == 259:
                    break
                raise error
            index += 1
            size = wt.DWORD()
            api.setup.SetupDiGetDeviceInterfaceDetailW(handle, ctypes.byref(data), None, 0, ctypes.byref(size), None)
            if not size.value:
                raise api.error()
            buffer = ctypes.create_string_buffer(size.value)
            ctypes.cast(buffer, ctypes.POINTER(wt.DWORD))[0] = 8 if ctypes.sizeof(ctypes.c_void_p) == 8 else 6
            if not api.setup.SetupDiGetDeviceInterfaceDetailW(handle, ctypes.byref(data), buffer,
                                                            size.value, ctypes.byref(size), None):
                raise api.error()
            path = ctypes.wstring_at(ctypes.addressof(buffer) + 4)
            if path_matches(path):
                found.append(DeviceInfo(path))
    finally:
        api.setup.SetupDiDestroyDeviceInfoList(handle)
    return found


class WinUSBTransport:
    def __init__(self, path, *, api=None):
        if not path_matches(path):
            raise ValueError("Only the verified 05F6:AC37 MI_00 interface is supported")
        self.api = api or _WindowsAPI()
        self.file_handle = self.usb_handle = None
        # Exclusive ownership also prevents a second AOC client from interleaving writes.
        handle = self.api.kernel.CreateFileW(path, 0xC0000000, 0, None, 3, 0x40000000, None)
        if handle in (None, INVALID_HANDLE):
            raise self.api.error()
        self.file_handle = handle
        try:
            usb_handle = wt.HANDLE()
            if not self.api.usb.WinUsb_Initialize(handle, ctypes.byref(usb_handle)):
                raise self.api.error()
            self.usb_handle = usb_handle.value
        except BaseException:
            self.close()
            raise

    def write(self, index, payload):
        if self.usb_handle is None:
            raise OSError("AOC WinUSB handle is closed")
        setup = SetupPacket(0x40, 0x80, 0, index, len(payload))
        buffer = (ctypes.c_ubyte * len(payload)).from_buffer_copy(payload)
        transferred = wt.ULONG()
        if not self.api.usb.WinUsb_ControlTransfer(self.usb_handle, setup, buffer, len(payload),
                                                  ctypes.byref(transferred), None):
            raise self.api.error()
        if transferred.value != len(payload):
            raise OSError(f"AOC short write at 0x{index:04X}: {transferred.value}/{len(payload)} bytes")

    def close(self):
        usb_handle, file_handle = self.usb_handle, self.file_handle
        self.usb_handle = self.file_handle = None
        try:
            if usb_handle is not None:
                self.api.usb.WinUsb_Free(usb_handle)
        finally:
            if file_handle is not None:
                self.api.kernel.CloseHandle(file_handle)
