from __future__ import annotations

from atlas.core.autostart import is_autostart_enabled, set_autostart


class FakeWinreg:
    HKEY_CURRENT_USER = object()
    KEY_READ = 1
    KEY_SET_VALUE = 2
    KEY_WOW64_64KEY = 4
    REG_SZ = 1
    values = {}
    @classmethod
    def OpenKey(cls, *_args):
        return cls
    @classmethod
    def CreateKeyEx(cls, *_args):
        return cls
    @classmethod
    def QueryValueEx(cls, _key, name):
        if name not in cls.values:
            raise FileNotFoundError(name)
        return cls.values[name], cls.REG_SZ
    @classmethod
    def SetValueEx(cls, _key, name, _reserved, _kind, value):
        cls.values[name] = value
    @classmethod
    def DeleteValue(cls, _key, name):
        if name not in cls.values:
            raise FileNotFoundError(name)
        del cls.values[name]
    @staticmethod
    def CloseKey(_key):
        pass
    def __enter__(self): return self
    def __exit__(self, *_args): pass


def test_autostart_registry_toggle_and_command():
    FakeWinreg.values.clear()
    assert not is_autostart_enabled(winreg_module=FakeWinreg)
    assert set_autostart(True, winreg_module=FakeWinreg, command='"C:\\ATLAS.exe"')
    assert is_autostart_enabled(winreg_module=FakeWinreg)
    assert FakeWinreg.values["ATLAS"] == '"C:\\ATLAS.exe"'
    assert set_autostart(False, winreg_module=FakeWinreg)
    assert not is_autostart_enabled(winreg_module=FakeWinreg)
