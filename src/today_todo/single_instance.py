from __future__ import annotations

import re
import tempfile
from pathlib import Path

from PySide6.QtCore import QLockFile, QObject, Signal
from PySide6.QtNetwork import QLocalServer, QLocalSocket


class SingleInstance(QObject):
    """A QLocalServer-based single-instance guard and activation channel."""

    activation_requested = Signal()

    def __init__(self, server_name: str, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._server_name = server_name
        self._server: QLocalServer | None = None
        safe_name = re.sub(r"[^A-Za-z0-9_.-]", "_", server_name)
        lock_path = Path(tempfile.gettempdir()) / f"{safe_name}.lock"
        self._lock = QLockFile(str(lock_path))

    def acquire(self) -> bool:
        if not self._lock.tryLock(0):
            self._notify_existing_instance()
            return False

        QLocalServer.removeServer(self._server_name)
        self._server = QLocalServer(self)
        self._server.newConnection.connect(self._handle_connection)
        # The lock still provides strict single-instance behavior if a platform
        # blocks the optional activation channel.
        self._server.listen(self._server_name)
        return True

    def _notify_existing_instance(self) -> None:
        probe = QLocalSocket(self)
        probe.connectToServer(self._server_name)
        if probe.waitForConnected(250):
            probe.write(b"activate")
            probe.flush()
            probe.waitForBytesWritten(250)
            probe.disconnectFromServer()

    def _handle_connection(self) -> None:
        if self._server is None:
            return
        while self._server.hasPendingConnections():
            socket = self._server.nextPendingConnection()
            if socket is None:
                continue
            socket.readyRead.connect(socket.readAll)
            socket.disconnected.connect(socket.deleteLater)
            socket.disconnectFromServer()
        self.activation_requested.emit()
