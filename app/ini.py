"""Reads and edits desktop.ini while leaving every line it does not own alone."""
import codecs

SHELL = ".ShellClassInfo"
OURS = "FolderStudio"


def decode(data):
    if data.startswith(codecs.BOM_UTF16_LE):
        return data[2:].decode("utf-16-le", "replace")
    if data.startswith(codecs.BOM_UTF16_BE):
        return data[2:].decode("utf-16-be", "replace")
    if data.startswith(codecs.BOM_UTF8):
        return data[3:].decode("utf-8", "replace")
    try:
        return data.decode("mbcs")  # the PC's own code page, Windows only
    except LookupError:
        return data.decode("cp1252", "replace")


def encode(text):
    """Microsoft asks for Unicode here, so names in any language survive."""
    return codecs.BOM_UTF16_LE + text.encode("utf-16-le")


def _header(line):
    line = line.strip()
    return line[1:line.index("]")].strip().lower() if line.startswith("[") and "]" in line else None


def _key(line):
    line = line.strip()
    return line.split("=", 1)[0].strip().lower() if "=" in line and line[:1] not in ";#[" else None


def get(text, section, key):
    here = False
    for line in text.splitlines():
        head = _header(line)
        if head is not None:
            here = head == section.lower()
        elif here and _key(line) == key.lower():
            return line.split("=", 1)[1].strip()
    return None


def update(text, section, values):
    """Sets keys in a section. A value of None removes that key."""
    drop = {k.lower() for k in values}
    fresh = [f"{k}={v}" for k, v in values.items() if v is not None]
    out, here, placed = [], False, False
    for line in text.splitlines():
        head = _header(line)
        if head is not None:
            here = head == section.lower()
            out.append(line)
            if here and not placed:
                out += fresh
                placed = True
        elif not (here and _key(line) in drop):
            out.append(line)
    if not placed and fresh:
        out += [f"[{section}]", *fresh]
    return "\r\n".join(out) + "\r\n" if out else ""


def remove_section(text, section):
    out, here = [], False
    for line in text.splitlines():
        head = _header(line)
        if head is not None:
            here = head == section.lower()
        if not here:
            out.append(line)
    return "\r\n".join(out) + "\r\n" if out else ""


def is_blank(text):
    """True when nothing but empty sections and comments is left."""
    return all(_key(line) is None for line in text.splitlines())
