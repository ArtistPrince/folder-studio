"""Applies styles to real folders and puts them back.

What it touches in a folder: desktop.ini, the folder's read-only bit and, if
asked, one line in .git/info/exclude. It never moves, renames or deletes
anything else. The original state is saved to disk before the first change.
"""
import base64
import hashlib
import json
import os
import re
import stat
import threading
import time
import uuid

import ico
import ini
import system
from system import HIDDEN, READONLY, SYSTEM

ICON_KEYS = ("IconResource", "IconFile", "IconIndex")
MARKS = {"none", "ribbon", "star", "heart", "flag", "tick"}
SYMBOLS = {"none", "code", "book", "work", "shop", "health", "money", "photo", "music", "voice", "idea", "lock"}
ANIMS = {"open", "bounce", "sway", "breathe", "shine", "rainbow", "none"}


class Refused(Exception):
    """A reason, in plain words, for leaving a folder alone."""


def clean_style(raw):
    colour = re.compile(r"#[0-9a-f]{6}")
    style = {
        "color": raw.get("color"), "mark": raw.get("mark"), "markColor": raw.get("markColor"),
        "symbol": raw.get("symbol"), "anim": raw.get("anim"),
        # One line only: a line break here could add entries to desktop.ini.
        "note": " ".join("".join(c if c.isprintable() else " " for c in str(raw.get("note") or "")).split())[:120],
    }
    ok = ((style["color"] is None or colour.fullmatch(str(style["color"]))) and colour.fullmatch(str(style["markColor"]))
          and style["mark"] in MARKS and style["symbol"] in SYMBOLS and style["anim"] in ANIMS)
    if not ok:
        raise Refused("That style is not one this app knows.")
    return style


def changes_icon(style):
    return bool(style["color"]) or style["mark"] != "none" or style["symbol"] != "none"


class Studio:
    def __init__(self, data=None, win=None):
        self.win = win or system.current()
        self.data = data or system.data_folder()
        self.icons = self.data / "icons"
        self.icons.mkdir(parents=True, exist_ok=True)
        self.file = self.data / "state.json"
        self.lock = threading.RLock()
        self.state = {"version": 1, "records": {}, "anims": {}, "last": None}
        self.stamp = None
        self._sync()

    # --- small helpers ---------------------------------------------------------
    def _sync(self):
        """Picks up what another open window saved since we last looked."""
        try:
            stamp = os.stat(self.file).st_mtime_ns
            if stamp != self.stamp:
                self.state.update(json.loads(self.file.read_text("utf-8")))
                self.stamp = stamp
        except FileNotFoundError:
            pass
        except ValueError:
            # Keep the damaged file. Styled folders can still be restored,
            # because desktop.ini itself holds what is needed.
            os.replace(self.file, self.data / f"state.damaged-{int(time.time())}.json")

    def _save(self):
        temp = self.file.with_suffix(".tmp")
        with open(temp, "w", encoding="utf-8") as f:
            json.dump(self.state, f, indent=1, ensure_ascii=False)
            f.flush()
            os.fsync(f.fileno())
        os.replace(temp, self.file)
        self.stamp = os.stat(self.file).st_mtime_ns

    def set_last(self, path):
        with self.lock:
            self._sync()
            self.state["last"] = path
            self._save()

    @staticmethod
    def _key(path):
        return os.path.normcase(os.path.abspath(path))

    @staticmethod
    def _ini(folder):
        return os.path.join(folder, "desktop.ini")

    def _read(self, folder):
        try:
            with open(self._ini(folder), "rb") as f:
                return f.read()
        except FileNotFoundError:
            return None

    def _write(self, folder, data, attrs):
        """Writes desktop.ini in place. Windows refuses to overwrite a hidden or
        system file, so those bits come off first."""
        path = self._ini(folder)
        if os.path.exists(path):
            self.win.set_attrs(path, 0)
        with open(path, "wb") as f:
            f.write(data)
        self.win.set_attrs(path, attrs)

    def _delete(self, folder):
        path = self._ini(folder)
        if os.path.exists(path):
            self.win.set_attrs(path, 0)
            os.remove(path)

    def _set_folder(self, folder, want):
        if self.win.attrs(folder) != want:
            self.win.set_attrs(folder, want)

    # --- which folders are left alone --------------------------------------------
    def why_not(self, folder):
        """The reason this folder can't be styled, or None."""
        path = os.path.abspath(folder)
        try:
            info = os.lstat(path)
        except OSError:
            return "This folder can't be found."
        tag = getattr(info, "st_reparse_tag", 0)
        if stat.S_ISLNK(info.st_mode) or tag == getattr(stat, "IO_REPARSE_TAG_MOUNT_POINT", -1):
            return "This is a shortcut to another folder, so it is left alone."
        if not stat.S_ISDIR(info.st_mode):
            return "This is not a folder."
        if self.win.is_network(path):
            return "This is on a network. Windows ignores custom icons on many network folders."
        key = self._key(path)
        if os.path.dirname(key) == key:
            return "This is a whole drive."
        home = self._key(os.path.expanduser("~"))
        if key in (home, os.path.dirname(home)):
            return "This is your Windows user folder."
        for root in [*self.win.protected_roots(), str(self.data)]:
            root = self._key(root)
            if key == root or key.startswith(root + os.sep):
                return "This folder belongs to Windows or to an app."
        if len(path) > 240:
            return "The folder's path is too long for Windows icons."
        if system.IS_WINDOWS and os.path.exists(self._ini(path)):
            try:
                with open(self._ini(path) + ":Zone.Identifier"):
                    return "Its desktop.ini came from the internet, so Windows ignores it."
            except OSError:
                pass
        return None

    def _record(self, folder, text):
        """Finds the saved original, even after the folder was renamed or moved."""
        rid = ini.get(text, ini.OURS, "Id") if text else None
        rec = self.state["records"].get(rid) if rid else None
        return rid, rec

    # --- listing --------------------------------------------------------------------
    def list(self, path):
        path = os.path.abspath(os.path.expanduser(path))
        if not os.path.isdir(path):
            raise Refused("That location can't be found.")
        found = []
        try:
            entries = list(os.scandir(path))
        except OSError:
            raise Refused("Windows doesn't let this app read that location.") from None
        for entry in entries:
            try:
                if not entry.is_dir() or self.win.attrs(entry.path) & (HIDDEN | SYSTEM) == HIDDEN | SYSTEM:
                    continue
                os.stat(entry.path)
                found.append((entry.path, entry.name))
            except OSError:
                continue
        with self.lock:
            self._sync()
            items = [self._describe(p, n) for p, n in found]
        items.sort(key=lambda f: [int(t) if t.isdigit() else t for t in re.split(r"(\d+)", f["name"].casefold())])
        parent = os.path.dirname(path)
        return {"path": path, "parent": parent if parent != path else None, "folders": items}

    def _describe(self, path, name):
        blocked, style, applied, own_icon = self.why_not(path), None, False, False
        try:
            raw = self._read(path)
        except OSError:
            raw, blocked = None, blocked or "Windows doesn't let this app read this folder."
        if raw:
            text = ini.decode(raw)
            rid, rec = self._record(path, text)
            if rid:
                applied, style = True, dict(rec["style"]) if rec else None
                if rec and rec["path"] != path and not self._still_ours(rec["path"], rid):
                    rec["path"], rec["active"] = path, True  # renamed or moved since
                    self._save()
            else:
                own_icon = any(ini.get(text, ini.SHELL, k) for k in ICON_KEYS[:2])
        anim = self.state["anims"].get(self._key(path))
        if anim:
            style = {**(style or {"color": None, "mark": "none", "markColor": "#e11d2e", "symbol": "none", "note": ""}), "anim": anim}
        return {"path": path, "name": name, "modified": int(os.stat(path).st_mtime * 1000), "style": style,
                "applied": applied, "ownIcon": own_icon, "blocked": blocked, "git": self._git_dir(path) is not None}

    # --- apply -------------------------------------------------------------------------
    def apply(self, folder, raw_style, images=None, keep_out_of_git=True):
        folder = os.path.abspath(folder)
        style = clean_style(raw_style)
        with self.lock:
            self._sync()
            reason = self.why_not(folder)
            if reason:
                raise Refused(reason)
            self._remember_anim(folder, style["anim"])
            if not changes_icon(style) and not style["note"]:
                # Nothing is left for File Explorer to show.
                raw = self._read(folder)
                if raw and ini.get(ini.decode(raw), ini.OURS, "Id"):
                    self.restore(folder, keep_anim=True)
                else:
                    self._save()
                return
            icon = self._store_icon(images) if changes_icon(style) else None
            before, times = self._read(folder), os.stat(folder)
            ini_attrs = self.win.attrs(self._ini(folder)) if before is not None else 0
            folder_attrs = self.win.attrs(folder)
            text = ini.decode(before) if before is not None else ""
            rid, rec = self._record(folder, text)
            if rec and self._key(rec["path"]) != self._key(folder) and self._still_ours(rec["path"], rid):
                # A copy made in File Explorer carries the same id. Give it its own.
                rec, rid = {**rec, "git": None}, None
            if rid and (not rec or self._sha(before) != rec.get("wrote")):
                # Someone edited desktop.ini after us, or our records are gone.
                # What is left without our entries is the state to go back to.
                first = self._without_ours(text, rec)
                rec = {"ini": self._b64(ini.encode(first)) if first is not None else None,
                       "iniAttrs": HIDDEN | SYSTEM, "git": (rec or {}).get("git"),
                       "readonly": rec["readonly"] if rec else ini.get(text, ini.OURS, "WasReadOnly") == "1"}
            elif not rec:
                rec = {"ini": self._b64(before) if before is not None else None, "iniAttrs": ini_attrs,
                       "readonly": bool(folder_attrs & READONLY), "git": None}
            rid = rid or uuid.uuid4().hex
            rec = {**rec, "path": folder, "style": style, "active": True}
            old = self.state["records"].get(rid)
            for i, other in self.state["records"].items():
                if i != rid and self._key(other["path"]) == self._key(folder):
                    other["active"] = False
            self.state["records"][rid] = {**rec, "wrote": (old or {}).get("wrote"), "pending": True}
            self._save()  # the way back is on disk before anything changes

            original = base64.b64decode(rec["ini"]) if rec["ini"] else None
            first = ini.decode(original) if original is not None else ""
            keep = {k: ini.get(first, ini.SHELL, k) for k in (*ICON_KEYS, "InfoTip")}
            shell = dict(keep)
            if icon:
                shell.update({"IconResource": f"{icon},0", "IconFile": None, "IconIndex": None})
            if style["note"]:
                shell["InfoTip"] = style["note"]
            text = ini.update(first, ini.SHELL, shell)
            text += "\r\n".join([f"[{ini.OURS}]", f"Id={rid}", f"NewFile={int(original is None)}",
                                 f"WasReadOnly={int(rec['readonly'])}",
                                 *(f"Was{k}={v}" for k, v in keep.items() if v is not None)]) + "\r\n"
            data = ini.encode(text)
            try:
                self._write(folder, data, HIDDEN | SYSTEM)
                self._set_folder(folder, folder_attrs | READONLY)
                if icon:
                    self.win.tell_explorer(folder, icon)
                if self._read(folder) != data or self.win.attrs(self._ini(folder)) != HIDDEN | SYSTEM:
                    self._write(folder, data, HIDDEN | SYSTEM)
                self._set_folder(folder, folder_attrs | READONLY)
                if rec["git"]:  # the folder may have moved inside its project
                    self._git_unhide(folder, rec["git"])
                rec["git"] = self._git_hide(folder) if keep_out_of_git else None
            except OSError as e:
                # Put this folder back exactly as it was a moment ago.
                try:
                    self._delete(folder) if before is None else self._write(folder, before, ini_attrs)
                    self.win.set_attrs(folder, folder_attrs)
                except OSError:
                    pass
                if old:
                    self.state["records"][rid] = old
                else:
                    del self.state["records"][rid]
                self._save()
                raise Refused(self._plain(e)) from e
            finally:
                self._keep_date(folder, times)
            rec["wrote"] = self._sha(data)
            rec.pop("pending", None)
            self.state["records"][rid] = rec
            self._save()
            self.win.refresh(folder)

    # --- restore -----------------------------------------------------------------------------
    def restore(self, folder, keep_anim=False):
        folder = os.path.abspath(folder)
        with self.lock:
            self._sync()
            if not os.path.isdir(folder):
                raise Refused("It was moved or deleted. Open its new location here and restore it there.")
            raw, times, attrs = self._read(folder), os.stat(folder), self.win.attrs(folder)
            text = ini.decode(raw) if raw else ""
            rid, rec = self._record(folder, text)
            if not rid:  # another program replaced desktop.ini; find the record by place
                rid, rec = next(((i, r) for i, r in self.state["records"].items()
                                 if r["active"] and self._key(r["path"]) == self._key(folder)), (None, None))
                if not rec:
                    raise Refused("This folder has no style to restore.")
            try:
                if rec and (rec.get("pending") or raw is not None and self._sha(raw) == rec.get("wrote")):
                    # Also when a power cut stopped us halfway through writing.
                    self.win.tell_explorer(folder, None)
                    if rec["ini"] is None:
                        self._delete(folder)
                    else:
                        self._write(folder, base64.b64decode(rec["ini"]), rec["iniAttrs"])
                elif raw is not None and ini.get(text, ini.OURS, "Id"):
                    left = self._without_ours(text, rec)
                    self.win.tell_explorer(folder, None)
                    if left is None:
                        self._delete(folder)
                    else:
                        self._write(folder, ini.encode(left), HIDDEN | SYSTEM)
                was_readonly = rec["readonly"] if rec else ini.get(text, ini.OURS, "WasReadOnly") == "1"
                self._set_folder(folder, attrs | READONLY if was_readonly else attrs & ~READONLY)
                if rec and rec["git"]:
                    self._git_unhide(folder, rec["git"])
                    rec["git"] = None
            except OSError as e:
                try:
                    if raw is not None and self._read(folder) != raw:
                        self._write(folder, raw, HIDDEN | SYSTEM)
                    self.win.set_attrs(folder, attrs)
                except OSError:
                    pass
                raise Refused(self._plain(e)) from e
            finally:
                self._keep_date(folder, times)
            if rec and self._key(rec["path"]) == self._key(folder) or rec and not self._still_ours(rec["path"], rid):
                rec["active"] = False
            if not keep_anim:
                self.state["anims"].pop(self._key(folder), None)
            self._save()
            self.win.refresh(folder)

    def _without_ours(self, text, rec):
        """desktop.ini without our entries, for a file that was edited after we
        wrote it. Anything others added stays. None means nothing is left."""
        shell = {}
        icon = ini.get(text, ini.SHELL, "IconResource") or ""
        if self._key(icon.rsplit(",", 1)[0]).startswith(self._key(str(self.icons)) + os.sep):
            shell.update({k: ini.get(text, ini.OURS, "Was" + k) for k in ICON_KEYS})
        if not rec or ini.get(text, ini.SHELL, "InfoTip") == rec["style"]["note"]:
            shell["InfoTip"] = ini.get(text, ini.OURS, "WasInfoTip")
        left = ini.remove_section(ini.update(text, ini.SHELL, shell), ini.OURS)
        return None if ini.get(text, ini.OURS, "NewFile") == "1" and ini.is_blank(left) else left

    def changed(self):
        with self.lock:
            self._sync()
        return sorted(r["path"] for r in self.state["records"].values() if r["active"])

    # --- pieces ---------------------------------------------------------------------------------
    @staticmethod
    def _b64(data):
        return base64.b64encode(data).decode()

    @staticmethod
    def _sha(data):
        return hashlib.sha256(data).hexdigest() if data is not None else None

    @staticmethod
    def _keep_date(folder, times):
        """Writing desktop.ini would move the folder to the top of "Date
        modified", so the old date goes back."""
        try:
            os.utime(folder, ns=(times.st_atime_ns, times.st_mtime_ns))
        except OSError:
            pass

    @staticmethod
    def _plain(e):
        if isinstance(e, PermissionError):
            return "Windows didn't allow the change. The folder was left as it was."
        return f"The change didn't work ({e.strerror or e}). The folder was left as it was."

    def _still_ours(self, path, rid):
        try:
            raw = self._read(path)
        except OSError:
            return False
        return bool(raw) and ini.get(ini.decode(raw), ini.OURS, "Id") == rid

    def _remember_anim(self, folder, anim):
        if anim == "open":
            self.state["anims"].pop(self._key(folder), None)
        else:
            self.state["anims"][self._key(folder)] = anim

    def _store_icon(self, images):
        """The file name comes from the picture. A new look gets a new name, so
        File Explorer can't show an old picture from its icon cache."""
        data = ico.build(images or {})
        path = self.icons / f"{hashlib.sha256(data).hexdigest()[:16]}.ico"
        if not path.exists():
            temp = path.with_suffix(".tmp")
            temp.write_bytes(data)
            os.replace(temp, path)
        return str(path)

    # --- Git: keep desktop.ini out of commits without touching tracked files ----------------------
    @staticmethod
    def _git_dir(folder):
        """The .git folder of the project this folder is in, looking a few levels up."""
        here = folder
        for _ in range(12):
            git = os.path.join(here, ".git")
            if os.path.isdir(os.path.join(git, "objects")):
                return here, git
            up = os.path.dirname(here)
            if up == here:
                return None
            here = up
        return None

    def _git_hide(self, folder):
        found = self._git_dir(folder)
        if not found:
            return None
        root, git = found
        rel = os.path.relpath(self._ini(folder), root).replace(os.sep, "/")
        line = "/" + re.sub(r"([\\*?\[\]!# ])", r"\\\1", rel)
        path = os.path.join(git, "info", "exclude")
        try:
            made, old = not os.path.exists(path), b""
            if not made:
                with open(path, "rb") as f:
                    old = f.read()
            if line.encode() in old.splitlines():
                return None
            os.makedirs(os.path.dirname(path), exist_ok=True)
            joint = b"" if not old or old.endswith(b"\n") else b"\n"
            with open(path, "ab") as f:
                f.write(joint + line.encode() + b"\n")
            return {"line": line, "made": made, "joint": bool(joint)}
        except OSError:
            return None  # Git still works, it just lists desktop.ini as a new file

    def _git_unhide(self, folder, note):
        found = self._git_dir(folder)
        if not found:
            return
        path = os.path.join(found[1], "info", "exclude")
        try:
            with open(path, "rb") as f:
                data = f.read()
            line = note["line"].encode() + b"\n"
            at = data.rfind(line)
            if at < 0 or (at and data[at - 1:at] != b"\n"):
                return
            start = at - 1 if note["joint"] and at + len(line) == len(data) else at
            data = data[:start] + data[at + len(line):]
            if not data and note["made"]:
                os.remove(path)
            else:
                with open(path, "wb") as f:
                    f.write(data)
        except OSError:
            pass
