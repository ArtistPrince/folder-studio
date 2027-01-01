"""Run from the project folder:  python -m unittest discover tests"""
import http.client
import json
import os
import struct
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "app"))
import folders  # noqa: E402
import ico  # noqa: E402
import ini  # noqa: E402
from folders import Refused, Studio  # noqa: E402
from server import Server  # noqa: E402
from system import HIDDEN, READONLY, SYSTEM  # noqa: E402

RED = {"color": "#e5484d", "mark": "ribbon", "markColor": "#ffc400", "symbol": "code", "anim": "open", "note": ""}
PLAIN = {**RED, "color": None, "mark": "none", "symbol": "none"}
LOCALISED = "[.ShellClassInfo]\r\nLocalizedResourceName=Mine\r\nIconFile=old.ico\r\nIconIndex=2\r\n[ViewState]\r\nMode=4\r\n"


def pixels(shade=200):
    return {s: bytes([shade, 40, 40, 255]) * (s * s) for s in ico.SIZES}


def snapshot(root):
    """Every file with its bytes and date, and every folder with its date."""
    out = {}
    for base, _, files in os.walk(root):
        out[base] = os.stat(base).st_mtime_ns
        for f in files:
            p = os.path.join(base, f)
            out[p] = (Path(p).read_bytes(), os.stat(p).st_mtime_ns)
    return out


class Case(unittest.TestCase):
    def setUp(self):
        # Not the usual temp folder: on Windows it is inside AppData, which the app leaves alone.
        self.temp = tempfile.TemporaryDirectory(prefix=".folder-studio-test-", dir=Path.home())
        self.root = Path(self.temp.name).resolve()
        self.studio = Studio(self.root / "data")
        self.win = self.studio.win
        self.work = self.root / "work"
        self.dir = self.work / "Projekt ä हिंदी"
        (self.dir / "sub").mkdir(parents=True)
        (self.dir / "sub" / "a.txt").write_text("hello")
        (self.dir / "main.py").write_text("print(1)")
        os.utime(self.dir, (1_600_000_000, 1_600_000_000))
        self.before = snapshot(self.work)

    def tearDown(self):
        self.temp.cleanup()

    def ini_text(self, folder=None):
        return ini.decode(((folder or self.dir) / "desktop.ini").read_bytes())

    def overwrite(self, data):
        """Windows refuses to overwrite a hidden file, so the marks come off first."""
        p = self.dir / "desktop.ini"
        attrs = self.win.attrs(str(p)) if p.exists() else 0
        if attrs:
            self.win.set_attrs(str(p), 0)
        p.write_bytes(data)
        if attrs:
            self.win.set_attrs(str(p), attrs)

    def own(self, text, attrs=HIDDEN | SYSTEM, encoding="utf-16"):
        p = self.dir / "desktop.ini"
        self.overwrite(text.encode(encoding))
        self.win.set_attrs(str(p), attrs)
        os.utime(self.dir, (1_600_000_000, 1_600_000_000))


class Apply(Case):
    def test_writes_icon_and_marks_folder(self):
        self.studio.apply(self.dir, RED, pixels())
        icon = ini.get(self.ini_text(), ini.SHELL, "IconResource")
        self.assertTrue(icon.endswith(".ico,0"))
        self.assertTrue(os.path.isfile(icon[:-2]))
        self.assertEqual(self.win.attrs(str(self.dir / "desktop.ini")), HIDDEN | SYSTEM)
        self.assertEqual(self.win.attrs(str(self.dir)), READONLY)

    def test_date_modified_and_other_files_untouched(self):
        self.studio.apply(self.dir, RED, pixels())
        after = snapshot(self.work)
        after.pop(str(self.dir / "desktop.ini"))
        self.assertEqual(after, self.before)

    def test_new_look_gets_new_icon_name(self):
        self.studio.apply(self.dir, RED, pixels(10))
        one = ini.get(self.ini_text(), ini.SHELL, "IconResource")
        self.studio.apply(self.dir, RED, pixels(20))
        self.assertNotEqual(one, ini.get(self.ini_text(), ini.SHELL, "IconResource"))

    def test_note_shows_as_tooltip_and_cannot_add_entries(self):
        self.studio.apply(self.dir, {**RED, "note": "Due\r\n[.ShellClassInfo]\nCLSID=x"}, pixels())
        self.assertEqual(ini.get(self.ini_text(), ini.SHELL, "InfoTip"), "Due [.ShellClassInfo] CLSID=x")
        self.assertIsNone(ini.get(self.ini_text(), ini.SHELL, "CLSID"))

    def test_animation_alone_leaves_the_folder_alone(self):
        self.studio.apply(self.dir, {**PLAIN, "anim": "sway"})
        self.assertEqual(snapshot(self.work), self.before)
        self.assertEqual(self.studio.list(self.work)["folders"][0]["style"]["anim"], "sway")

    def test_bad_input_is_refused(self):
        for bad in ({"color": "red"}, {"mark": "skull"}, {"markColor": "url(x)"}, {"anim": 3}):
            with self.assertRaises(Refused):
                self.studio.apply(self.dir, {**RED, **bad}, pixels())
        with self.assertRaises(ValueError):
            self.studio.apply(self.dir, RED, {16: b"short"})
        self.assertEqual(snapshot(self.work), self.before)

    def test_failure_rolls_back(self):
        self.own(LOCALISED, HIDDEN)
        before = snapshot(self.work)
        real, calls = self.win.set_attrs, []

        def fail(path, value):
            calls.append(path)
            if str(path) == str(self.dir) and len(calls) < 6:
                raise PermissionError(13, "no")
            real(path, value)
        self.win.set_attrs = fail
        with self.assertRaises(Refused):
            self.studio.apply(self.dir, RED, pixels())
        self.win.set_attrs = real
        os.utime(self.dir / "desktop.ini", ns=(1, before[str(self.dir / "desktop.ini")][1]))
        self.assertEqual(snapshot(self.work), before)
        self.assertEqual(self.win.attrs(str(self.dir / "desktop.ini")), HIDDEN)
        self.assertEqual(self.studio.changed(), [])


class Restore(Case):
    def test_plain_folder_goes_back_exactly(self):
        for shade in (1, 2, 3):
            self.studio.apply(self.dir, RED, pixels(shade))
        self.studio.restore(self.dir)
        self.assertEqual(snapshot(self.work), self.before)
        self.assertEqual(self.win.attrs(str(self.dir)), 0)
        self.assertEqual(self.studio.changed(), [])

    def test_existing_desktop_ini_goes_back_exactly(self):
        for encoding, attrs in (("utf-16", HIDDEN | SYSTEM), ("cp1252", HIDDEN), ("utf-8-sig", 0)):
            with self.subTest(encoding):
                self.own(LOCALISED, attrs, encoding)
                self.win.set_attrs(str(self.dir), READONLY | SYSTEM)
                raw = (self.dir / "desktop.ini").read_bytes()
                self.studio.apply(self.dir, RED, pixels())
                text = self.ini_text()
                self.assertEqual(ini.get(text, ini.SHELL, "LocalizedResourceName"), "Mine")
                self.assertEqual(ini.get(text, "ViewState", "Mode"), "4")
                self.assertIsNone(ini.get(text, ini.SHELL, "IconFile"))
                self.studio.apply(self.dir, {**RED, "color": None, "mark": "star"}, pixels(9))
                self.studio.restore(self.dir)
                self.assertEqual((self.dir / "desktop.ini").read_bytes(), raw)
                self.assertEqual(self.win.attrs(str(self.dir / "desktop.ini")), attrs)
                self.assertEqual(self.win.attrs(str(self.dir)), READONLY | SYSTEM)

    def test_choosing_plain_yellow_also_restores(self):
        self.studio.apply(self.dir, RED, pixels())
        self.studio.apply(self.dir, PLAIN)
        self.assertEqual(snapshot(self.work), self.before)

    def test_edit_by_another_program_survives(self):
        self.own(LOCALISED)
        self.studio.apply(self.dir, {**RED, "note": "mine"}, pixels())
        self.overwrite(ini.encode(ini.update(self.ini_text(), "ViewState", {"Vid": "new"})))
        self.studio.apply(self.dir, {**RED, "note": "again"}, pixels(5))
        self.studio.restore(self.dir)
        text = self.ini_text()
        self.assertEqual(ini.get(text, "ViewState", "Vid"), "new")
        self.assertEqual(ini.get(text, ini.SHELL, "IconFile"), "old.ico")
        self.assertIsNone(ini.get(text, ini.SHELL, "IconResource"))
        self.assertIsNone(ini.get(text, ini.SHELL, "InfoTip"))
        self.assertNotIn("FolderStudio", text)

    def test_works_without_saved_records(self):
        self.studio.apply(self.dir, {**RED, "note": "x"}, pixels())
        self.studio.file.unlink()
        again = Studio(self.root / "data")
        again.win = self.win
        again.restore(self.dir)
        self.assertEqual(snapshot(self.work), self.before)
        self.assertEqual(self.win.attrs(str(self.dir)), 0)

    def test_damaged_records_are_kept_aside(self):
        self.studio.apply(self.dir, RED, pixels())
        self.studio.file.write_text("{oops")
        Studio(self.root / "data")
        self.assertTrue(list((self.root / "data").glob("state.damaged-*")))

    def test_renamed_folder_can_be_restored(self):
        self.studio.apply(self.dir, RED, pixels())
        new = self.dir.rename(self.work / "Renamed")
        if hasattr(self.win, "flags"):  # the stand-in tracks marks by path
            self.win.flags = {k.replace(str(self.dir), str(new)): v for k, v in self.win.flags.items()}
        listed = self.studio.list(self.work)["folders"][0]
        self.assertTrue(listed["applied"])
        self.assertEqual(self.studio.changed(), [str(new)])
        self.studio.restore(new)
        self.assertFalse((new / "desktop.ini").exists())
        self.assertEqual(self.studio.changed(), [])

    def test_copy_is_independent(self):
        self.studio.apply(self.dir, RED, pixels())
        copy = self.work / "Copy"
        copy.mkdir()
        (copy / "desktop.ini").write_bytes((self.dir / "desktop.ini").read_bytes())
        self.studio.apply(copy, {**RED, "color": "#3b63e6"}, pixels(7))
        self.studio.restore(copy)
        self.assertFalse((copy / "desktop.ini").exists())
        self.assertEqual(self.studio.changed(), [str(self.dir)])
        self.studio.restore(self.dir)
        self.assertFalse((self.dir / "desktop.ini").exists())

    def test_interrupted_write(self):
        self.own(LOCALISED)
        raw = (self.dir / "desktop.ini").read_bytes()

        def die(*_):
            self.overwrite(b"")
            raise KeyboardInterrupt
        self.studio._write = die
        with self.assertRaises(KeyboardInterrupt):
            self.studio.apply(self.dir, RED, pixels())
        del self.studio._write
        again = Studio(self.root / "data")
        self.assertEqual(again.changed(), [str(self.dir)])
        again.restore(self.dir)
        self.assertEqual((self.dir / "desktop.ini").read_bytes(), raw)

    def test_two_windows_share_records(self):
        other = Studio(self.root / "data")
        other.win = self.win
        second = self.work / "Second"
        second.mkdir()
        self.studio.apply(self.dir, RED, pixels())
        other.apply(second, RED, pixels())
        self.assertEqual(len(self.studio.changed()), 2)


class LeftAlone(Case):
    def test_refusals(self):
        os.symlink(self.dir, self.work / "link")
        self.win.protected_roots = lambda: [str(self.root / "Windows")]
        (self.root / "Windows" / "System32").mkdir(parents=True)
        for bad in (self.work / "link", self.dir / "main.py", self.work / "missing", "/", Path.home(),
                    self.root / "Windows", self.root / "Windows" / "System32", self.root / "data" / "icons"):
            with self.subTest(str(bad)), self.assertRaises(Refused):
                self.studio.apply(bad, RED, pixels())
        self.win.is_network = lambda p: True
        with self.assertRaises(Refused):
            self.studio.apply(self.dir, RED, pixels())


class Git(Case):
    def git(self, *args):
        return subprocess.run(["git", "-C", str(self.dir), *args], capture_output=True, text=True, check=True).stdout

    def test_clean_status_and_exact_restore(self):
        self.git("init", "-q")
        self.git("add", ".")
        exclude = self.dir / ".git" / "info" / "exclude"
        for start in (exclude.read_bytes(), b"no newline", None):
            with self.subTest(start):
                exclude.unlink() if start is None else exclude.write_bytes(start)
                self.studio.apply(self.dir, RED, pixels())
                self.studio.apply(self.dir, RED, pixels(3))
                self.assertNotIn("desktop.ini", self.git("status", "--porcelain"))
                self.studio.restore(self.dir)
                self.assertEqual(exclude.read_bytes() if exclude.exists() else None, start)

    def test_folder_inside_a_project_with_odd_name(self):
        self.git("init", "-q")
        odd = self.dir / "#my [app] v1!"
        odd.mkdir()
        self.studio.apply(odd, RED, pixels())
        self.assertNotIn("desktop.ini", self.git("status", "--porcelain", "-uall"))
        self.studio.restore(odd)
        self.studio.apply(odd, RED, pixels(), keep_out_of_git=False)
        self.assertIn("desktop.ini", self.git("status", "--porcelain", "-uall"))


class Icon(unittest.TestCase):
    def test_structure(self):
        data = ico.build(pixels())
        self.assertEqual(struct.unpack("<HHH", data[:6]), (0, 1, len(ico.SIZES)))
        end = 6 + 16 * len(ico.SIZES)
        for i, size in enumerate(ico.SIZES):
            w, h, _, _, _, bits, length, at = struct.unpack("<BBBBHHII", data[6 + i * 16:22 + i * 16])
            self.assertEqual((w or 256, h or 256, bits, at), (size, size, 32, end))
            end += length
        self.assertEqual(end, len(data))


class Web(Case):
    def setUp(self):
        super().setUp()
        self.server = Server(self.studio)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        super().tearDown()

    def ask(self, path, body=None, **headers):
        c = http.client.HTTPConnection("127.0.0.1", self.server.server_address[1])
        head = {"X-Token": self.server.token, **{k.replace("_", "-"): v for k, v in headers.items()}}
        c.request("POST" if body is not None else "GET", path, json.dumps(body) if body is not None else None, head)
        r = c.getresponse()
        return r.status, r.read()

    def test_only_our_window_gets_in(self):
        self.assertEqual(self.ask("/api/changed")[0], 200)
        self.assertEqual(self.ask("/api/changed", X_Token="guess")[0], 403)
        self.assertEqual(self.ask("/api/changed", Host="evil.example")[0], 403)
        self.assertEqual(self.ask("/api/restore", {"paths": []}, Origin="https://evil.example")[0], 403)
        self.assertEqual(self.ask("/api/alive?t=no")[0], 403)

    def test_pages_and_no_way_out_of_the_ui_folder(self):
        self.assertEqual(self.ask("/")[0], 200)
        for path in ("/../server.py", "/%2e%2e/server.py", "/figtree-LICENSE.txt", "/..\\server.py"):
            self.assertEqual(self.ask(path)[0], 404)

    def test_one_bad_folder_does_not_stop_the_rest(self):
        status, body = self.ask("/api/apply", {"items": [
            {"path": str(self.work / "gone"), "style": {**RED, "color": None, "mark": "none", "symbol": "none", "note": "n"}},
            {"path": str(self.dir), "style": {**PLAIN, "note": "hi"}}]})
        self.assertEqual(status, 200)
        self.assertEqual([r["ok"] for r in json.loads(body)], [False, True])
        self.assertEqual(ini.get(self.ini_text(), ini.SHELL, "InfoTip"), "hi")

    def test_nonsense_gets_a_plain_error(self):
        self.assertEqual(self.ask("/api/apply", {"items": "x"})[0], 400)
        self.assertEqual(self.ask("/api/list?path=/nope")[0], 400)
        self.assertEqual(self.ask("/api/open", {"path": str(self.dir / "main.py")})[0], 400)


class FakeDLL:
    """Answers the few Windows calls we make, to check how we call them."""
    flags, log = {}, []

    def __init__(self, name, **_):
        def fn(call):
            def run(*a):
                FakeDLL.log.append((call.__name__, *a))
                return call(*a)
            return run
        self.GetFileAttributesW = fn(self.get)
        self.SetFileAttributesW = fn(self.put)
        self.GetDriveTypeW = lambda p: 3
        self.SHGetSetFolderCustomSettings = fn(self.custom)
        self.SHChangeNotify = fn(self.notify)
        self.CoInitialize = self.CoUninitialize = lambda *a: 0

    def get(self, p):
        return FakeDLL.flags.get(p, 0x10 if os.path.isdir(p) else 0x2020) if os.path.exists(p) else 0xFFFFFFFF

    def put(self, p, v):
        FakeDLL.flags[p] = v | (0x10 if os.path.isdir(p) else 0)
        return 1

    def custom(self, s, folder, how):
        # Explorer's version rewrites desktop.ini and its attributes. Do worse.
        (Path(folder) / "desktop.ini").write_bytes(b"[.ShellClassInfo]\r\nIconResource=other\r\n")
        FakeDLL.flags[folder] |= 0x4
        return 0

    def notify(self, *a):
        pass


class WindowsCalls(Case):
    def test_apply_and_restore_through_the_windows_layer(self):
        import ctypes
        import system
        if hasattr(ctypes, "WinDLL"):
            self.addCleanup(setattr, ctypes, "WinDLL", ctypes.WinDLL)
        else:
            self.addCleanup(delattr, ctypes, "WinDLL")
        ctypes.WinDLL, FakeDLL.flags = FakeDLL, {}
        FakeDLL.flags[str(self.dir)] = 0x2010  # a folder left out of search
        self.studio.win = system.Windows()
        self.studio.apply(self.dir, RED, pixels())
        self.assertEqual(FakeDLL.flags[str(self.dir)], 0x2011)
        self.assertEqual(FakeDLL.flags[str(self.dir / "desktop.ini")] & 7, HIDDEN | SYSTEM)
        self.assertIsNotNone(ini.get(self.ini_text(), ini.OURS, "Id"))
        self.assertEqual([c[1] for c in FakeDLL.log if c[0] == "notify"], [0x2000, 0x1000])
        self.studio.restore(self.dir)
        self.assertEqual(FakeDLL.flags[str(self.dir)] & 7, 0)
        self.assertEqual(snapshot(self.work), self.before)


if __name__ == "__main__":
    unittest.main()
