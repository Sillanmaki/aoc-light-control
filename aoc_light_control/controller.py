"""Protocol lifecycle independent of the USB transport and any lighting app."""
import threading
import time

from .protocol import MIN_INTERVAL, RELEASE, timing_token, validate_rgb, write_color


class LightFXController:
    """Own a transport implementing write(index, bytes) and close().

    Opening/discovery performs no protocol writes. close() frees resources only;
    call release() explicitly when returning control to the monitor.
    """

    def __init__(self, transport, *, clock=None, sleep=None):
        self.transport = transport
        self._clock = clock or time.perf_counter
        self._sleep = sleep or time.sleep
        self._started = self._clock()
        self._next_update = self._started
        self._lock = threading.RLock()
        self.active = False
        self.closed = False

    @classmethod
    def open(cls, path):
        from .winusb import WinUSBTransport
        return cls(WinUSBTransport(path))

    def _stamp(self):
        return timing_token((self._clock() - self._started) * 1000)

    def _check_open(self):
        if self.closed:
            raise OSError("AOC controller is closed")

    def _write(self, index, payload):
        try:
            self.transport.write(index, payload)
        except OSError as error:
            if getattr(error, "winerror", None) in (6, 1167):
                self.close()
            raise

    def set_color(self, rgb):
        rgb = validate_rgb(rgb)
        with self._lock:
            self._check_open()
            delay = self._next_update - self._clock()
            if delay > 0:
                self._sleep(delay)
            self._next_update = self._clock() + MIN_INTERVAL
            self.active = True  # partial takeover also needs an eventual release
            write_color(self._write, rgb, self._stamp)

    def release(self, *, force=False):
        """Send the captured release; restoration of a previous effect is not guaranteed."""
        with self._lock:
            if self.closed or not (self.active or force):
                return
            self._check_open()
            for index, payload in RELEASE:
                self._write(index, payload)
                self._sleep(0.110)
            self.active = False

    def close(self):
        """Idempotent, including after unplugging; never send protocol writes."""
        with self._lock:
            if not self.closed:
                self.closed = True
                self.active = False
                self.transport.close()
