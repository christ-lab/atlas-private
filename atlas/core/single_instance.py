from __future__ import annotations

import ctypes
import os
import sys
from dataclasses import dataclass

MUTEX_NAMES = (r"Global\ATLAS_SingleInstance_Mutex", r"Local\ATLAS_SingleInstance_Mutex")
IPC_NAME = "ATLAS_IPC_Pipe"


def _send_summon_qt(server_name: str = IPC_NAME, timeout_ms: int = 800) -> bool:
    try:
        from PySide6.QtCore import QIODeviceBase
        from PySide6.QtNetwork import QLocalSocket
        socket = QLocalSocket()
        socket.connectToServer(server_name)
        if not socket.waitForConnected(timeout_ms):
            return False
        socket.write(b"SUMMON\n")
        socket.flush()
        socket.waitForBytesWritten(timeout_ms)
        socket.disconnectFromServer()
        return True
    except ImportError:
        return False


@dataclass
class SingleInstanceLock:
    """Windows named mutex owner; duplicate launch attempts IPC summon and exits cleanly."""
    handle: object | None = None
    owner: bool = False
    mutex_name: str = MUTEX_NAMES[1]

    def acquire(self, *, summon: bool = True, kernel32=None) -> bool:
        if os.name != "nt" and kernel32 is None:
            # Portable lock for development and tests.
            import tempfile
            import msvcrt
            path = os.path.join(tempfile.gettempdir(), "atlas-single-instance.lock")
            file = open(path, "a+")
            try:
                msvcrt.locking(file.fileno(), msvcrt.LK_NBLCK, 1)
                self.handle = file
                self.owner = True
                return True
            except OSError:
                file.close()
                if summon:
                    _send_summon_qt()
                return False
        if kernel32 is None:
            kernel32 = ctypes.windll.kernel32
        for name in MUTEX_NAMES:
            handle = kernel32.CreateMutexW(None, True, name)
            if handle:
                if kernel32.GetLastError() == 183:
                    kernel32.CloseHandle(handle)
                    continue
                self.handle = handle
                self.mutex_name = name
                self.owner = True
                return True
        if summon:
            _send_summon_qt()
        return False

    def release(self, *, kernel32=None) -> None:
        if not self.owner or self.handle is None:
            return
        if hasattr(self.handle, "close"):
            self.handle.close()
        else:
            kernel32 = kernel32 or ctypes.windll.kernel32
            kernel32.ReleaseMutex(self.handle)
            kernel32.CloseHandle(self.handle)
        self.handle = None
        self.owner = False


class SummonServer:
    """Qt local IPC server that dispatches SUMMON to a UI callback."""
    def __init__(self, callback, server_name: str = IPC_NAME) -> None:
        from PySide6.QtNetwork import QLocalServer
        self.server = QLocalServer()
        self.server.removeServer(server_name)
        if not self.server.listen(server_name):
            raise RuntimeError(f"Could not start ATLAS summon IPC server: {self.server.errorString()}")
        self.server.newConnection.connect(self._accept)
        self.callback = callback

    def _accept(self) -> None:
        while self.server.hasPendingConnections():
            socket = self.server.nextPendingConnection()
            socket.readyRead.connect(lambda s=socket: self._read(s))
            socket.disconnected.connect(socket.deleteLater)

    def _read(self, socket) -> None:
        if b"SUMMON" in bytes(socket.readAll()):
            self.callback()
        socket.disconnectFromServer()
