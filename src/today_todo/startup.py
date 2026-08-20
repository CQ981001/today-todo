from __future__ import annotations

import os
import sys
from pathlib import Path


class StartupManager:
    """Manage the current user's Windows Run entry."""

    RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
    VALUE_NAME = "TodayTodo"

    @property
    def is_supported(self) -> bool:
        return os.name == "nt"

    @property
    def command(self) -> str:
        executable = str(Path(sys.executable).resolve())
        if getattr(sys, "frozen", False):
            return f'"{executable}"'
        return f'"{executable}" -m today_todo'

    def is_enabled(self) -> bool:
        if not self.is_supported:
            return False
        import winreg

        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, self.RUN_KEY) as key:
                value, _ = winreg.QueryValueEx(key, self.VALUE_NAME)
        except FileNotFoundError:
            return False
        return bool(value)

    def set_enabled(self, enabled: bool) -> None:
        if not self.is_supported:
            raise RuntimeError("开机启动仅支持 Windows。")
        import winreg

        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, self.RUN_KEY) as key:
            if enabled:
                winreg.SetValueEx(
                    key,
                    self.VALUE_NAME,
                    0,
                    winreg.REG_SZ,
                    self.command,
                )
            else:
                try:
                    winreg.DeleteValue(key, self.VALUE_NAME)
                except FileNotFoundError:
                    pass
