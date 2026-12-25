"""What people may upload. The name's ending and the content must agree, whatever type the browser claims."""

import re
import unicodedata
import zipfile
from collections.abc import Callable
from io import BytesIO

from fastapi import HTTPException

MAX_BYTES = 10 * 1024 * 1024
MAX_NAME = 150
OFFICE = "application/vnd.openxmlformats-officedocument."


def _text(data: bytes) -> bool:
    return b"\0" not in data


def _office(folder: str) -> Callable[[bytes], bool]:
    def check(data: bytes) -> bool:
        try:
            names = zipfile.ZipFile(BytesIO(data)).namelist()  # reads the list of parts, unpacks nothing
        except (zipfile.BadZipFile, NotImplementedError, ValueError):
            return False
        macros = any(n.lower().endswith("vbaproject.bin") for n in names)
        return "[Content_Types].xml" in names and any(n.startswith(folder) for n in names) and not macros
    return check


def _jpeg(data: bytes) -> bool:
    return data.startswith(b"\xff\xd8\xff")


TYPES: dict[str, tuple[str, Callable[[bytes], bool]]] = {
    "pdf": ("application/pdf", lambda d: b"%PDF-" in d[:1024]),
    "png": ("image/png", lambda d: d.startswith(b"\x89PNG\r\n\x1a\n")),
    "jpg": ("image/jpeg", _jpeg),
    "jpeg": ("image/jpeg", _jpeg),
    "webp": ("image/webp", lambda d: d[:4] == b"RIFF" and d[8:12] == b"WEBP"),
    "docx": (OFFICE + "wordprocessingml.document", _office("word/")),
    "xlsx": (OFFICE + "spreadsheetml.sheet", _office("xl/")),
    "pptx": (OFFICE + "presentationml.presentation", _office("ppt/")),
    "csv": ("text/csv", _text),
    "txt": ("text/plain", _text),
}


def clean_name(raw: str) -> tuple[str, str]:
    """A name that is safe to show and to save on any computer, and its lower-case ending."""
    name = re.split(r"[/\\]", unicodedata.normalize("NFC", raw))[-1]
    # Control and invisible characters can make a name read differently from what it is.
    name = "".join(c for c in name if unicodedata.category(c)[0] != "C")
    stem, dot, ending = re.sub(r'[<>:"|?*]', "_", name).rstrip(" .").rpartition(".")
    if not dot or ending.lower() not in TYPES:
        raise HTTPException(415, "Share a PDF, PNG, JPG, WebP, Word, Excel, PowerPoint, CSV or TXT file.")
    return f"{stem.strip(' .')[:MAX_NAME - len(ending) - 1] or 'file'}.{ending}", ending.lower()


def check(raw_name: str, data: bytes) -> tuple[str, str]:
    """The name to keep and the type to serve the file as. Raises when the file is not acceptable."""
    name, ending = clean_name(raw_name)
    if not data:
        raise HTTPException(422, "This file is empty.")
    mime_type, matches = TYPES[ending]
    if not matches(data):
        raise HTTPException(415, f"This isn’t a {ending.upper()} file we can accept. It may be damaged, renamed, "
                                 "password-protected or contain macros.")
    return name, mime_type
