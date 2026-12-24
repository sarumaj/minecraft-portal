"""The page's icon (header and browser tab): the deployment's own from BRANDING_DIR, else a
neutral one of the app's."""

from __future__ import annotations

from pathlib import Path

from .security import Unreadable, read_capped

ICON_MAX = 1_000_000
# The deployment's icon, the first of these that is there.
CANDIDATES = (("icon.png", "image/png"), ("icon.svg", "image/svg+xml"), ("favicon.ico", "image/x-icon"))
# A neutral fallback: a grass block, drawn here.
FALLBACK = (
    b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32">'
    b'<path fill="#5d9c3f" d="M16 2 29 9 16 16 3 9z"/>'
    b'<path fill="#8a5a36" d="M3 9l13 7v14L3 23z"/>'
    b'<path fill="#6e4428" d="M29 9 16 16v14l13-7z"/>'
    b'<path fill="#4c8a32" d="M3 9l13 7v4L3 13zM29 9 16 16v4l13-7z"/>'
    b"</svg>\n"
)


def icon(branding_dir: Path) -> tuple[bytes, str]:
    """The icon's content and type."""
    for name, kind in CANDIDATES:
        try:
            data = read_capped(branding_dir / name, ICON_MAX)
        except Unreadable:
            continue
        if data:
            return data, kind
    return FALLBACK, "image/svg+xml"
