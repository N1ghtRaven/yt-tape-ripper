from __future__ import annotations

import sys
import threading
import time


class ProgressBar:
    def __init__(self, label: str, width: int = 28) -> None:
        self.label = label
        self.width = width
        self.last_render = 0.0
        self.downloaded = 0
        self.total: int | None = None

    def update(self, downloaded: int, total: int | None = None, force: bool = False) -> None:
        self.downloaded = downloaded
        self.total = total
        now = time.monotonic()
        if not force and now - self.last_render < 0.1:
            return
        self.last_render = now

        if total and total > 0:
            ratio = min(downloaded / total, 1)
            filled = int(self.width * ratio)
            bar = "#" * filled + "-" * (self.width - filled)
            message = f"\r{self.label}: [{bar}] {ratio * 100:5.1f}% {format_bytes(downloaded)}/{format_bytes(total)}"
        else:
            message = f"\r{self.label}: {format_bytes(downloaded)}"

        sys.stdout.write(message)
        sys.stdout.flush()

    def finish(self) -> None:
        self.update(self.downloaded, self.total, force=True)
        sys.stdout.write("\n")
        sys.stdout.flush()


def format_bytes(value: int) -> str:
    size = float(value)
    for unit in ("B", "KB", "MB", "GB"):
        if size < 1024 or unit == "GB":
            return f"{size:.1f} {unit}" if unit != "B" else f"{int(size)} B"
        size /= 1024
    return f"{size:.1f} GB"


class Spinner:
    def __init__(self, label: str, interval: float = 0.12) -> None:
        self.label = label
        self.interval = interval
        self._done = threading.Event()
        self._thread: threading.Thread | None = None

    def __enter__(self) -> "Spinner":
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()
        return self

    def __exit__(self, exc_type, exc, traceback) -> None:
        self._done.set()
        if self._thread:
            self._thread.join()
        sys.stdout.write("\r" + " " * (len(self.label) + 8) + "\r")
        sys.stdout.flush()

    def _run(self) -> None:
        frames = "|/-\\"
        index = 0
        while not self._done.is_set():
            sys.stdout.write(f"\r{self.label} {frames[index % len(frames)]}")
            sys.stdout.flush()
            index += 1
            self._done.wait(self.interval)
