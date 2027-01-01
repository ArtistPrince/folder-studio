# Folder Studio

Colour your Windows folders, put a bookmark on them, and watch them move.

**Website and live demo:** https://folder-studio-iota.vercel.app

- **In File Explorer:** your real folders get the colour, bookmark and symbol you pick, in every view, Details included. An optional note shows when you point at the folder.
- **In the Folder Studio window:** the same folders also move: open, bounce, sway, breathe, shine or run through a rainbow.

File Explorer itself can't play animated folder icons. Windows gives each folder one still icon, so the movement lives in the app's window.

## Set up (once)

1. Right-click the zip, choose **Properties**, tick **Unblock** if it's there, press **OK**. Then extract the zip to a place where it can stay, such as `D:\Tools\folder-studio`.
2. You need Python 3.9 or newer. To check, open a terminal and run `py -3 --version`. If that fails, install Python from https://www.python.org/downloads/ and tick **Add python.exe to PATH** in the installer.

There is nothing else to install. The app uses only what comes with Python and opens its window in Edge or Chrome.

## Use it

1. Double-click **Start Folder Studio.bat**. If Windows shows a blue warning, choose **More info**, then **Run anyway**.
2. Pick the folder that holds your project folders. You can also drag that folder onto the `.bat` file.
3. Click a folder and choose a colour, bookmark, symbol, animation or note. Hold **Ctrl** or **Shift** to pick several. **Colour them all** gives every folder its own colour.
4. Press **Apply to folders**. Nothing on your PC changes before that.

Try one folder first and look at it in File Explorer. If the old icon is still there, press **F5**.

Double-click a folder in the window to open it in File Explorer. **Ctrl+Z** takes back your last change before you apply it.

## Undo

- **One folder:** select it and press **Restore original**.
- **Every folder:** press **Restore every folder**, or run **Restore all folders.bat**, which works without the window.

## What it does to a folder

It adds a small hidden file called `desktop.ini`, which is the standard Windows way to give a folder its own icon, and sets the folder's read-only mark, which tells Windows to read that file. You can still add, edit and delete files in the folder as before.

It never moves, renames or deletes your files, and it keeps the folder's **Date modified**. If a folder already had a `desktop.ini`, an exact copy is saved first and comes back when you restore.

- **Git:** `desktop.ini` would show up as a new file, so the app adds one line to that project's `.git/info/exclude`, which stays on your PC and is never committed. Untick **Keep the colour file out of Git** if you don't want that. Restoring takes the line out.
- **OneDrive:** it doesn't sync `desktop.ini`, so the colours show on this PC only.
- **Left alone:** whole drives, Windows and program folders, your user folder, shortcuts to other folders, and network folders.
- **Where it keeps things:** icons and the saved originals are in `C:\Users\<you>\.folder-studio`. Don't delete that folder while folders are styled.

To remove the app, restore every folder first, then delete the app's folder and `.folder-studio`.

## If something doesn't work

- **"Windows didn't allow the change":** Windows Security may be guarding that location (Ransomware protection, Controlled folder access), or the folder belongs to another user.
- **A folder stays yellow after F5:** close and reopen File Explorer, because it remembers old icons for a while.
- **The window says it has stopped:** start it again. Applied styles are safe.

## What was tested

On Windows 11 with Python 3.12:

- 26 automatic tests: applying, exact restore, an existing `desktop.ini`, renamed and copied folders, Git, a write cut off halfway, and web pages trying to reach the app.
- The app itself on test folders, including a Hindi name and one with brackets: styling them, then restoring them.
- The icons Windows returns for those folders, at 16 and 32 pixels.

Not tested: how quickly an open File Explorer window refreshes, and OneDrive folders.

## The code

| File | What it does |
|---|---|
| `app/main.py` | Starts the app and opens the window |
| `app/server.py` | Links the window to your folders, on this PC only |
| `app/folders.py` | Applies and restores styles |
| `app/system.py` | The Windows calls |
| `app/ini.py`, `app/ico.py` | Read and write `desktop.ini` and icon files |
| `app/ui/art.js` | The folder drawing, colours, bookmarks and symbols |
| `app/ui/app.js`, `app.css` | The window |
| `app/ui/fold.css` | The folder animations, shared with the website |
| `site/`, `build.mjs` | The website and its build |

To add a colour, add a line to `COLORS` in `art.js`. To run the tests: `py -3 -m unittest discover tests`.

The Figtree font is included under the SIL Open Font License (`app/ui/figtree-LICENSE.txt`).

## The website

`site/` is the landing page. Its live demo is the app's own window with sample folders. To build it you need Node 22.2 or newer:

```
npm run build
py -3 -m http.server 4173 -d dist
```

The build also packs the app into `dist/folder-studio.zip` for the Download button. Vercel runs the same build, set in `vercel.json`, and publishes every push to `main`.
