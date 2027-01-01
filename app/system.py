"""Everything that is specific to Windows, behind a small interface.

On other systems a stand-in keeps the attributes in memory, so the rest of the
app can be tested anywhere.
"""
import os
import sys
from pathlib import Path

READONLY, HIDDEN, SYSTEM, NORMAL = 0x1, 0x2, 0x4, 0x80
IS_WINDOWS = sys.platform == "win32"


class StandIn:
    def __init__(self):
        self.flags = {}

    def attrs(self, path):
        return self.flags.get(os.path.abspath(path), 0)

    def set_attrs(self, path, value):
        if os.path.exists(path):
            self.flags[os.path.abspath(path)] = value & (READONLY | HIDDEN | SYSTEM)

    def tell_explorer(self, folder, icon):
        pass

    def refresh(self, folder):
        pass

    def is_network(self, path):
        return path.startswith("\\\\")

    def protected_roots(self):
        return []

    def drives(self):
        return ["/"]

    def open_folder(self, path):
        raise OSError("Opening folders works on Windows only.")


class Windows:
    def __init__(self):
        import ctypes
        from ctypes import wintypes as w

        self.c = ctypes
        self.k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        self.shell = ctypes.WinDLL("shell32")
        self.k32.GetFileAttributesW.argtypes, self.k32.GetFileAttributesW.restype = [w.LPCWSTR], w.DWORD
        self.k32.SetFileAttributesW.argtypes, self.k32.SetFileAttributesW.restype = [w.LPCWSTR, w.DWORD], w.BOOL
        self.k32.GetDriveTypeW.argtypes, self.k32.GetDriveTypeW.restype = [w.LPCWSTR], w.UINT

        class Settings(ctypes.Structure):  # SHFOLDERCUSTOMSETTINGS
            _fields_ = [
                ("dwSize", w.DWORD), ("dwMask", w.DWORD), ("pvid", ctypes.c_void_p),
                ("pszWebViewTemplate", w.LPWSTR), ("cchWebViewTemplate", w.DWORD),
                ("pszWebViewTemplateVersion", w.LPWSTR),
                ("pszInfoTip", w.LPWSTR), ("cchInfoTip", w.DWORD),
                ("pclsid", ctypes.c_void_p), ("dwFlags", w.DWORD),
                ("pszIconFile", w.LPWSTR), ("cchIconFile", w.DWORD), ("iIconIndex", ctypes.c_int),
                ("pszLogo", w.LPWSTR), ("cchLogo", w.DWORD),
            ]

        self.Settings = Settings
        self.shell.SHGetSetFolderCustomSettings.argtypes = [ctypes.POINTER(Settings), w.LPCWSTR, w.DWORD]
        self.shell.SHGetSetFolderCustomSettings.restype = ctypes.c_long
        self.shell.SHChangeNotify.argtypes = [ctypes.c_long, w.UINT, w.LPCWSTR, w.LPCWSTR]
        self.shell.SHChangeNotify.restype = None

    def attrs(self, path):
        value = self.k32.GetFileAttributesW(str(path))
        if value == 0xFFFFFFFF:
            raise self.c.WinError(self.c.get_last_error())
        return value & (READONLY | HIDDEN | SYSTEM)

    def set_attrs(self, path, value):
        now = self.k32.GetFileAttributesW(str(path))
        if now == 0xFFFFFFFF:
            raise self.c.WinError(self.c.get_last_error())
        # Only our three bits change. Archive, "not indexed" and OneDrive bits stay.
        value = (now & 0x183120) | value or NORMAL
        if not self.k32.SetFileAttributesW(str(path), value):
            raise self.c.WinError(self.c.get_last_error())

    def tell_explorer(self, folder, icon):
        """The call File Explorer itself uses, because it refreshes the icon at
        once. If it fails, the icon still changes, only later."""
        s = self.Settings()
        s.dwSize, s.dwMask = self.c.sizeof(s), 0x10  # FCSM_ICONFILE
        s.pszIconFile, s.iIconIndex = icon, 0
        ole = self.c.WinDLL("ole32")
        ole.CoInitialize(None)
        try:
            self.shell.SHGetSetFolderCustomSettings(self.c.byref(s), str(folder), 0x2)  # FCS_FORCEWRITE
        except OSError:
            pass
        finally:
            ole.CoUninitialize()

    def refresh(self, folder):
        path_w = 0x0005 | 0x3000  # SHCNF_PATHW | SHCNF_FLUSHNOWAIT
        self.shell.SHChangeNotify(0x2000, path_w, str(folder), None)  # SHCNE_UPDATEITEM
        self.shell.SHChangeNotify(0x1000, path_w, os.path.dirname(str(folder)), None)  # SHCNE_UPDATEDIR

    def is_network(self, path):
        return path.startswith("\\\\") or self.k32.GetDriveTypeW(os.path.splitdrive(path)[0] + "\\") == 4

    def protected_roots(self):
        names = ("SystemRoot", "ProgramFiles", "ProgramFiles(x86)", "ProgramW6432", "ProgramData", "APPDATA", "LOCALAPPDATA")
        return [os.environ[n] for n in names if os.environ.get(n)]

    def drives(self):
        return [f"{c}:\\" for c in "ABCDEFGHIJKLMNOPQRSTUVWXYZ" if self.k32.GetDriveTypeW(f"{c}:\\") in (2, 3)]

    def open_folder(self, path):
        os.startfile(path, "explore")


def current():
    return Windows() if IS_WINDOWS else StandIn()


def data_folder():
    """Not AppData: Python from the Microsoft Store writes to a private copy of
    it, where File Explorer would not find the icons."""
    return Path(os.environ.get("FOLDER_STUDIO_DATA") or Path.home() / ".folder-studio")
