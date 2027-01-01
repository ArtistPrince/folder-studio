"""Folder Studio: colour folders, pin bookmarks on them and watch them move.

  python main.py                 open the window
  python main.py "D:\\Projects"   open it at that location
  python main.py --restore-all   put every folder back, without a window
"""
import os
import subprocess
import sys
import threading
import webbrowser

if sys.version_info < (3, 9):
    sys.exit("Folder Studio needs Python 3.9 or newer.")

from folders import Refused, Studio
from server import Server


def open_window(url):
    """Edge and Chrome can show a page as a plain app window. Otherwise the
    page opens as a normal browser tab."""
    if sys.platform == "win32":
        for base in ("ProgramFiles(x86)", "ProgramFiles", "LOCALAPPDATA"):
            for part in (r"Microsoft\Edge\Application\msedge.exe", r"Google\Chrome\Application\chrome.exe"):
                exe = os.path.join(os.environ.get(base, ""), part)
                if os.path.isfile(exe):
                    subprocess.Popen([exe, f"--app={url}", "--window-size=1280,860"])
                    return
    webbrowser.open(url)


def restore_all():
    studio = Studio()
    paths = studio.changed()
    if not paths:
        print("No folder is styled, so there is nothing to restore.")
        return 0
    print(f"{len(paths)} folder(s) will go back to how they were:\n")
    print("\n".join("  " + p for p in paths))
    if input("\nType yes and press Enter to go on: ").strip().lower() != "yes":
        print("Nothing was changed.")
        return 0
    failed = 0
    for path in paths:
        try:
            studio.restore(path)
            print("Restored  ", path)
        except Refused as e:
            failed += 1
            print("Not done  ", path, "-", e)
    return 1 if failed else 0


def main(args):
    if sys.stdout:  # old consoles can't show every folder name
        sys.stdout.reconfigure(errors="replace")
    if "--restore-all" in args:
        return restore_all()
    start = next((os.path.abspath(a.strip('"')) for a in args if not a.startswith("--")), None)
    if start and not os.path.isdir(start):
        print("That is not a folder:", start)
        start = None
    server = Server(start=start)
    print("Folder Studio is open in its own window.")
    print("This window closes by itself after you close that one.")
    if "--no-window" in args:
        print(server.url, flush=True)
    else:
        open_window(server.url)
    threading.Thread(target=server.close_when_left, daemon=True).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
