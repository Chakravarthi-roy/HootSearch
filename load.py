import itertools
import sys
import threading

BRAILLE = "⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏"
ASCII = "|/-\\"

class Spinner:
    def __init__(self, message="Working", stream=None, interval=0.08):
        self.message = message
        self.stream = stream or sys.stderr
        self.interval = interval
        self.tty = self.stream.isatty()
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._thread = None
        self._width = 0
        try:
            BRAILLE.encode(self.stream.encoding or "utf-8")
            self.frames = BRAILLE
        except (UnicodeEncodeError, LookupError):
            self.frames = ASCII

    def __enter__(self):
        if self.tty:
            self._thread = threading.Thread(target=self._spin, daemon=True)
            self._thread.start()
        else:
            self._plain(self.message)
        return self

    def __exit__(self, *exc):
        self.stop()
        return False

    def _plain(self, message):
        self.stream.write(message + "\n")
        self.stream.flush()

    def _draw(self, text):
        self.stream.write("\r" + text.ljust(self._width))
        self.stream.flush()
        self._width = len(text)

    def _spin(self):
        for frame in itertools.cycle(self.frames):
            with self._lock:
                if self._stop.is_set():
                    return
                self._draw(f"{frame} {self.message}")
            self._stop.wait(self.interval)

    def update(self, message):
        with self._lock:
            changed, self.message = message != self.message, message
        if changed and not self.tty:
            self._plain(message)

    def stop(self):
        self._stop.set()
        if self._thread:
            self._thread.join()
            self._thread = None
            self._draw("")
            self.stream.write("\r")
            self.stream.flush()
